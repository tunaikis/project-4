"""Met API'sinden değişen İslam Sanatı eserlerini çeker ve veritabanını günceller.

Gelen kayıtlar tam pipeline'daki 17 adımın aynısından geçer.

Kullanım: python -m src.update
"""

import sqlite3
import time
from contextlib import closing
from datetime import date
from html import unescape

import pandas as pd
import requests

from src import alerts, config
from src.cleaning import steps
from src.cleaning.logger import CleaningLogger
from src.load import build_tables, connect, create_schema, insert, now, write_run

# API alanı -> CSV sütunu
FIELD_MAP = {
    "objectID": "Object ID",
    "accessionNumber": "Object Number",
    "isHighlight": "Is Highlight",
    "isPublicDomain": "Is Public Domain",
    "GalleryNumber": "Gallery Number",
    "department": "Department",
    "accessionYear": "AccessionYear",
    "objectName": "Object Name",
    "title": "Title",
    "artistRole": "Artist Role",
    "artistDisplayName": "Artist Display Name",
    "artistNationality": "Artist Nationality",
    "artistBeginDate": "Artist Begin Date",
    "artistEndDate": "Artist End Date",
    "artistGender": "Artist Gender",
    "objectDate": "Object Date",
    "objectBeginDate": "Object Begin Date",
    "objectEndDate": "Object End Date",
    "medium": "Medium",
    "dimensions": "Dimensions",
    "country": "Country",
    "classification": "Classification",
    "objectURL": "Link Resource",
    "metadataDate": "Metadata Date",
}
# API ile CSV'nin biçimi farklı olduğu için değişiklik sayılmayan sütunlar
NOT_COMPARED = ["object_id", "country_id", "link_resource", "metadata_date"]


def get_json(session: requests.Session, url: str, **params) -> dict | None:
    """GET isteği atar; 429 ve sunucu hatalarında bekleyip tekrar dener, 404'te None döner."""
    for attempt in range(config.API_MAX_RETRIES):  # ağ (I/O) döngüsü
        last = attempt == config.API_MAX_RETRIES - 1
        try:
            response = session.get(url, params=params, timeout=config.API_TIMEOUT_SECONDS)
        except (requests.ConnectionError, requests.Timeout):
            if last:
                raise
        else:
            if response.status_code == 404:
                return None
            if (response.status_code != 429 and response.status_code < 500) or last:
                response.raise_for_status()
                return response.json()
        time.sleep(2**attempt)
    return None


def fetch_changed(since: str) -> list[dict]:
    """Verilen tarihten beri değişen eserlerin API kayıtlarını indirir."""
    with requests.Session() as session:
        session.headers.update(config.API_HEADERS)
        url = f"{config.API_BASE_URL}/objects"
        found = get_json(session, url, metadataDate=since, departmentIds=config.DEPARTMENT_ID)
        ids = (found or {}).get("objectIDs") or []
        print(f"{since} tarihinden beri değişen eser: {len(ids)}")
        records = []
        # Ağ (I/O) döngüsü: API her istekte tek eser verir, toplu uç nokta yoktur.
        for object_id in ids:
            record = get_json(session, f"{url}/{object_id}")
            if record:
                records.append(record)
            time.sleep(config.API_PAUSE_SECONDS)
    return records


def to_raw_frame(records: list[dict]) -> pd.DataFrame:
    """API kayıtlarını ham CSV ile aynı sütun adlarına ve metin tipine çevirir."""
    api = pd.DataFrame(records)
    raw = api.reindex(columns=list(FIELD_MAP)).rename(columns=FIELD_MAP)
    raw = raw.astype("str").map(unescape, na_action="ignore")
    raw = raw.mask(raw.isin(["", "None", "nan"]))

    # API düz alanlarda yalnızca ilk sanatçıyı verir; hepsi "constituents" listesindedir.
    people = api["constituents"].explode().dropna()
    people = pd.DataFrame(people.tolist(), index=people.index).reindex(columns=["name", "role"])
    people = people.astype("str").map(unescape, na_action="ignore").fillna("")
    joined = people.groupby(level=0).agg("|".join).reindex(raw.index)
    several = people.groupby(level=0).size().reindex(raw.index).gt(1)
    raw["Artist Display Name"] = raw["Artist Display Name"].mask(several, joined["name"])
    raw["Artist Role"] = raw["Artist Role"].mask(several, joined["role"])
    others = ["Artist Nationality", "Artist Begin Date", "Artist End Date", "Artist Gender"]
    raw[others] = raw[others].mask(several)
    raw["Constituent ID"] = pd.Series(pd.NA, index=raw.index, dtype="str")
    return raw


def match_known_artists(artists: pd.DataFrame, known: pd.DataFrame) -> pd.DataFrame:
    """Yılı gelmeyen sanatçıyı, veritabanındaki aynı adlı tek kayda bağlar."""
    unique = known.drop_duplicates("display_name", keep=False).set_index("display_name")["artist_id"]
    matched = artists["display_name"].map(unique).where(artists["begin_year"].isna())
    return artists.assign(artist_id=matched.astype("Int64").fillna(artists["artist_id"]).astype("int64"))


def count_changed(new: pd.DataFrame, old: pd.DataFrame) -> int:
    """Var olan eserlerden en az bir alanı gerçekten değişenleri sayar."""
    columns = new.columns.difference(NOT_COMPARED)
    both = new.set_index("object_id")[columns]
    both = both.loc[both.index.isin(old["object_id"])].astype("object")
    before = old.set_index("object_id").reindex(both.index)[columns].astype("object")
    same = both.eq(before).fillna(False).astype(bool) | (both.isna() & before.isna())
    return int((~same.all(axis=1)).sum())


def upsert(conn: sqlite3.Connection, tables: dict[str, pd.DataFrame], keep_artists: pd.Series) -> None:
    """Eserleri ekler/günceller; bağlı malzeme ve sanatçı satırlarını yeniler."""
    ids = tables["objects"][["object_id"]]
    links = tables["object_artists"]
    links = links[~links["object_id"].isin(keep_artists)]
    insert(conn, "countries", tables["countries"], upsert_key="country_id")
    insert(conn, "artists", tables["artists"][lambda d: d["artist_id"].isin(links["artist_id"])], "artist_id")
    insert(conn, "objects", tables["objects"], upsert_key="object_id")
    conn.executemany("DELETE FROM object_materials WHERE object_id = ?", ids.to_numpy().tolist())
    conn.executemany(
        "DELETE FROM object_artists WHERE object_id = ?",
        links[["object_id"]].drop_duplicates().to_numpy().tolist(),
    )
    insert(conn, "object_materials", tables["object_materials"])
    insert(conn, "object_artists", links)


def apply_records(conn: sqlite3.Connection, records: list[dict]) -> dict:
    """İndirilen kayıtları temizler, upsert eder ve bildirim kurallarını çalıştırır."""
    if not records:
        return {"rows_raw": 0, "new": 0, "changed": 0, "notifications": 0}
    clean = CleaningLogger(full_run=False, verbose=False).run(to_raw_frame(records))
    clean = clean[clean["Department"].eq(config.DEPARTMENT_NAME)].drop_duplicates("object_id")

    old = pd.read_sql("SELECT * FROM objects", conn)
    old = old[old["object_id"].isin(clean["object_id"])]
    artists = match_known_artists(
        steps.explode_artists(clean), pd.read_sql("SELECT artist_id, display_name FROM artists", conn)
    ).drop_duplicates(["object_id", "artist_id", "role"])
    tables = build_tables(clean, artists, pd.read_sql("SELECT * FROM countries", conn))

    # API çok sanatçılı eserlerde uyruk ve yılları vermez. Sanatçı sayısı değişmediyse
    # CSV'den gelen daha zengin kayıt korunur.
    link_count = pd.read_sql(
        "SELECT object_id, COUNT(DISTINCT artist_id) AS n FROM object_artists GROUP BY object_id", conn
    ).set_index("object_id")["n"]
    several = clean["artist_count"].gt(1)
    keep = clean.loc[
        several & clean["object_id"].map(link_count).eq(clean["artist_count"]), "object_id"
    ]
    with conn:
        upsert(conn, tables, keep)
    new = tables["objects"].assign(country=clean["country"])
    return {
        "rows_raw": len(records),
        "new": int((~new["object_id"].isin(old["object_id"])).sum()),
        "changed": count_changed(tables["objects"], old),
        "rows_loaded": len(new),
        "notifications": alerts.evaluate_changes(conn, new, old),
    }


def main() -> dict:
    """Son başarılı çalıştırmadan beri değişenleri çekip uygular."""
    started_at, today = now(), date.today().isoformat()
    with closing(connect()) as conn:
        create_schema(conn)
        row = conn.execute(
            "SELECT data_as_of FROM pipeline_runs WHERE status = 'success' ORDER BY run_id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            raise RuntimeError("Önce tam pipeline çalışmalı: python run_pipeline.py")
        try:
            summary = apply_records(conn, fetch_changed(row[0]))
        except Exception as error:
            with conn:
                write_run(
                    conn, started_at=started_at, finished_at=now(), status="failed",
                    source="api_update", error=str(error)[:500],
                )
            raise
        with conn:
            write_run(
                conn, started_at=started_at, finished_at=now(), status="success",
                source="api_update", rows_raw=summary["rows_raw"],
                rows_clean=summary.get("rows_loaded", 0), rows_loaded=summary.get("rows_loaded", 0),
                data_as_of=today,
            )
    summary["since"] = row[0]
    print(
        f"Güncelleme bitti: {summary['new']} yeni, {summary['changed']} değişen eser, "
        f"{summary['notifications']} kural bildirimi"
    )
    return summary


if __name__ == "__main__":
    main()
