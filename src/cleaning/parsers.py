"""Metin ayrıştırıcıları: tarih, ülke, malzeme, sınıflandırma ve boyut.

Her fonksiyon bir Series alır, aynı indeksli Series/DataFrame döndürür ve
yalnızca vektörel pandas/numpy fonksiyonları kullanır.
"""

import numpy as np
import pandas as pd

from src import config

# ---------------------------------------------------------------- Yardımcılar


def on_unique(values: pd.Series, parser) -> pd.DataFrame:
    """Ayrıştırıcıyı yalnızca farklı değerlere uygular, sonucu satırlara dağıtır."""
    codes, uniques = pd.factorize(values)
    parsed = parser(pd.Series(uniques, dtype="str"))
    frame = parsed.to_frame("value") if isinstance(parsed, pd.Series) else parsed
    return frame.reindex(codes).set_axis(values.index)  # boş değerin kodu -1 -> NaN


def to_number(text: pd.Series) -> pd.Series:
    """Metni float'a çevirir; çevrilemeyen NaN olur."""
    return pd.to_numeric(text, errors="coerce").astype("float64")


def blank_to_na(text: pd.Series) -> pd.Series:
    """Kırpılmış metni döndürür; boş metin NaN olur."""
    text = text.astype("str").str.strip()
    return text.mask(text.eq(""))


# ---------------------------------------------------------------- Tarih

_DASH = r"\s*[–—-]\s*"
_ORD = r"(?:st|nd|rd|th)"
HIJRI = r"\bA\.?H\.?(?![A-Za-z])"
_HIJRI_VALUE = (
    rf"(?:\d{{1,2}}{_ORD}\s+century|\d{{1,4}}\s*\??(?:{_DASH}\d{{1,4}}\s*\??)?)"
    rf"\s*{HIJRI}\s*\??\s*[/;]?\s*"
    rf"|{HIJRI}\s*\d{{1,4}}(?:{_DASH}\d{{1,4}})?\s*[/;]?\s*"
)
_PART = r"(?:first|second|third|fourth|last|1st|2nd|3rd|4th)\s+(?:half|quarter|third)"
_TOKEN = (
    rf"(?:\b(?P<mod>early|mid|late|{_PART})(?:\s+of)?(?:\s+the)?[\s–-]*)?"
    rf"(?:(?P<cent>\b\d{{1,2}}){_ORD}(?!\s*(?:dynasty|millennium|half|quarter|third))"
    r"(?:\s*centur(?:y|ies))?"
    r"|(?P<y1>(?<!\d)\d{1,6})(?P<s1>'?s\b)?"
    rf"(?:\s*[–—/-]\s*(?P<y2>\d{{1,2}})(?P<s2>s\b)?(?!\d|{_ORD}))?(?![\d%]|{_ORD}))"
    r"\s*\??\s*(?P<era>bce|ce)?(?P<range>\s*[–—-])?"
)
# Met'in İslam Sanatı'nda kullandığı kural: early 0-25, mid 25-75, late 75-99.
_OFFSETS = pd.DataFrame.from_dict(
    {
        "early": (0, 25),
        "mid": (25, 75),
        "late": (75, 99),
        "first half": (0, 50),
        "second half": (50, 99),
        "last half": (50, 99),
        "first quarter": (0, 25),
        "second quarter": (25, 50),
        "third quarter": (50, 75),
        "fourth quarter": (75, 99),
        "last quarter": (75, 99),
        "first third": (0, 33),
        "second third": (33, 66),
        "third third": (66, 99),
        "last third": (66, 99),
    },
    orient="index",
    columns=["low", "high"],
)
_ORDINAL_WORDS = {r"^1st": "first", r"^2nd": "second", r"^3rd": "third", r"^4th": "fourth"}


def has_hijri(text: pd.Series) -> pd.Series:
    """Metinde Hicri takvim işareti (AH) var mı?"""
    return text.str.contains(HIJRI, na=False)


def extract_ce_text(text: pd.Series) -> pd.Series:
    """Hicri kısmı atıp miladi kısmı bırakır; miladi yoksa Hicri yılı çevirir."""
    hijri = has_hijri(text)
    # Son hanesi okunamayan yıl: "98? CE" -> "980s CE"
    readable = text.str.replace(r"\b(\d{2})\?\s*(?=CE)", r"\g<1>0s ", regex=True)
    stripped = readable.str.replace(_HIJRI_VALUE, " ", regex=True)
    stripped = stripped.str.replace(r"\s+", " ", regex=True).str.strip()
    no_ce = hijri & ~stripped.str.contains(r"\d{3}|centur", na=False)
    years = text.where(no_ce).str.extract(
        rf"(\d{{1,4}})\s*\??(?:{_DASH}(\d{{1,4}})\s*\??)?\s*{HIJRI}"
    )
    begin = to_number(years[0])
    end = to_number(years[1]).fillna(begin)
    converted = _hijri_to_ce(begin) + "–" + _hijri_to_ce(end) + " CE"
    # "4 AH?/4 CE ?": haneleri okunamayan tarih; yanlış yıl üretmektense boş bırakılır
    converted = converted.where(begin.ge(100), "")
    return stripped.where(~(no_ce & begin.notna()), converted).where(hijri, text)


def _hijri_to_ce(year: pd.Series) -> pd.Series:
    """Hicri yılı yaklaşık miladi yıla çevirir (Hicri yıl ~11 gün daha kısadır)."""
    return np.floor(year * 0.970229 + 621.57).astype("Int64").astype("str")


def _normalize_date_text(text: pd.Series) -> pd.Series:
    """Çağ kısaltmalarını ve bileşik ifadeleri tek biçime getirir."""
    return (
        text.str.lower()
        # Yazım hataları ve kısaltmalar: "centruy", "12tth", "late13th", "3rd qtr."
        .str.replace("centruy", "century", regex=False)
        .str.replace(r"(\d)tth\b", r"\1th", regex=True)
        .str.replace(r"\b(early|mid|late)(\d)", r"\1 \2", regex=True)
        .str.replace(r"\bqtr\b\.?", "quarter", regex=True)
        .str.replace(r"(\d),(\d{3})(?!\d)", r"\1\2", regex=True)
        .str.replace(r"\bb\.?\s?c\b(?:\.?\s?e\b)?\.?", "bce", regex=True)
        .str.replace(r"\b(?:a\.?\s?d|c\.?\s?e)\b\.?", "ce", regex=True)
        # Öne yazılan çağ: "a.d. 200" -> "200 ce" ("1436 ce 5" gibi sona yazılan hariç)
        .str.replace(
            rf"(?<![\d?]\s)(?<![\w?])ce\s+(\d+)(?!\d|{_ORD})", r"\1 ce", regex=True
        )
        # "early to mid-19th", "mid–late 19th" -> "early 19th–mid 19th"
        .str.replace(
            rf"\b(early|mid)[\s–-]*(?:to|or)?[\s–-]*(mid|late)[\s–-]+(\d+{_ORD})",
            r"\1 \3–\2 \3",
            regex=True,
        )
    )


def parse_years(text: pd.Series) -> pd.DataFrame:
    """Tarih metninden year_begin ve year_end çıkarır.

    Metindeki her tarih parçası ayrı bulunur; eserin aralığı parçaların en
    erken başlangıcı ile en geç bitişidir. Milattan önceki yıllar negatiftir.
    """
    clean = _normalize_date_text(text)
    token = clean.str.extractall(_TOKEN)
    row = token.index.get_level_values(0)
    has_century = clean.str.contains("centur", na=False).reindex(row).to_numpy(bool)
    century = to_number(token["cent"])
    year1, year2 = to_number(token["y1"]), to_number(token["y2"])

    # "2nd–1st century BCE": çağı yazılmamış parça, sonraki parçanın çağını alır.
    next_era = token["era"].groupby(level=0).bfill()
    bce = next_era.eq("bce").fillna(False).astype(bool)
    # Bir-iki haneli sayı ancak çağı belliyse yıldır; yoksa ay günü vb. olabilir.
    era_known = token["era"].notna() | (token["range"].notna() & next_era.notna())
    valid_year = year1.gt(0) & (year1.ge(100) | era_known) & (bce | year1.le(config.MAX_YEAR))
    valid = (century.gt(0) & has_century) | valid_year

    modifier = token["mod"].str.replace(r"\s+", " ", regex=True)
    offsets = _OFFSETS.reindex(modifier.replace(_ORDINAL_WORDS, regex=True)).set_axis(token.index)
    low, high = offsets["low"].fillna(0), offsets["high"].fillna(99)

    plural = token["s1"].notna()
    # "700s" ve "late 1800s" yüzyıldır; "1900s" ve "1970s" on yıldır.
    plural_century = plural & year1.mod(100).eq(0) & (year1.lt(1000) | modifier.notna())
    span = np.select([century.notna() | plural_century, plural], [100, 10], default=0)
    base = np.select(
        [century.notna() & bce, century.notna(), bce],
        [-century * 100, (century - 1) * 100, -year1],
        default=year1,
    )
    begin = base + np.floor(low * span / 100)
    end = base + np.floor(high * span / 100)

    # Kısaltılmış bitiş yılı: "1797–98" -> 1798, "1904–5" -> 1905
    unit = np.where(token["y2"].str.len().eq(1), 10, 100)
    full_end = np.floor(year1 / unit) * unit + year2 + np.where(token["s2"].notna(), 9, 0)
    end = np.select([year2.notna() & bce, year2.notna()], [-year2, np.fmax(full_end, end)], end)

    parts = pd.DataFrame({"begin": begin, "end": end}, index=token.index)[valid]
    by_row = parts.groupby(level=0)
    low_high = pd.concat([by_row.min(), by_row.max()], axis=1)
    return pd.DataFrame(
        {"year_begin": low_high.min(axis=1), "year_end": low_high.max(axis=1)}
    ).reindex(text.index).astype("Int64")


def is_approximate(text: pd.Series) -> pd.Series:
    """'ca.' / 'circa' ifadesi var mı?"""
    return text.str.contains(r"(?i)\b(?:ca|circa)(?![a-z])|\bc\.\s*\d", na=False)


def is_uncertain_date(text: pd.Series) -> pd.Series:
    """or, (?), probably, possibly gibi belirsizlik ifadesi var mı?"""
    return text.str.contains(
        r"(?i)\bor\b|\?|\b(?:probably|possibly|perhaps|presumably|uncertain|unknown)\b", na=False
    )


def year_to_century(year: pd.Series) -> pd.Series:
    """Yılı yüzyıla çevirir: 1800 -> 19, 1899 -> 19, MÖ 900 -> -9."""
    value = year.astype("float64")
    century = np.where(value.ge(0), value // 100 + 1, -np.ceil(-value / 100))
    return pd.Series(century, index=year.index).astype("Int64")


# ---------------------------------------------------------------- Ülke

_DIRECTION = (
    r"(?:(?:north|south|east|west)(?:[- ]?(?:east|west|central))?(?:ern)?|central|sothern)"
)
# Yön sözcüğü adın parçası olan yerler; bunlardan yön atılmaz.
_KEEP_DIRECTION = (
    r"(?i)^(?:(?:north|south) (?:korea|macedonia|pacific)|south (?:sudan|africa)|"
    rf"{_DIRECTION} (?:asia|africa|europe|america|islamic lands|samoa|indies|timor)|"
    r"central african republic)$"
)
_AND_IN_NAME = (
    r"(?i)\b(bosnia|trinidad|antigua|serbia|wallis|saint kitts|são tomé|turks|saint vincent)"
    r"\s+and\s+"
)
COUNTRY_ALIASES = {
    "Tunesia": "Tunisia",
    "Indiaal": "India",
    "Kirghiztan": "Kyrgyzstan",
    "The Netherlands": "Netherlands",
    "Burma": "Myanmar",
    "Nishapur": "Iran",
    "Byzantine Egypt": "Egypt",
    "Cairo": "Egypt",
    "Baghdad": "Iraq",
    "Sri lanka": "Sri Lanka",
    "Eastern islamic lands": "Eastern Islamic lands",
    "Western Islamic Lands": "Western Islamic lands",
}


def pick_first_country(country: pd.Series) -> pd.DataFrame:
    """'|' ile ayrılmış listeden ilk ülkeyi alır; farklı ülkeler varsa bayrak koyar."""
    parts = blank_to_na(country.str.split("|").explode()).dropna()
    first = parts.groupby(level=0).first()
    count = parts.str.lower().groupby(level=0).nunique()
    return pd.DataFrame(
        {"country": first.reindex(country.index), "multiple": count.reindex(country.index).gt(1)}
    )


def is_uncertain_country(country: pd.Series) -> pd.Series:
    """or / and / probably / possibly / (?) ile birden çok olası ülke var mı?"""
    return country.str.replace(_AND_IN_NAME, r"\1 & ", regex=True).str.contains(
        r"(?i)\b(?:or|and|probably|possibly|perhaps|reputedly)\b|\?", na=False
    )


def resolve_uncertain_country(country: pd.Series) -> pd.Series:
    """Belirsizlik sözcüklerini atar ve sayılan ülkelerden ilkini bırakır."""
    return (
        country.str.replace(_AND_IN_NAME, r"\1 & ", regex=True)
        .str.replace(r"\s*[(\[][^)\]]*[)\]]?", "", regex=True)
        .str.replace(r"(?i)\b(?:probably|possibly|perhaps|reputedly)\b|\?", "", regex=True)
        # "Central or Southern India" -> "Southern India": iki yön tek ülkeyi niteler
        .str.replace(rf"(?i)\b{_DIRECTION}\s+(?:or|and)\s+(?={_DIRECTION}\s)", "", regex=True)
        .str.replace(r"(?i)^\s*from\s+(?:the\s+)?", "", regex=True)
        .str.split(r"(?i)\s+(?:or|and)\s+|[,;]", regex=True)
        .str[0]
        .str.replace(" & ", " and ", regex=False)
        .str.strip()
    )


def strip_modern_prefix(country: pd.Series) -> pd.Series:
    """'present-day Uzbekistan' -> 'Uzbekistan'."""
    return country.str.replace(
        r"(?i)^(?:(?:present|modern)[- ]day|modern(?!\s+cast))\s+", "", regex=True
    ).str.strip()


def standardize_country(country: pd.Series) -> pd.Series:
    """Yön öneki, harf büyüklüğü ve yazım hatalarını giderip tek ad bırakır."""
    keep = country.str.contains(_KEEP_DIRECTION, na=False)
    name = country.where(
        keep, country.str.replace(rf"(?i)^{_DIRECTION}\s+", "", regex=True)
    )
    name = (name.str.slice(0, 1).str.upper() + name.str.slice(1)).replace(COUNTRY_ALIASES)
    # "Modern cast of 39.40.39a" gibi ülke olmayan metinler
    return name.mask(name.str.contains(r"\d", na=False) | name.eq(""))


# ---------------------------------------------------------------- Malzeme

_LINE_LABEL = r"(?m)^\s*[A-Z][\w ()/&-]{0,40}:\s*"
_NO_MEDIUM = r"(?i)no medium available"
_NOT_MATERIAL = (
    r"(?:ground|(?:.*\s)?(?:weave|weft|warp|pile)|.*colou?rless|colou?r|"
    r"(?:light |dark |pale )?(?:green|blue|black|white|red|yellow|brown|purple|greenish|bluish)|"
    r"transparent|translucent|opaque|polychrome|"
    r"openwork|filigree|granulation|wire chain|chain|bell|wire|terminal|"
    r"(?:.*\s)?(?:decoration|beading|pendant|technique|work)|chased|fire[- ]gilded|gilded|gilt|"
    r"carved|painted|glazed|cast|incised|inlaid|engraved|embroidered|woven|cut|details?|"
    r"decorated|fabricated|enameled|punched|repoussé|relief|set|originally set|loop|loop chain|"
    r"connecting link|sheet|metallic|.*\stinge|yellowish|jewel|fabric|"
    r"edition|others?|various|unidentified|unknown|etc|.)"
)
_FILLER_WORDS = (
    r"\b(?:probably|possibly|perhaps|some|traces? of|details? in|undyed|dyed|applied|decorative|"
    r"stamped|embossed|carved|table[- ]?cut|cabochon|imported|"
    r"slightly domed|an?|the)\b"
)
# Malzeme adından sonra gelen işlem sözcükleri: "linen embroidered" -> "linen"
_TRAILING_WORDS = (
    r"(?<!composite) (?:ground|set|body|fabricated|decorated|embroidered|colored|cast|inlaid|"
    r"residue|foundation|overlaid|marquetry|veneer)$"
)
_MATERIAL_HEAD = (
    r"^.*\s(paper|canvas|parchment|vellum|leather|linen|silk|wool|cotton|glass|marble|"
    r"limestone|sandstone|wood|stone|porcelain|bronze|brass|ivory|earthenware|stonepaste|velvet)$"
)
_MATERIAL_ALIASES = {
    r"^(?:metal(?:lic)?|gold|silver|gilt)(?:[- ]wrapped)?[- ]thread$": "metal thread",
    r"^(silver|gold|copper|brass|iron|silk|cotton|wool|linen)"
    r" (?:wire|sheet|shot|foil|leaf|thread|yarn)$": r"\1",
    r"^papier[- ]m[aâ]ch[eé]$": "papier-mâché",
    r"^water colou?r$": "watercolor",
    r"^opaque water colou?r$": "opaque watercolor",
    r"^mother[- ]of[- ]pearl$": "mother-of-pearl",
    r"^gypsum plaster$": "gypsum",
    r"^(?:pierced )?(?:sheet (gold|silver)|(gold|silver) foil).*$": r"\1\2",
    r"^(?:silver[- ]gilt|gilded silver|silve)$": "silver",
    # Gerçek verideki yazım hataları
    r"^ea\w*r?\w*h?\w*n?ware$": "earthenware",
    r"^(?:papaer|paperg)$": "paper",
    r"^paste[- ]?boa(?:r)?d$": "pasteboard",
    r"^lap[iu]s[- ]lazuli$": "lapis lazuli",
    r"^rock-crystal$": "rock crystal",
    r"^calcedony$": "chalcedony",
}


def split_medium(medium: pd.Series) -> pd.DataFrame:
    """'Stucco; carved' -> medium 'Stucco', technique 'carved'."""
    known = medium.mask(medium.str.contains(_NO_MEDIUM, na=False))
    parts = known.str.split(";", n=1, expand=True).reindex(columns=[0, 1])
    return pd.DataFrame({"medium": blank_to_na(parts[0]), "technique": blank_to_na(parts[1])})


def normalize_material(token: pd.Series) -> pd.Series:
    """Tek bir malzeme adını küçük harfe, tekil forma ve standart ada çevirir."""
    name = (
        token.str.lower()
        .str.replace(r"\([^)]*\)?|[?\[\]().:\"]", " ", regex=True)
        .str.replace(r"^.*\bground of\s+", "", regex=True)
        .str.replace(_FILLER_WORDS, " ", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip(" -")
        .str.replace(r"ies$", "y", regex=True)
        .str.replace(r"(ch|sh|x)es$", r"\1", regex=True)
        .str.replace(r"(?<!canva)(?<![sui])s$", "", regex=True)
        .str.replace(_TRAILING_WORDS, "", regex=True)
        .str.replace(_MATERIAL_HEAD, r"\1", regex=True)
        .replace(_MATERIAL_ALIASES, regex=True)
    )
    usable = (
        name.notna()
        & name.ne("")
        & ~name.str.fullmatch(_NOT_MATERIAL, na=False)
        & ~name.str.contains(r"\d", na=False)
        & name.str.len().le(40)
    )
    return name.where(usable.fillna(False).astype(bool))


def parse_materials(medium_raw: pd.Series) -> pd.DataFrame:
    """Tüm malzemeleri ('|' ile birleşik) ve ana malzemeyi çıkarır.

    Ana malzeme, 'on X' kalıbı varsa X'tir ("Ink on paper" -> paper), yoksa ilk
    malzemedir. Noktalı virgülden sonrası teknik olduğu için hesaba katılmaz.
    """
    body = (
        medium_raw.mask(medium_raw.str.contains(_NO_MEDIUM, na=False))
        .str.replace("\r", "", regex=False)
        .str.replace(_LINE_LABEL, "", regex=True)
        .str.replace(r";[^\n]*", "", regex=True)
        .str.replace(r"\([^)]*\)", " ", regex=True)
    )
    separators = r"(?i)[,/\n&]|\b(?:and|or|with|on|in|over|from|mounted)\b"
    tokens = normalize_material(body.str.split(separators, regex=True).explode()).dropna()
    first = tokens.groupby(level=0).first().reindex(medium_raw.index)

    support = body.str.extract(
        r"(?i)\bon\s+([^,/\n]+?)(?=[,/\n]|\b(?:and|or|with|on|in|mounted)\b|$)"
    )[0]
    main = normalize_material(support).fillna(first)
    pairs = pd.concat([tokens, main.dropna()]).rename("material").rename_axis("row").reset_index()
    joined = pairs.drop_duplicates().groupby("row")["material"].agg("|".join)
    return pd.DataFrame({"main_material": main, "materials": joined.reindex(medium_raw.index)})


# ---------------------------------------------------------------- Sınıflandırma


def split_classification(value: pd.Series) -> pd.DataFrame:
    """'Textiles-Woven' -> ana 'Textiles', alt 'Woven'. '|' varsa ilk sınıf alınır."""
    first = blank_to_na(value.str.split("|").str[0])
    first = first.mask(first.str.lower().eq("(not assigned)"))
    parts = first.str.split("-", n=1, expand=True).reindex(columns=[0, 1])
    main = blank_to_na(parts[0])
    return pd.DataFrame(
        {
            "classification_main": main.str.slice(0, 1).str.upper() + main.str.slice(1),
            "classification_sub": blank_to_na(parts[1]),
        }
    )


# ---------------------------------------------------------------- Boyut

_NUM = r"(?:\d+(?:\.\d+)?|\.\d+)"
_LABELS = {
    "height": r"(?:H|HT|Ht|Hgt|(?i:height))",
    "width": r"(?:W|(?i:width))",
    "depth": r"(?:D|(?i:depth))",
    "diameter": r"(?:(?i:diam|diameter)|Dia|DIA)",
    "length": r"(?:L|Lgth|(?i:length))",
    "thickness": r"(?:Th|(?i:thickness))",
}
_ANY_LABEL = r"(?:H|W|D|L|Ht|Diam|Th)"
_WEIGHT_LABEL = r"(?i:wt|weight|weighs)"


def _label_pattern(label: str) -> str:
    """Etiketten sonraki ölçüyü, satır sonuna ya da sonraki büyük harfe kadar yakalar."""
    return (
        rf"(?<![A-Za-z]){label}(?![A-Za-z])[.:]*\s*"
        rf"(?:(?:of|at|with|without|incl|including|\()[^\d\n]{{0,40}}"
        rf"|[A-Za-z][A-Za-z ]{{2,25}}(?=:))?[.:\s]*(\.?\d[^\nA-Z]*)"
    )


def is_unitless_lwh(text: pd.Series) -> pd.Series:
    """Birim yazılmamış 'L 4 x W 3 x H 2' kalıbı mı?"""
    return text.str.contains(
        rf"^\s*L\.?\s*{_NUM}\s*[x×]\s*W\.?\s*{_NUM}\s*[x×]\s*H\.?\s*{_NUM}\s*$", na=False
    )


def normalize_dimension_text(text: pd.Series) -> pd.Series:
    """Satır sonlarını, kesir karakterlerini ve birimsiz kalıpları tek biçime getirir."""
    clean = (
        text.mask(text.str.contains(r"(?i)no dimensions available", na=False))
        .str.replace("\r", "", regex=False)
        .str.replace("½", " 1/2", regex=False)
        .str.replace("¼", " 1/4", regex=False)
        .str.replace("¾", " 3/4", regex=False)
        .str.replace("⁄", "/", regex=False)
        .str.replace(r"(\d),(\d{3})(?!\d)", r"\1\2", regex=True)
        .str.replace(r"(\d),(\d{1,2})(?=\s*(?:cm|kg|g)\b)", r"\1.\2", regex=True)
        # "(9. 9 cm)" yazım hatası -> "(9.9 cm)"
        .str.replace(r"\((\d+)\.\s+(\d+)\s*cm", r"(\1.\2 cm", regex=True)
        .str.replace(r"(?i)(\d)\s*(?:cms?|centimeters?)\b", r"\1 cm", regex=True)
    )
    # "L. 1.7 × H. 1.6 cm": birim yalnız sonda; öncekilere de eklenir.
    clean = clean.str.replace(
        rf"(?<![\d./])({_NUM})(?=(?:\s*[x×]\s*{_ANY_LABEL}\.?\s*{_NUM})+\s*cm)",
        r"\1 cm",
        regex=True,
    )
    # Birimsiz kalıp cm'dir (gerekçesi 15. adımda).
    with_unit = clean.str.replace(rf"({_NUM})", r"\1 cm ", regex=True)
    return clean.where(~is_unitless_lwh(clean), with_unit)


def split_dimension_text(text: pd.Series) -> pd.DataFrame:
    """Çok satırlı metni ölçü türlerine ayırır: height_text, width_text, ...

    Yalnızca asıl (ilk) parçanın ölçüleri alınır. Sonra gelen "Trousers (b):" gibi yeni
    parça başlıkları ve çerçeve/paspartu (Frame, Mat, Mount) satırları metni keser;
    böylece ceketin yüksekliği ile şapkanın derinliği aynı esere yazılmaz.
    """
    clean = normalize_dimension_text(text)
    main_part = clean.str.replace(
        r"(\d[^\n]*)\n(?:[^\n]*\b(?i:framed?|mat|mount|mounted)\b"
        r"|\s*(?!Diam|Max|Wt)[A-Z][a-z]{2,}[^\n:]*:[ \t]*\n"
        r"|\s*\d+\.[\d.]*[a-z]?[^\n:]*:)[\s\S]*$",
        r"\1",
        regex=True,
    )
    # Döngü 6 ölçü etiketi üzerindedir, satırlar üzerinde değil.
    result = pd.DataFrame(
        {
            f"{name}_text": main_part.str.extract(_label_pattern(label))[0]
            for name, label in _LABELS.items()
        }
    )

    # Etiketsiz "48.9 x 35.6 x 2 cm": Met sırası yükseklik x genişlik x derinlik
    cross = r"\s*(?:cm|in\.?)?\s*[x×]\s*"
    inch_num = r"((?:\d+[\s-]+)?\d+/\d+|\d+(?:\.\d+)?)"
    cm = main_part.str.extract(rf"({_NUM}){cross}({_NUM})(?:{cross}({_NUM}))?\s*cm")
    inch = main_part.str.extract(rf"{inch_num}{cross}{inch_num}(?:{cross}{inch_num})?\s*in")
    unlabelled = (cm + " cm").where(cm[0].notna(), inch + " in")
    no_label = result.isna().all(axis=1)
    result["height_text"] = result["height_text"].mask(no_label, unlabelled[0])
    result["width_text"] = result["width_text"].mask(no_label, unlabelled[1])
    result["depth_text"] = result["depth_text"].mask(no_label, unlabelled[2])

    labelled = clean.str.extract(
        rf"(?<![A-Za-z]){_WEIGHT_LABEL}(?![A-Za-z])[^\d]{{0,40}}?(\.?\d[^\n]*)"
    )[0]
    bare = clean.str.extract(rf"({_NUM}\s*(?:kg|g)\b)")[0]
    result["weight_text"] = labelled.fillna(bare)
    return result


def inches_to_cm(text: pd.Series) -> pd.Series:
    """'8 3/8 in.' ve '15 ft. 3 in.' gibi ölçüleri cm'ye çevirir."""
    parts = text.str.extract(
        rf"^\s*(?:(?P<ft>{_NUM})\s*(?:ft|feet)\b\.?\s*)?"
        rf"(?:(?:(?P<whole>\d+)[\s-]+)?(?P<num>\d+)/(?P<den>\d+)|(?P<dec>{_NUM}))?"
        r"\s*(?P<unit>in\b|inch|\")?"
    )
    denominator = to_number(parts["den"])
    fraction = to_number(parts["num"]) / denominator.where(denominator.gt(0))
    inches = (to_number(parts["whole"]).fillna(0) + fraction).fillna(to_number(parts["dec"]))
    inches = inches.where(parts["unit"].notna())
    feet = to_number(parts["ft"])
    total = (feet.fillna(0) * 12 + inches.fillna(0)).where(feet.notna() | inches.notna())
    return total * config.CM_PER_INCH


def metric_cm(text: pd.Series) -> pd.Series:
    """Metinde yazan metrik değeri cm olarak döndürür (cm, yoksa mm, yoksa m).

    "3 7/8 in. (9.9m)" gibi, "m" birimi inçle çelişen kayıtlarda birim aslında cm'dir.
    """
    cm = to_number(text.str.extract(rf"({_NUM})\s*cm\b")[0])
    mm = to_number(text.str.extract(rf"({_NUM})\s*mm\b")[0]) / 10
    meter = to_number(text.str.extract(rf"({_NUM})\s*m\b")[0]) * 100
    meter = meter.mask(meter.gt(inches_to_cm(text) * 10), meter / 100)
    return cm.fillna(mm).fillna(meter)


def to_cm(text: pd.Series) -> pd.Series:
    """Ölçüyü cm'ye çevirir: yazılı cm değeri tercih edilir, yoksa inçten hesaplanır."""
    return metric_cm(text).fillna(inches_to_cm(text)).round(2)


def to_kg(text: pd.Series) -> pd.Series:
    """Ağırlığı kg'a çevirir: yazılı kg/g tercih edilir, yoksa lb/oz'dan hesaplanır."""
    kg = to_number(text.str.extract(rf"({_NUM})\s*kg")[0])
    gram = to_number(text.str.extract(rf"({_NUM})\s*(?:g|gr|gm|grams?)\b")[0]) / 1000
    pound = to_number(text.str.extract(rf"({_NUM})\s*lbs?\b")[0])
    ounce = to_number(text.str.extract(rf"({_NUM})\s*oz\b")[0])
    imperial = pound.fillna(0) * config.KG_PER_LB + ounce.fillna(0) * config.KG_PER_OZ
    imperial = imperial.where(pound.notna() | ounce.notna())
    return kg.fillna(gram).fillna(imperial).round(5)
