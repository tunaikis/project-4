"""Veritabanı, bildirim kuralları, API güncellemesi ve Telegram testleri."""

from contextlib import closing

import pandas as pd
import pytest
import requests

from src import alerts, config, load, notifier, update

TOKEN = "123:SECRET"


def api_record(object_id, **changes):
    """API'nin döndürdüğü biçimde bir eser kaydı üretir."""
    return {
        "objectID": object_id, "accessionNumber": f"n{object_id}", "isHighlight": False,
        "isPublicDomain": False, "GalleryNumber": "", "department": "Islamic Art",
        "accessionYear": "1948", "objectName": "Bowl", "title": f"Bowl <{object_id}>",
        "artistRole": "", "artistDisplayName": "", "artistNationality": "", "artistBeginDate": "",
        "artistEndDate": "", "artistGender": "", "objectDate": "10th century",
        "objectBeginDate": 900, "objectEndDate": 999, "medium": "Earthenware; glazed",
        "dimensions": "H. 3 in. (7.6 cm)", "country": "present-day Uzbekistan",
        "classification": "Ceramics", "objectURL": f"https://example.org/{object_id}",
        "metadataDate": "2026-12-01T04:54:21.21Z", "constituents": None,
    } | changes


@pytest.fixture
def conn():
    """Şeması kurulu geçici veritabanı."""
    with closing(load.connect()) as connection:
        load.create_schema(connection)
        yield connection


def messages(conn):
    """Kayıtlı bildirimleri okur."""
    return pd.read_sql("SELECT * FROM notifications", conn)


# ---------------------------------------------------------------- Güncelleme


def test_update_inserts_then_detects_changes(conn):
    first = update.apply_records(conn, [api_record(1), api_record(2)])
    assert (first["new"], first["changed"]) == (2, 0)
    again = update.apply_records(conn, [api_record(1), api_record(2)])
    assert (again["new"], again["changed"]) == (0, 0)
    third = update.apply_records(conn, [api_record(1, isPublicDomain=True), api_record(2)])
    assert (third["new"], third["changed"]) == (0, 1)

    row = conn.execute(
        "SELECT o.century, o.height_cm, o.main_material, c.name, o.is_public_domain "
        "FROM objects o JOIN countries c USING (country_id) WHERE object_id = 1"
    ).fetchone()
    assert row == (10, 7.6, "earthenware", "Uzbekistan", 1)
    assert conn.execute("SELECT COUNT(*) FROM countries").fetchone() == (1,)
    assert conn.execute("SELECT COUNT(*) FROM object_materials").fetchone() == (2,)
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_object_without_artist_is_grouped_as_unknown(conn):
    update.apply_records(conn, [api_record(1)])
    rows = conn.execute(
        "SELECT display_name FROM object_artists JOIN artists USING (artist_id)"
    ).fetchall()
    assert rows == [(config.UNKNOWN_ARTIST_NAME,)]


def test_several_artists_come_from_constituents(conn):
    people = [{"name": "Sa&#39;di", "role": "Author"}, {"name": "Hafiz", "role": "Poet"}]
    record = api_record(1, artistDisplayName="Sa'di", artistBeginDate="1213", constituents=people)
    update.apply_records(conn, [record])
    update.apply_records(conn, [record])
    rows = conn.execute(
        "SELECT display_name, role FROM object_artists JOIN artists USING (artist_id) ORDER BY 1"
    ).fetchall()
    assert rows == [("Hafiz", "Poet"), ("Sa'di", "Author")]


def test_empty_update(conn):
    assert update.apply_records(conn, [])["new"] == 0


# ---------------------------------------------------------------- Kurallar


def test_new_object_rule_filters_and_summarizes(conn):
    alerts.create_rule(
        conn, "Özbek <seramik>", "new_object",
        {"countries": ["Uzbekistan", "Iran"], "century_min": 9, "century_max": 12},
    )
    alerts.create_rule(conn, "Tekstil", "new_object", {"classifications": ["Textiles"]})
    alerts.create_rule(conn, "Geç dönem", "new_object", {"century_min": 15})
    records = [api_record(number) for number in range(1, 13)] + [api_record(99, country="Egypt")]
    assert update.apply_records(conn, records)["notifications"] == 1

    saved = messages(conn)
    assert len(saved) == 1
    text = saved["message"].iloc[0]
    assert "12 eser" in text and "7 eser daha" in text
    assert text.count("<a href=") == config.ALERT_LISTED_OBJECTS
    assert "Özbek &lt;seramik&gt;" in text and "Bowl &lt;1&gt;" in text
    assert saved["telegram_sent"].tolist() == [0]


def test_public_domain_and_on_view_rules(conn):
    update.apply_records(conn, [api_record(1), api_record(2), api_record(3, GalleryNumber="450")])
    alerts.create_rule(conn, "Kamu malı", "became_public_domain", {})
    alerts.create_rule(conn, "Sergi", "on_view_changed", {"materials": ["earthenware"]})
    update.apply_records(
        conn,
        [api_record(1, isPublicDomain=True), api_record(2, GalleryNumber="451"), api_record(3)],
    )
    saved = messages(conn).set_index("kind")
    assert "1 eser" in saved.loc["became_public_domain", "message"]
    assert saved.loc["became_public_domain", "object_id"] == 1
    assert "yok → 451" in saved.loc["on_view_changed", "message"]
    assert "450 → yok" in saved.loc["on_view_changed", "message"]


def test_inactive_rule_is_ignored(conn):
    rule_id = alerts.create_rule(conn, "Kapalı", "new_object", {})
    conn.execute("UPDATE alert_rules SET is_active = 0 WHERE rule_id = ?", (rule_id,))
    assert update.apply_records(conn, [api_record(1)])["notifications"] == 0


def test_data_quality_rule_compares_last_two_runs(conn):
    def add_run(rows_affected, null_pct):
        run_id = load.write_run(
            conn, started_at="x", status="success", source="full", rows_clean=100
        )
        step = {
            "step_no": 1, "step_name": "Adım", "columns": [], "problem": "p", "fix": "f",
            "rows_affected": rows_affected, "rows_affected_islamic": 0, "examples_before": [],
            "examples_after": [], "details": {}, "seconds": 0.1,
        }
        log = dict.fromkeys(load.METRIC_KEYS) | {
            "steps": [step],
            "raw_profile": {"null_pct": [{"column": "Country", "null_pct": null_pct}]},
        }
        load.write_log(conn, run_id, log, {})

    alerts.create_rule(conn, "Kalite", "data_quality", {"threshold": 5})
    add_run(10, 3.0)
    assert alerts.evaluate_data_quality(conn) == 0  # önceki çalıştırma yok
    add_run(12, 4.0)
    assert alerts.evaluate_data_quality(conn) == 0  # değişim eşiğin altında
    add_run(40, 4.0)
    assert alerts.evaluate_data_quality(conn) == 1
    text = messages(conn)["message"].iloc[0]
    assert "%12.0 → %40.0" in text and "Country" not in text


# ---------------------------------------------------------------- Telegram


class FakeResponse:
    """requests yanıtının testte gereken kadarı."""

    def __init__(self, status, body):
        self.status_code, self.body, self.ok = status, body, status == 200

    def json(self):
        return self.body


@pytest.fixture
def telegram(monkeypatch):
    """Ayarlı token ile sahte Telegram; yanıt kuyruğunu ve çağrıları döndürür."""
    config.ENV_FILE.write_text(f"TELEGRAM_BOT_TOKEN={TOKEN}\nTELEGRAM_CHAT_ID=-100\n")
    queue, calls = [], []

    def post(url, json, timeout):
        calls.append((url, json))
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(notifier.requests, "post", post)
    monkeypatch.setattr(notifier.time, "sleep", lambda seconds: None)
    return queue, calls


def test_telegram_skipped_without_credentials(conn):
    sent, reason = notifier.notify(conn, "test", "merhaba")
    assert not sent and "ayarlı değil" in reason
    assert messages(conn)["telegram_sent"].tolist() == [0]


def test_telegram_success_is_recorded(conn, telegram):
    telegram[0].append(FakeResponse(200, {"ok": True}))
    assert notifier.notify(conn, "test", "<b>merhaba</b>")[0]
    assert telegram[1][0][1]["chat_id"] == "-100"
    assert telegram[1][0][1]["parse_mode"] == "HTML"
    assert messages(conn)["telegram_sent"].tolist() == [1]


def test_telegram_rate_limit_is_retried_once(telegram):
    limited = FakeResponse(429, {"parameters": {"retry_after": 3}})
    telegram[0].extend([limited, FakeResponse(200, {})])
    assert notifier.send_telegram("x")[0]
    assert len(telegram[1]) == 2


def test_telegram_errors_do_not_crash_or_leak_token(conn, telegram, caplog):
    leaking = requests.ConnectionError(f"https://api.telegram.org/bot{TOKEN}/sendMessage")
    telegram[0].extend([leaking, FakeResponse(401, {"description": "Unauthorized"})])
    reasons = [notifier.notify(conn, "test", "x")[1] for _ in range(2)]
    assert "Unauthorized" in reasons[1]
    assert TOKEN not in "".join(reasons) + caplog.text
    assert messages(conn)["telegram_sent"].tolist() == [0, 0]
