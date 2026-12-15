"""Temizlik adımlarının bir arada çalıştığını küçük bir kirli tabloyla doğrular."""

import pandas as pd
import pytest

from src import config
from src.cleaning import steps
from src.cleaning.logger import STEPS, CleaningLogger

BASE = dict.fromkeys(config.USED_COLUMNS) | {
    "Department": "Islamic Art",
    "Repository": "Metropolitan Museum of Art, New York, NY",
    "Is Public Domain": "True",
    "Is Highlight": "False",
    "Object Begin Date": "1800",
    "Object End Date": "1899",
    "Metadata Date": "1/30/2025 4:54:21 AM",
    "AccessionYear": "1948",
}


@pytest.fixture(scope="module")
def cleaned():
    """Üç kirli satırı tüm adımlardan geçirir."""
    rows = [
        BASE
        | {
            "Object ID": "1",
            "Object Number": "a",
            "Title": "  Two   spaces\u00a0",
            "Object Date": "dated 1212 AH/1797–98 CE",
            "Country": "Iran|China",
            "Medium": "Ink and gold on paper; bound",
            "Classification": "Textiles-Woven",
            "Dimensions": "H. 8 3/8 in.\r\nTh. 1 in. (2.5 cm)",
            "Gallery Number": "453",
            "Constituent ID": "13084713229",
            "Artist Display Name": "Sa'di|Hafiz",
            "Artist Role": "Author|Author",
            "Artist Nationality": "Iranian|",
            "Artist Begin Date": "1213      |1325      ",
            "Artist End Date": "1291      |9999      ",
            "Artist Gender": "|",
        },
        BASE
        | {
            "Object ID": "2",
            "Object Number": "b",
            "Object Date": "probably 19th century",
            "Artist Display Name": "Anon A",
            "Artist Begin Date": "          ",
        },
        BASE
        | {
            "Object ID": "3",
            "Object Number": "c",
            "Object Date": "ca. 1850",
            "Artist Display Name": "Anon B",
            "Metadata Date": "2026-12-01T04:54:21.21Z",
        },
    ]
    log = CleaningLogger(full_run=False, verbose=False)
    return log.run(pd.DataFrame(rows, dtype="str")), log


def test_all_17_steps_are_logged_with_explanations(cleaned):
    _, log = cleaned
    assert [record["step_no"] for record in log.records] == list(range(1, 18))
    assert len(STEPS) == 17
    assert all(record["problem"] and record["fix"] for record in log.records)


def test_first_row_is_cleaned(cleaned):
    row = cleaned[0].iloc[0]
    assert row["Title"] == "Two spaces"
    assert (row["year_begin"], row["year_end"], row["century"]) == (1797, 1798, 18)
    assert row["date_has_hijri"] and not row["date_is_uncertain"]
    assert (row["country"], row["country_is_uncertain"]) == ("Iran", True)
    assert (row["main_material"], list(row["materials"])) == ("paper", ["ink", "gold", "paper"])
    assert (row["classification_main"], row["classification_sub"]) == ("Textiles", "Woven")
    assert (row["height_cm"], row["depth_cm"]) == (21.27, 2.5)
    assert row["is_on_view"] and row["is_public_domain"]


def test_constant_column_dropped_and_rows_kept(cleaned):
    frame = cleaned[0]
    assert "Repository" not in frame
    assert len(frame) == 3
    assert frame["country"].tolist()[1:] == ["Unknown", "Unknown"]


def test_both_metadata_date_formats(cleaned):
    assert cleaned[0]["metadata_date"].tolist() == ["2025-01-30", "2025-01-30", "2026-12-01"]


def test_artists_keep_parallel_order(cleaned):
    artists = steps.explode_artists(cleaned[0])
    assert artists["display_name"].tolist() == ["Sa'di", "Hafiz", "Anon A", "Anon B"]
    assert artists["begin_year"].iloc[:2].tolist() == [1213, 1325]
    assert pd.isna(artists["end_year"].iloc[1])  # 9999 = yaşıyor
    assert pd.isna(artists["nationality"].iloc[1])


def test_artists_without_years_get_different_ids(cleaned):
    artists = steps.explode_artists(cleaned[0])
    assert artists["artist_id"].is_unique
    assert artists["artist_id"].gt(0).all()


def test_small_batch_does_not_drop_constant_columns():
    frame = pd.DataFrame([BASE | {"Object ID": "1", "Object Number": "a"}], dtype="str")
    result = CleaningLogger(full_run=False, verbose=False).run(frame)
    assert "Department" in result
    assert "Repository" not in result
