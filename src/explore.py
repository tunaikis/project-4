"""Ham verinin keşfi: İslam Sanatı satırlarında sütun profili ve kirli örnekler.

Kullanım: python -m src.explore
"""

import pandas as pd

from src import config

# Sorun adı -> (sütun, düzenli ifade, ilk incelemede ölçülen sayı)
PROBLEM_PATTERNS = {
    "Hicri tarih (AH)": ("Object Date", r"\bA\.?H\.?\b", 671),
    "Yüzyıl ifadesi": ("Object Date", r"(?i)centur", 13844),
    "Yaklaşık tarih (ca.)": ("Object Date", r"(?i)\bca\b", 729),
    "Belirsiz tarih": ("Object Date", r"(?i)\bor\b|\?", 90),
    "Ülkede | ayracı": ("Country", r"\|", 324),
    "Ülkede or": ("Country", r"(?i)\bor\b", 569),
    "Ülkede probably/possibly": ("Country", r"(?i)probably|possibly", 296),
    "Ülkede present-day": ("Country", r"(?i)present[- ]day", 341),
    "Malzemede ;": ("Medium", r";", 11046),
    "Sınıflandırmada -": ("Classification", r"-", 2763),
    "Çok satırlı boyut": ("Dimensions", r"\n", 13623),
    "Boyutta ağırlık": ("Dimensions", r"(?i)\bwt\b|weight|\bkg\b|\d\s*g\)", 1577),
    "Dolu galeri": ("Gallery Number", r".", 1086),
    "Sanatçısı olan": ("Constituent ID", r".", 776),
    "Birden çok sanatçı": ("Artist Display Name", r"\|", 226),
}


def profile_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Her sütun için boş oranı, farklı değer sayısı ve en sık değeri döndürür."""
    return pd.DataFrame(
        {
            "bos_%": (df.isna().mean() * 100).round(1),
            "farkli": df.nunique(),
            "en_sik": df.describe().loc["top"].astype("str").str.slice(0, 50),
        }
    )


def main() -> None:
    """Profili ve beklenen sayılarla karşılaştırmayı yazdırır."""
    df = pd.read_csv(config.RAW_CSV, dtype=str, encoding="utf-8-sig")
    df = df[df["Department"] == config.DEPARTMENT_NAME]
    print(f"{config.DEPARTMENT_NAME}: {len(df):,} satır\n")
    print(profile_columns(df).to_string())
    # Sabit sayıda desen üzerinde raporlama döngüsü; satır işleyen döngü değildir.
    for name, (column, pattern, expected) in PROBLEM_PATTERNS.items():
        mask = df[column].str.contains(pattern, na=False)
        print(f"\n## {name}: {mask.sum():,} (beklenen {expected:,})")
        print("   " + "\n   ".join(df.loc[mask, column].drop_duplicates().head(4).map(repr)))


if __name__ == "__main__":
    main()
