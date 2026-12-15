"""Script 1: ham CSV -> 17 temizlik adımı -> Parquet + temizlik log'u.

Kullanım: python -m src.clean
"""

import time

import pandas as pd

from src import config
from src.cleaning import steps  # noqa: F401  (adımları kaydeder)
from src.cleaning.logger import CleaningLogger, save_json, to_records

# Web sayfasındaki kirli örnekler: sorun adı -> (sütun, düzenli ifade)
DIRTY_PATTERNS = {
    "Hicri tarihler": ("Object Date", r"\bAH\b"),
    "Yüzyıl ifadeleri": ("Object Date", r"(?i)centur"),
    "Yaklaşık tarihler (ca.)": ("Object Date", r"(?i)\bca\b"),
    "Belirsiz tarihler": ("Object Date", r"(?i)\bor\b|\?|probably|possibly"),
    "Ülke tekrarları (|)": ("Country", r"\|"),
    "Belirsiz ülkeler": ("Country", r"(?i)\bor\b|probably|possibly"),
    "Modern ülke ifadeleri": ("Country", r"(?i)present-day"),
    "Malzeme ve teknik aynı hücrede": ("Medium", r";"),
    "Birleşik sınıflandırma": ("Classification", r"-"),
    "Çok satırlı boyutlar": ("Dimensions", r"\n"),
    "Birimsiz boyutlar": ("Dimensions", r"^L ?[\d.]+ ?x ?W ?[\d.]+ ?x ?H ?[\d.]+$"),
    '"|" yer tutucuları': ("Artist Gender", r"^\|+$"),
    "Paralel sanatçı listeleri": ("Artist Display Name", r"\|"),
    "Birleşik ve kesik sanatçı ID'leri": ("Constituent ID", r"^\d{10,}$"),
}


def read_raw() -> pd.DataFrame:
    """Ham CSV'yi tüm sütunlar metin olacak şekilde okur."""
    return pd.read_csv(config.RAW_CSV, dtype=str, encoding="utf-8-sig")


def profile_raw(df: pd.DataFrame) -> dict:
    """Ham İslam Sanatı satırlarının boşluk oranları ve sorun türüne göre örnekleri."""
    part = df[df["Department"].eq(config.DEPARTMENT_NAME)]
    nulls = pd.DataFrame(
        {"column": part.columns, "null_pct": (part.isna().mean() * 100).round(1).to_numpy()}
    )

    def sample(pattern: tuple[str, str]) -> dict:
        column, regex = pattern
        values = part.loc[part[column].str.contains(regex, na=False), column]
        return {
            "column": column,
            "count": int(len(values)),
            "examples": values.drop_duplicates().head(6).tolist(),
        }

    # 14 sorun türü üzerinde dolaşır; satır döngüsü değildir.
    samples = {name: sample(pattern) for name, pattern in DIRTY_PATTERNS.items()}
    return {"null_pct": to_records(nulls), "samples": samples}


def main() -> dict:
    """Temizliği çalıştırır, Parquet ve JSON dosyalarını yazar."""
    start = time.perf_counter()
    raw = read_raw()
    csv_seconds = time.perf_counter() - start
    print(f"CSV okundu: {raw.shape[0]:,} satır x {raw.shape[1]} sütun, {csv_seconds:.1f} sn")
    profile = profile_raw(raw)

    log = CleaningLogger()
    clean = log.run(raw)
    checks = steps.run_checks(clean)
    artists = steps.explode_artists(clean)

    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(config.CLEAN_PARQUET, index=False)
    artists.to_parquet(config.CLEAN_ARTISTS_PARQUET, index=False)
    result = {
        "rows_raw": len(raw),
        "columns_raw": raw.shape[1],
        "rows_clean": len(clean),
        "columns_clean": clean.shape[1],
        "csv_read_seconds": round(csv_seconds, 2),
        "csv_mb": round(config.RAW_CSV.stat().st_size / 1e6, 1),
        "parquet_mb": round(config.CLEAN_PARQUET.stat().st_size / 1e6, 1),
        "clean_seconds": round(time.perf_counter() - start, 1),
        "data_as_of": clean["metadata_date"].max(),
        "checks": checks,
        "raw_profile": profile,
        "steps": log.records,
    }
    save_json(result, config.CLEANING_LOG_JSON)
    print(f"Kaydedildi: {config.CLEAN_PARQUET.name} ({result['parquet_mb']} MB), {result['clean_seconds']} sn")
    return result


if __name__ == "__main__":
    main()
