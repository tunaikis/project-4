"""İngilizce rapor metinlerinin eksiksiz olduğunu denetleyen testler."""

import re
from pathlib import Path

from src.cleaning import steps
from src.report_texts import STEP_TEXTS

ROOT = Path(__file__).resolve().parents[1]


def test_every_step_has_english_text():
    numbers = {int(m.group(1)) for m in map(re.compile(r"step_(\d+)").match, dir(steps)) if m}
    assert numbers == set(STEP_TEXTS)


def test_report_has_no_turkish_letters():
    report = (ROOT / "CLEANING_REPORT.md").read_text(encoding="utf-8")
    assert re.findall("[ğışĞİŞçöüÇÖÜ]", report) == []
