"""Veritabanındaki son temizlik log'undan İngilizce CLEANING_REPORT.md üretir.

Kullanım: python -m src.report
"""

import json
import sqlite3
from contextlib import closing

import pandas as pd

from src import config
from src.load import connect
from src.report_texts import ASSUMPTIONS, CHECK_NAMES, LOG_VALUES, OUT_OF_SCOPE, STEP_TEXTS


def latest_run(conn: sqlite3.Connection) -> tuple[pd.DataFrame, dict]:
    """Son tam çalıştırmanın log satırlarını ve ölçümlerini okur."""
    run_id = conn.execute("SELECT MAX(run_id) FROM cleaning_log").fetchone()[0]
    if run_id is None:
        raise RuntimeError("Temizlik log'u yok. Önce python run_pipeline.py çalıştırın.")
    log = pd.read_sql(
        "SELECT * FROM cleaning_log WHERE run_id = ? ORDER BY step_no", conn, params=[run_id]
    )
    json_columns = ["columns", "examples_before", "examples_after", "details"]
    log[json_columns] = log[json_columns].map(json.loads)
    metrics = pd.read_sql(
        "SELECT name, value FROM pipeline_metrics WHERE run_id = ?", conn, params=[run_id]
    ).set_index("name")["value"]
    return log, metrics.map(json.loads).to_dict()


def number(value: float) -> str:
    """Sayıyı Türkçe binlik ayraçla yazar: 15756 -> 15.756."""
    return f"{value:,}".replace(",", " ").replace(".", ",").replace(" ", ".")


def count(value: float) -> str:
    """Sayıyı İngilizce binlik ayraçla yazar: 15756 -> 15,756."""
    return f"{value:,}"


def cell(value) -> str:
    """Bir hücreyi Markdown tablosunu bozmayacak biçimde yazar."""
    if value is None:
        return "*(empty)*"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    text = str(LOG_VALUES.get(str(value), value)).replace("|", "\\|").replace("\r", "").replace("\n", " ⏎ ")
    return text if len(text) <= 160 else text[:157] + "..."


def markdown_table(frame: pd.DataFrame) -> str:
    """DataFrame'i Markdown tablosuna çevirir."""
    body = frame.astype("object").where(frame.notna(), None).map(cell)
    rows = "| " + body.iloc[:, 0].str.cat(body.iloc[:, 1:], sep=" | ") + " |"
    head = "| " + " | ".join(frame.columns) + " |"
    return "\n".join([head, "|" + "---|" * frame.shape[1], *rows])


def examples_table(step: dict) -> str:
    """Adımın önce/sonra örneklerini tek tabloda yan yana koyar."""
    before, after = pd.DataFrame(step["examples_before"]), pd.DataFrame(step["examples_after"])
    if before.empty:
        return "No examples."
    # Yeni sütunlardan örneklerin hepsinde boş olanlar yer kaplamasın; boşaltılmış eski
    # sütunlar ("||" -> boş) ise asıl gösterilmek istenen sonuçtur, kalır.
    useful = after.columns[after.notna().any() | after.columns.isin(before.columns)]
    return markdown_table(before.add_prefix("Before: ").join(after[useful].add_prefix("After: ")))


def details_text(step: dict) -> str:
    """Adıma özel ölçümleri açıklamalı maddeler olarak yazar."""
    d = step["details"]
    texts = {
        2: lambda: [
            f"Cells changed: {count(d['cells_changed'])}; {count(d['cells_to_null'])} of them were "
            "placeholders and became missing values."
        ],
        4: lambda: [
            f"Records that mention a century but could not be parsed (all departments): {count(d['unresolved'])}"
        ],
        5: lambda: [
            f"In Islamic Art, approximate dates: {count(d['approx_islamic'])}, uncertain dates: "
            f"{count(d['uncertain_islamic'])}, no year extracted: {count(d['no_year_islamic'])}"
        ],
        7: lambda: [f"Records with different countries (all departments): {count(d['different_countries'])}"],
        10: lambda: [
            f"Distinct country spellings in Islamic Art: {count(d['distinct_before_islamic'])} → "
            f"{count(d['distinct_after_islamic'])}",
            f"In all departments: {count(d['distinct_before_total'])} → {count(d['distinct_after_total'])}",
            f"Missing country (Islamic Art): {count(d['blank_islamic'])}; marked uncertain: "
            f"{count(d['uncertain_islamic'])}",
        ],
        12: lambda: [
            f"Islamic Art had {count(d['distinct_medium_islamic'])} distinct material texts "
            f"({count(d['distinct_medium_lowered_islamic'])} after only lowercasing); "
            f"{count(d['distinct_main_material_islamic'])} main materials remain.",
            f"No main material found: {count(d['no_main_material_islamic'])}",
        ],
        13: lambda: [f"Classifications with a hyphen in Islamic Art: {count(d['with_dash_islamic'])}"],
        14: lambda: [
            f"In Islamic Art, multi-line dimensions: {count(d['multi_line_islamic'])}, missing: "
            f"{count(d['blank_islamic'])}, no measurement extracted: {count(d['unparsed_islamic'])}"
        ],
        15: lambda: [
            f"In Islamic Art, converted from inches: {count(d['from_inches_islamic'])}, unit assumed "
            f"to be cm: {count(d['unit_assumed_islamic'])}, with a weight: {count(d['weights_islamic'])}",
            f"Emptied because the value is impossible: {count(d['impossible_islamic'])} (all departments: "
            f"{count(d['impossible_total'])})",
            f"Records whose inch and cm values conflict: {count(d['inch_cm_conflict_islamic'])} "
            "(e.g. \"15 1/4 in. (23.5 cm)\"; the inch value equals 38.7 cm)",
        ],
        17: lambda: [
            f"In Islamic Art, objects with several artists: {count(d['multi_artist_islamic'])}, objects "
            f"without an artist: {count(d['no_artist_islamic'])}",
            f"Truncated IDs shared by more than one artist: {count(d['truncated_ids_shared_by_artists'])}",
        ],
    }
    lines = texts.get(step["step_no"], list)()
    return "\n".join(f"- {line}" for line in lines)


def step_section(step: dict) -> str:
    """Tek bir temizlik adımının rapor bölümünü yazar."""
    name, problem, fix = STEP_TEXTS[step["step_no"]]
    details = details_text(step)
    return "\n\n".join(
        part
        for part in [
            f"### {step['step_no']}. {name}",
            f"**Columns:** {', '.join(LOG_VALUES.get(column, column) for column in step['columns'])}",
            f"**Problem:** {problem}",
            f"**Solution:** {fix}",
            f"**Rows affected:** {count(step['rows_affected'])} "
            f"(Islamic Art: {count(step['rows_affected_islamic'])})",
            details,
            examples_table(step),
        ]
        if part
    )


def validation_section(step: pd.Series) -> str:
    """Met yıllarıyla karşılaştırma sonucunu yazar."""
    d = step["details"]
    scores = pd.DataFrame(
        [
            ["Islamic Art", *d["islamic"].values()],
            ["All departments", *d["all_departments"].values()],
        ],
        columns=["Scope", "Compared", "Exact match (%)", f"Within ±{d['tolerance_years']} years (%)"],
    )
    common = pd.DataFrame(d["most_common_islamic"].items(), columns=["Date text", "Objects that do not match"])
    return "\n\n".join(
        [
            markdown_table(scores),
            "Most mismatches in Islamic Art come from a single phrase. For \"probably 8th–12th century\" "
            "the Met wrote 800–1300 in most records; by its own general rule this range should be "
            "700–1199. Texts that most often do not match:",
            markdown_table(common),
            "Largest mismatches (mostly typos on the Met's side):",
            markdown_table(pd.DataFrame(d["worst_islamic"])),
        ]
    )


def build_report(log: pd.DataFrame, metrics: dict) -> str:
    """Raporun tamamını Markdown olarak üretir."""
    timing = metrics["read_timing"]
    speedup = metrics["csv_read_seconds"] / timing["parquet_selective_seconds"]
    names = log["step_no"].map(lambda no: STEP_TEXTS[no][0])
    affected = log[["rows_affected", "rows_affected_islamic"]].map(count)
    summary = pd.concat([log["step_no"], names, affected], axis=1).set_axis(
        ["No", "Step", "Rows affected", "Islamic Art"], axis=1
    )
    checks = pd.DataFrame(metrics["checks"]).set_axis(["Check", "Problem records", "Result"], axis=1)
    checks["Check"] = checks["Check"].replace(CHECK_NAMES)
    checks["Result"] = checks["Result"].map({True: "✅ No problem", False: "⚠️ Needs review"})
    reading = pd.DataFrame(
        [
            ["CSV (full)", metrics["csv_mb"], metrics["columns_raw"], count(metrics["rows_raw"]),
             metrics["csv_read_seconds"]],
            ["Parquet (full)", metrics["parquet_mb"], timing["total_columns"],
             count(metrics["rows_clean"]), timing["parquet_full_seconds"]],
            ["Parquet (selective)", metrics["parquet_mb"], timing["selected_columns"],
             count(timing["selected_rows"]), timing["parquet_selective_seconds"]],
        ],
        columns=["Read", "File (MB)", "Columns", "Rows", "Time (s)"],
    )
    return "\n\n".join(
        [
            "# Cleaning Report: Met Museum Islamic Art",
            "> This file is generated automatically from the cleaning log by `src/report.py`; it is not "
            "edited by hand.",
            "## Summary",
            f"- Raw data: {count(metrics['rows_raw'])} rows, {metrics['columns_raw']} columns\n"
            f"- Clean data: {count(metrics['rows_clean'])} rows, {metrics['columns_clean']} columns "
            "(no row was deleted)\n"
            f"- Islamic Art objects loaded into the database: {count(timing['selected_rows'])}\n"
            f"- Cleaning steps: {len(log)}",
            "The raw file is never changed. Uncertain records are not deleted; they are marked with flag "
            "columns. Cleaning uses only vectorized pandas/numpy functions.",
            markdown_table(summary),
            "## Steps",
            *map(step_section, log.to_dict("records")),
            "## Validation: comparison with the Met's years",
            validation_section(log.loc[log["step_no"].eq(6)].iloc[0]),
            "## Checks that found no problem (Islamic Art)",
            markdown_table(checks),
            "## Assumptions",
            "\n".join(f"- {text}" for text in ASSUMPTIONS),
            "## Problems left out of scope",
            "\n".join(f"- {text}" for text in OUT_OF_SCOPE),
            "## Parquet gains",
            markdown_table(reading),
            "`src/load.py` reads only the columns it needs and only the Islamic Art rows from Parquet. "
            f"This is about **{speedup:.0f} times** faster than reading the whole CSV. Times were "
            "measured in this run and vary by computer.",
        ]
    ) + "\n"


def main() -> None:
    """Raporu üretip proje köküne yazar."""
    with closing(connect()) as conn:
        log, metrics = latest_run(conn)
    config.REPORT_MD.write_text(build_report(log, metrics), encoding="utf-8", newline="\n")
    print(f"Rapor yazıldı: {config.REPORT_MD.name}")


if __name__ == "__main__":
    main()
