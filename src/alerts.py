"""Bildirim kurallarını değerlendirir. Eşleştirme merge ve maskelerle yapılır."""

import json
import sqlite3
from html import escape

import pandas as pd

from src import config
from src.load import now
from src.notifier import notify

RULE_TYPES = {
    "new_object": "Yeni eser eklendi",
    "became_public_domain": "Eser kamu malına geçti",
    "on_view_changed": "Sergi durumu değişti",
    "data_quality": "Veri kalitesi değişti",
}
EVENT_TYPES = ["new_object", "became_public_domain", "on_view_changed"]
LIST_PARAMS = {
    "countries": "country",
    "materials": "main_material",
    "classifications": "classification_main",
}


def create_rule(conn: sqlite3.Connection, name: str, rule_type: str, params: dict) -> int:
    """Yeni kural ekler; boş parametreler 'hepsi' demektir."""
    if rule_type not in RULE_TYPES:
        raise ValueError(f"Bilinmeyen kural tipi: {rule_type}")
    filled = {key: value for key, value in params.items() if value not in (None, [], "")}
    with conn:
        cursor = conn.execute(
            "INSERT INTO alert_rules (name, rule_type, params, created_at) VALUES (?, ?, ?, ?)",
            (name, rule_type, json.dumps(filled, ensure_ascii=False), now()),
        )
    return cursor.lastrowid


def load_rules(conn: sqlite3.Connection) -> pd.DataFrame:
    """Aktif kuralları, JSON parametreleri sütunlara açılmış olarak okur."""
    rules = pd.read_sql("SELECT * FROM alert_rules WHERE is_active = 1", conn)
    params = pd.DataFrame(rules["params"].map(json.loads).tolist(), index=rules.index)
    wanted = [*LIST_PARAMS, "century_min", "century_max", "threshold"]
    return rules.drop(columns="params").join(params.reindex(columns=wanted))


def detect_events(new: pd.DataFrame, old: pd.DataFrame) -> pd.DataFrame:
    """Yeni ve eski kayıtları karşılaştırıp olay listesini (uzun biçim) çıkarır."""
    previous = old[["object_id", "is_public_domain", "gallery_number"]]
    both = new.merge(previous, on="object_id", how="left", suffixes=("", "_old"), indicator=True)
    known = both["_merge"].eq("both")
    gallery, gallery_old = both["gallery_number"].fillna(""), both["gallery_number_old"].fillna("")
    flags = pd.DataFrame(
        {
            "new_object": ~known,
            "became_public_domain": known
            & both["is_public_domain"].astype(bool)
            & both["is_public_domain_old"].eq(0),
            "on_view_changed": known & gallery.ne(gallery_old),
        }
    )
    both["change"] = (gallery_old.replace("", "yok") + " → " + gallery.replace("", "yok")).where(
        flags["on_view_changed"], ""
    )
    columns = ["object_id", "title", "link_resource", "century", "change", *LIST_PARAMS.values()]
    events = both[columns].join(flags).melt(id_vars=columns, var_name="rule_type", value_name="hit")
    return events[events["hit"].astype(bool)].drop(columns="hit")


def match_rules(rules: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Her olayı, koşullarını sağladığı kurallarla eşleştirir."""
    pairs = rules.merge(events, on="rule_type").reset_index(drop=True)
    if pairs.empty:
        return pairs

    def in_list(param: str, column: str) -> pd.Series:
        """Kural listesi boşsa veya eserin değeri listedeyse True."""
        options = pairs[[param, column]].explode(param)
        ok = options[param].isna() | options[param].eq(options[column])
        return ok.groupby(level=0).any()

    lists = pd.DataFrame({key: in_list(key, column) for key, column in LIST_PARAMS.items()})
    century = pd.to_numeric(pairs["century"], errors="coerce").astype("float64")
    low = pd.to_numeric(pairs["century_min"], errors="coerce").astype("float64")
    high = pd.to_numeric(pairs["century_max"], errors="coerce").astype("float64")
    in_range = (low.isna() | century.ge(low)) & (high.isna() | century.le(high))
    return pairs[lists.all(axis=1) & in_range]


def build_messages(matches: pd.DataFrame) -> pd.DataFrame:
    """Kural başına tek özet mesaj: toplam sayı + ilk birkaç eser ve linki."""
    title = matches["title"].fillna("(adsız)").str.slice(0, 80).map(escape)
    link = matches["link_resource"].fillna(
        "https://www.metmuseum.org/art/collection/search/" + matches["object_id"].astype("str")
    )
    change = matches["change"].where(matches["change"].eq(""), " (galeri: " + matches["change"] + ")")
    lines = '• <a href="' + link.map(escape) + '">' + title + "</a>" + change.map(escape)
    rows = matches.assign(line=lines)
    groups = rows.groupby("rule_id")
    top = rows[groups.cumcount().lt(config.ALERT_LISTED_OBJECTS)].groupby("rule_id")["line"]
    summary = groups.agg(
        name=("name", "first"),
        rule_type=("rule_type", "first"),
        count=("object_id", "nunique"),
        object_id=("object_id", "first"),
    )
    summary["message"] = (
        "🔔 <b>" + summary["name"].map(escape) + "</b>\n"
        + summary["rule_type"].map(RULE_TYPES) + ": " + summary["count"].astype("str") + " eser\n"
        + top.agg("\n".join)
    )
    extra = summary["count"] - config.ALERT_LISTED_OBJECTS
    summary["message"] += ("\n… ve " + extra.astype("str") + " eser daha").where(extra.gt(0), "")
    return summary.reset_index()


def send_messages(conn: sqlite3.Connection, summary: pd.DataFrame) -> int:
    """Özet mesajları gönderir (ağ işlemi olduğu için döngü kullanılır)."""
    for row in summary.to_dict("records"):
        # Bildirim tek bir esere aitse ona bağlanır; özetler birden çok eseri kapsar.
        object_id = int(row["object_id"]) if row.get("count") == 1 else None
        notify(conn, row["rule_type"], row["message"], int(row["rule_id"]), object_id)
    return len(summary)


def evaluate_changes(conn: sqlite3.Connection, new: pd.DataFrame, old: pd.DataFrame) -> int:
    """API güncellemesindeki değişiklikleri kurallarla karşılaştırır, bildirim gönderir."""
    rules = load_rules(conn)
    rules = rules[rules["rule_type"].isin(EVENT_TYPES)]
    if rules.empty or new.empty:
        return 0
    matches = match_rules(rules, detect_events(new, old))
    return send_messages(conn, build_messages(matches)) if len(matches) else 0


def quality_rates(conn: sqlite3.Connection) -> pd.DataFrame:
    """Son iki tam çalıştırmanın adım etki oranları ve boş değer oranları (%)."""
    steps = pd.read_sql(
        "SELECT l.run_id, l.step_no || '. ' || l.step_name || ' (etkilenen satır)' AS measure, "
        "100.0 * l.rows_affected / r.rows_clean AS pct "
        "FROM cleaning_log l JOIN pipeline_runs r USING (run_id)",
        conn,
    )
    profiles = pd.read_sql(
        "SELECT run_id, value FROM pipeline_metrics WHERE name = 'raw_profile'", conn
    ).set_index("run_id")["value"]
    nulls = pd.DataFrame(
        profiles.map(lambda text: json.loads(text)["null_pct"]).explode().dropna().rename("row")
    ).reset_index()
    nulls = nulls[["run_id"]].join(pd.DataFrame(nulls["row"].tolist(), index=nulls.index))
    nulls["measure"] = nulls["column"] + " (boş oranı)"
    rates = pd.concat([steps, nulls.rename(columns={"null_pct": "pct"})[["run_id", "measure", "pct"]]])
    last_two = sorted(rates["run_id"].unique())[-2:]
    table = rates[rates["run_id"].isin(last_two)].pivot(index="measure", columns="run_id", values="pct")
    return table.set_axis(["before", "after"][-table.shape[1] :], axis=1)


def evaluate_data_quality(conn: sqlite3.Connection) -> int:
    """Oranlar önceki tam çalıştırmaya göre eşikten fazla değiştiyse bildirim gönderir."""
    rules = load_rules(conn)
    rules = rules[rules["rule_type"].eq("data_quality")]
    if rules.empty:
        return 0
    rates = quality_rates(conn)
    if "before" not in rates:
        return 0  # karşılaştırılacak önceki çalıştırma yok
    rates = rates.assign(gap=(rates["after"] - rates["before"]).abs()).dropna().reset_index()
    rules["threshold"] = (
        pd.to_numeric(rules["threshold"]).fillna(config.DATA_QUALITY_DEFAULT_THRESHOLD)
    )
    pairs = rules[["rule_id", "name", "rule_type", "threshold"]].merge(rates, how="cross")
    pairs = pairs[pairs["gap"].gt(pairs["threshold"])].sort_values("gap", ascending=False)
    if pairs.empty:
        return 0
    pairs["line"] = (
        "• " + pairs["measure"].map(escape)
        + ": %" + pairs["before"].round(1).astype("str")
        + " → %" + pairs["after"].round(1).astype("str")
    )
    summary = pairs.groupby("rule_id").agg(
        name=("name", "first"),
        rule_type=("rule_type", "first"),
        lines=("line", lambda lines: "\n".join(lines.head(10))),
    )
    summary["message"] = (
        "⚠️ <b>" + summary["name"].map(escape) + "</b>\nVeri kalitesi değişti:\n" + summary["lines"]
    )
    return send_messages(conn, summary.reset_index())
