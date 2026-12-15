"""Temizlik adımlarının kaydı: etkilenen satır sayısı ve önce/sonra örnekleri."""

import json
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src import config

STEPS = []  # @step ile kaydedilen adım fonksiyonları


def step(no: int, name: str, columns: list[str]):
    """Bir fonksiyonu numaralı temizlik adımı olarak kaydeden dekoratör."""

    def register(func):
        func.no, func.step_name, func.columns = no, name, columns
        STEPS.append(func)
        return func

    return register


def docstring_part(func, label: str) -> str:
    """Docstring'deki 'Sorun:' veya 'Çözüm:' bölümünü tek satır olarak döndürür."""
    match = re.search(rf"{label}:(.*?)(?=\n\s*(?:Sorun|Çözüm):|\Z)", func.__doc__, re.S)
    return " ".join(match.group(1).split()) if match else ""


def changed(before: pd.Series, after: pd.Series) -> pd.Series:
    """Değeri değişen satırların maskesi (iki tarafı da boş olanlar değişmemiş sayılır)."""
    same = before.eq(after).fillna(False).astype(bool) | (before.isna() & after.isna())
    return ~same


class CleaningLogger:
    """Adımları sırayla çalıştırır ve kayıtlarını biriktirir."""

    def __init__(self, full_run: bool = True, verbose: bool = True):
        self.full_run = full_run  # False: API'den gelen küçük parti
        self.verbose = verbose
        self.records: list[dict] = []
        self.current = None

    def run(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tüm adımları uygular; hata olursa hangi adımda olduğunu bildirir."""
        # Döngü veri satırları üzerinde değil, 17 adım fonksiyonu üzerindedir.
        for func in sorted(STEPS, key=lambda f: f.no):
            self.current = func
            start = time.perf_counter()
            try:
                df = func(df, self)
            except Exception as error:
                raise RuntimeError(f"Adım {func.no} ({func.step_name}): {error}") from error
            record = self.records[-1]
            record["seconds"] = round(time.perf_counter() - start, 2)
            if self.verbose:
                print(
                    f"  {func.no:>2}. {func.step_name}: {record['rows_affected']:,} satır "
                    f"(İslam Sanatı {record['rows_affected_islamic']:,}), {record['seconds']} sn"
                )
        return df

    def record(
        self,
        df: pd.DataFrame,
        mask: pd.Series,
        before: pd.DataFrame,
        after: pd.DataFrame,
        details: dict | None = None,
        example_mask: pd.Series | None = None,
    ) -> None:
        """Çalışan adımın etkisini ve İslam Sanatı öncelikli örneklerini kaydeder.

        example_mask verilirse örnekler yalnızca o satırlardan seçilir.
        """
        mask = mask.fillna(False).astype(bool)
        islamic = mask & df["Department"].eq(config.DEPARTMENT_NAME)
        wanted = mask if example_mask is None else mask & example_mask
        wanted_islamic = islamic & wanted
        pool = before[wanted_islamic if wanted_islamic.any() else wanted]
        index = pool.drop_duplicates().head(config.EXAMPLES_PER_STEP).index
        self.records.append(
            {
                "step_no": self.current.no,
                "step_name": self.current.step_name,
                "columns": self.current.columns,
                "problem": docstring_part(self.current, "Sorun"),
                "fix": docstring_part(self.current, "Çözüm"),
                "rows_affected": int(mask.sum()),
                "rows_affected_islamic": int(islamic.sum()),
                "examples_before": to_records(before.loc[index]),
                "examples_after": to_records(after.loc[index]),
                "details": details or {},
            }
        )


def to_records(df: pd.DataFrame) -> list[dict]:
    """DataFrame'i JSON'a uygun kayıt listesine çevirir (boş değer -> null)."""
    return json.loads(df.to_json(orient="records", force_ascii=False))


def save_json(data: dict, path: Path) -> None:
    """Log sözlüğünü okunur JSON olarak kaydeder."""

    def plain(value):
        return value.item() if isinstance(value, np.generic) else str(value)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=plain), encoding="utf-8"
    )
