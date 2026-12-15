"""Bildirim listesi, kural yönetimi ve API güncellemesi."""

import json
from contextlib import closing

import pandas as pd
import streamlit as st
from common import query, setup_page

from src import alerts, config, load, notifier, update

KINDS = alerts.RULE_TYPES | {
    "pipeline_success": "Pipeline tamamlandı",
    "pipeline_error": "Pipeline hatası",
    "api_update": "API güncellemesi",
}


def execute(sql: str, params: tuple = ()) -> None:
    """Veritabanında tek bir değişiklik yapar."""
    with closing(load.connect()) as conn, conn:
        conn.execute(sql, params)


def flash(level: str, text: str) -> None:
    """Mesajı, sayfa yenilendikten sonra gösterilmek üzere saklar."""
    st.session_state["flash"] = (level, text)
    st.rerun()


def update_button() -> None:
    """API güncellemesini başlatan düğme."""
    if st.button("🔄 Güncellemeleri şimdi kontrol et"):
        try:
            with st.spinner("Met API'sinden değişiklikler alınıyor..."):
                result = update.main()
        except Exception as error:  # ağ hatası sayfayı çökertmesin
            flash("error", f"Güncelleme başarısız: {error}")
        flash(
            "success",
            f"{result['since']} tarihinden beri {result['new']} yeni, {result['changed']} değişen eser. "
            f"Kurallardan {result['notifications']} bildirim çıktı.",
        )


def notification_list() -> None:
    """Bildirimleri listeler, okundu işaretler."""
    only_unread = st.toggle("Yalnızca okunmamışlar")
    where = "WHERE is_read = 0" if only_unread else ""
    rows = query(f"SELECT * FROM notifications {where} ORDER BY notification_id DESC LIMIT 50")
    if rows.empty:
        st.info("Gösterilecek bildirim yok.")
        return
    if rows["is_read"].eq(0).any() and st.button("Tümünü okundu işaretle"):
        execute("UPDATE notifications SET is_read = 1")
        st.rerun()
    # Döngü en fazla 50 arayüz kartı üzerindedir, veri işlemez.
    for row in rows.to_dict("records"):
        with st.container(border=True):
            text, side = st.columns([5, 1])
            telegram = "Telegram'a gitti" if row["telegram_sent"] else "Telegram'a gitmedi"
            text.caption(f"{KINDS.get(row['kind'], row['kind'])} · {row['created_at']} · {telegram}")
            text.html(row["message"].replace("\n", "<br>"))
            if row["is_read"]:
                side.caption("Okundu")
            elif side.button("Okundu", key=f"read-{row['notification_id']}"):
                execute(
                    "UPDATE notifications SET is_read = 1 WHERE notification_id = ?", (row["notification_id"],)
                )
                st.rerun()


def options(sql: str) -> list[str]:
    """Form seçeneklerini veritabanından okur."""
    return query(sql).iloc[:, 0].dropna().tolist()


def rule_form() -> None:
    """Yeni kural formu; alanlar kural tipine göre değişir."""
    rule_type = st.selectbox("Kural tipi", list(alerts.RULE_TYPES), format_func=alerts.RULE_TYPES.get)
    with st.form("new-rule", clear_on_submit=True):
        name = st.text_input("Kural adı", placeholder="ör. İran seramikleri")
        if rule_type == "data_quality":
            threshold = st.number_input(
                "Eşik (yüzde puan)", 0.1, 100.0, config.DATA_QUALITY_DEFAULT_THRESHOLD,
                help="Bir oran, önceki tam çalıştırmaya göre bundan fazla değişirse haber verilir.",
            )
            params = {"threshold": threshold}
        else:
            first, second = st.columns(2)
            countries = first.multiselect(
                "Ülke", options("SELECT name FROM countries ORDER BY name"), placeholder="Hepsi"
            )
            materials = second.multiselect(
                "Ana malzeme",
                options("SELECT main_material FROM objects GROUP BY 1 ORDER BY COUNT(*) DESC"),
                placeholder="Hepsi",
            )
            classes = st.multiselect(
                "Sınıflandırma",
                options("SELECT classification_main FROM objects GROUP BY 1 ORDER BY COUNT(*) DESC"),
                placeholder="Hepsi",
            )
            low = first.number_input("En erken yüzyıl", -50, 21, value=None, placeholder="Sınır yok")
            high = second.number_input("En geç yüzyıl", -50, 21, value=None, placeholder="Sınır yok")
            params = {
                "countries": countries, "materials": materials, "classifications": classes,
                "century_min": low, "century_max": high,
            }
        if st.form_submit_button("Kuralı kaydet"):
            if not name.strip():
                st.warning("Kural için bir ad yazın.")
                return
            with closing(load.connect()) as conn:
                alerts.create_rule(conn, name.strip(), rule_type, params)
            flash("success", f"Kural kaydedildi: {name.strip()}")


def rule_list() -> None:
    """Var olan kuralları açma/kapama ve silme düğmeleriyle listeler."""
    rules = query("SELECT * FROM alert_rules ORDER BY rule_id DESC")
    if rules.empty:
        st.info("Henüz kural yok. Yukarıdaki formdan ekleyebilirsiniz.")
        return
    labels = {
        "countries": "Ülke", "materials": "Malzeme", "classifications": "Sınıf",
        "century_min": "En erken yüzyıl", "century_max": "En geç yüzyıl", "threshold": "Eşik",
    }
    # Döngü kural kartları üzerindedir (arayüz), veri işlemez.
    for rule in rules.to_dict("records"):
        with st.container(border=True):
            text, toggle, delete = st.columns([5, 1, 1])
            params = pd.Series(json.loads(rule["params"]), dtype="object")
            values = params.map(lambda value: ", ".join(value) if isinstance(value, list) else str(value))
            detail = " · ".join(values.index.map(labels) + ": " + values) if len(values) else "Tüm eserler"
            text.markdown(f"**{rule['name']}**")
            text.caption(f"{alerts.RULE_TYPES[rule['rule_type']]} · {detail}")
            active = toggle.toggle("Aktif", bool(rule["is_active"]), key=f"active-{rule['rule_id']}")
            if active != bool(rule["is_active"]):
                execute("UPDATE alert_rules SET is_active = ? WHERE rule_id = ?", (int(active), rule["rule_id"]))
                st.rerun()
            if delete.button("Sil", key=f"delete-{rule['rule_id']}"):
                execute("DELETE FROM alert_rules WHERE rule_id = ?", (rule["rule_id"],))
                st.rerun()


setup_page("Bildirimler", "🔔")
if "flash" in st.session_state:
    level, message = st.session_state.pop("flash")
    getattr(st, level)(message)
if not all(notifier.telegram_credentials()):
    st.warning(
        "Telegram ayarlı değil. `.env.example` dosyasını `.env` adıyla kopyalayıp token ve chat id'yi "
        "yazın. O zamana kadar bildirimler yalnızca burada görünür."
    )
update_button()
inbox, manage = st.tabs(["Bildirimler", "Kurallar"])
with inbox:
    notification_list()
with manage:
    st.subheader("Yeni kural")
    rule_form()
    st.subheader("Kurallar")
    rule_list()
