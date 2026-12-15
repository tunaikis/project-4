"""Script 2: Parquet'ten yalnızca gereken sütun ve satırları okur, SQLite'a yükler.

Bu script temizlik yapmaz; sadece seçici okuma ve tablolara bölme (modelleme) yapar.

Kullanım: python -m src.load
"""

import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

import pandas as pd

from src import config

# Veritabanı sütunu -> clean.parquet sütunu
OBJECT_COLUMNS = {
    "object_id": "object_id",
    "object_number": "Object Number",
    "title": "Title",
    "object_name": "Object Name",
    "link_resource": "Link Resource",
    "classification_main": "classification_main",
    "classification_sub": "classification_sub",
    "date_text": "Object Date",
    "year_begin": "year_begin",
    "year_end": "year_end",
    "met_year_begin": "met_year_begin",
    "met_year_end": "met_year_end",
    "date_matches_met": "date_matches_met",
    "date_is_approx": "date_is_approx",
    "date_is_uncertain": "date_is_uncertain",
    "date_has_hijri": "date_has_hijri",
    "century": "century",
    "country_raw": "country_raw",
    "country_is_uncertain": "country_is_uncertain",
    "medium_raw": "medium_raw",
    "technique": "technique",
    "main_material": "main_material",
    "height_cm": "height_cm",
    "width_cm": "width_cm",
    "depth_cm": "depth_cm",
    "diameter_cm": "diameter_cm",
    "length_cm": "length_cm",
    "weight_kg": "weight_kg",
    "dimension_unit_assumed": "dimension_unit_assumed",
    "gallery_number": "Gallery Number",
    "is_on_view": "is_on_view",
    "is_public_domain": "is_public_domain",
    "is_highlight": "is_highlight",
    "accession_year": "accession_year",
    "metadata_date": "metadata_date",
}
ARTIST_FIELDS = ["artist_id", "display_name", "nationality", "begin_year", "end_year", "gender"]
PARQUET_COLUMNS = [*OBJECT_COLUMNS.values(), "country", "materials"]
PARQUET_FILTER = [("Department", "==", config.DEPARTMENT_NAME)]
DATA_TABLES = ["object_materials", "object_artists", "objects", "artists", "countries"]
METRIC_KEYS = [
    "rows_raw", "columns_raw", "rows_clean", "columns_clean", "csv_read_seconds", "csv_mb",
    "parquet_mb", "clean_seconds", "data_as_of", "checks", "raw_profile",
]


def now() -> str:
    """Şu anki zamanı veritabanında kullanılan biçimde döndürür."""
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Yabancı anahtar denetimi açık bir bağlantı açar."""
    path = path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """schema.sql'i çalıştırır (var olan tablolara dokunmaz)."""
    conn.executescript(config.SCHEMA_SQL.read_text(encoding="utf-8"))


def insert(conn: sqlite3.Connection, table: str, frame: pd.DataFrame, upsert_key: str = "") -> None:
    """DataFrame'i tabloya yazar; upsert_key verilirse var olan kayıt güncellenir."""
    if frame.empty:
        return
    columns = list(frame.columns)
    sql = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})"
    if upsert_key:
        updates = ", ".join(f"{name} = excluded.{name}" for name in columns if name != upsert_key)
        sql += f" ON CONFLICT ({upsert_key}) DO UPDATE SET {updates}"
    values = frame.astype("object")
    values = values.where(values.notna(), None)
    conn.executemany(sql, values.to_numpy().tolist())


def read_selected() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Parquet'ten yalnızca gereken sütun ve satırları okur, süreleri ölçer."""
    start = time.perf_counter()
    df = pd.read_parquet(config.CLEAN_PARQUET, columns=PARQUET_COLUMNS, filters=PARQUET_FILTER)
    selective = time.perf_counter() - start
    artists = pd.read_parquet(
        config.CLEAN_ARTISTS_PARQUET,
        columns=["object_id", "role", *ARTIST_FIELDS],
        filters=PARQUET_FILTER,
    )
    # Yalnızca karşılaştırma için: aynı Parquet'in tamamını okumak ne kadar sürer?
    start = time.perf_counter()
    everything = pd.read_parquet(config.CLEAN_PARQUET)
    timing = {
        "parquet_selective_seconds": round(selective, 3),
        "parquet_full_seconds": round(time.perf_counter() - start, 3),
        "selected_rows": len(df),
        "selected_columns": len(PARQUET_COLUMNS),
        "total_columns": everything.shape[1],
    }
    return df, artists, timing


def build_tables(
    df: pd.DataFrame, artists: pd.DataFrame, known_countries: pd.DataFrame | None = None
) -> dict[str, pd.DataFrame]:
    """Temiz veriyi şemadaki beş eser tablosuna böler."""
    if known_countries is None:
        known_countries = pd.DataFrame({"country_id": [], "name": []})
    names = pd.Series(sorted(set(df["country"]) - set(known_countries["name"])), dtype="str")
    start = int(known_countries["country_id"].max() or 0) if len(known_countries) else 0
    countries = pd.DataFrame({"country_id": range(start + 1, start + 1 + len(names)), "name": names})
    ids = pd.concat([known_countries, countries]).set_index("name")["country_id"]

    objects = df[list(OBJECT_COLUMNS.values())].set_axis(list(OBJECT_COLUMNS), axis=1)
    objects = objects.assign(country_id=df["country"].map(ids).astype("int64"))

    materials = df[["object_id", "main_material", "materials"]].explode("materials")
    materials = materials.dropna(subset="materials").rename(columns={"materials": "material"})
    materials["is_main"] = materials["material"].eq(materials["main_material"])

    unknown = pd.DataFrame(
        {
            "object_id": df.loc[~df["object_id"].isin(artists["object_id"]), "object_id"],
            "artist_id": config.UNKNOWN_ARTIST_ID,
            "role": "Unspecified",
        }
    )
    unknown_artist = pd.DataFrame(
        {"artist_id": [config.UNKNOWN_ARTIST_ID], "display_name": [config.UNKNOWN_ARTIST_NAME]}
    )
    # Aynı sanatçının farklı eserlerindeki dolu bilgiler birleştirilir.
    people = artists[ARTIST_FIELDS].groupby("artist_id", as_index=False).first()
    return {
        "countries": countries,
        "artists": pd.concat([unknown_artist, people]).reindex(columns=ARTIST_FIELDS),
        "objects": objects,
        "object_artists": pd.concat([artists[["object_id", "artist_id", "role"]], unknown]),
        "object_materials": materials[["object_id", "material", "is_main"]].drop_duplicates(),
    }


def write_run(conn: sqlite3.Connection, **values) -> int:
    """pipeline_runs tablosuna bir satır ekler, run_id döndürür."""
    columns = ", ".join(values)
    marks = ", ".join("?" * len(values))
    cursor = conn.execute(
        f"INSERT INTO pipeline_runs ({columns}) VALUES ({marks})", list(values.values())
    )
    return cursor.lastrowid


def write_log(conn: sqlite3.Connection, run_id: int, log: dict, timing: dict) -> None:
    """Temizlik log'unu ve ölçümleri veritabanına yazar."""

    def dump(value) -> str:
        return json.dumps(value, ensure_ascii=False)

    steps = pd.DataFrame(log["steps"]).assign(run_id=run_id)
    json_columns = ["columns", "examples_before", "examples_after", "details"]
    steps[json_columns] = steps[json_columns].map(dump)
    insert(conn, "cleaning_log", steps)
    metrics = pd.Series({key: log[key] for key in METRIC_KEYS} | {"read_timing": timing})
    insert(
        conn,
        "pipeline_metrics",
        pd.DataFrame({"run_id": run_id, "name": metrics.index, "value": metrics.map(dump)}),
    )


def main(started_at: str | None = None) -> dict:
    """Seçici okur, veritabanını kurar ve tüm tabloları tek işlemde yükler."""
    started_at = started_at or now()
    log = json.loads(config.CLEANING_LOG_JSON.read_text(encoding="utf-8"))
    df, artists, timing = read_selected()
    tables = build_tables(df, artists)

    with closing(connect()) as conn:
        create_schema(conn)
        with conn:  # hata olursa tüm yükleme geri alınır
            conn.execute("PRAGMA defer_foreign_keys = ON")
            # Döngüler 5 tablo üzerindedir, satırlar üzerinde değil.
            for table in DATA_TABLES:
                conn.execute(f"DELETE FROM {table}")
            for table in reversed(DATA_TABLES):
                insert(conn, table, tables[table])
            # Artık var olmayan bir esere bağlı eski bildirimler korunur, bağı kaldırılır.
            conn.execute(
                "UPDATE notifications SET object_id = NULL "
                "WHERE object_id NOT IN (SELECT object_id FROM objects)"
            )
            run_id = write_run(
                conn, started_at=started_at, finished_at=now(), rows_raw=log["rows_raw"],
                rows_clean=log["rows_clean"], rows_loaded=len(tables["objects"]),
                status="success", source="full", data_as_of=log["data_as_of"],
            )
            write_log(conn, run_id, log, timing)

    sizes = {name: len(frame) for name, frame in tables.items()}
    print(f"Yüklendi (run {run_id}): {sizes}")
    print(
        f"Parquet seçici okuma {timing['parquet_selective_seconds']} sn, "
        f"CSV okuma {log['csv_read_seconds']} sn"
    )
    return {"run_id": run_id, "rows_loaded": len(tables["objects"]), **log}


if __name__ == "__main__":
    main()
