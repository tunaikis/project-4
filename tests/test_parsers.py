"""Ayrıştırıcı testleri. Örneklerin çoğu gerçek Met verisinden alınmıştır."""

import pandas as pd
import pytest

from src.cleaning import parsers as p


def texts(*values):
    """Metinlerden str tipinde Series üretir."""
    return pd.Series(values, dtype="str")


# ---------------------------------------------------------------- Tarih


@pytest.mark.parametrize(
    "text, begin, end",
    [
        ("9th century", 800, 899),
        ("14th–15th century", 1300, 1499),
        ("early 19th century", 1800, 1825),
        ("mid-16th century", 1525, 1575),
        ("late 19th or early 20th century", 1875, 1925),
        ("first half of 14th century", 1300, 1350),
        ("second quarter 16th century", 1525, 1550),
        ("late 14th–first half 15th century", 1375, 1450),
        ("early to mid-19th century", 1800, 1875),
        ("mid–late 13th century", 1225, 1299),
        ("probably 8th–12th century", 700, 1199),
        ("2nd–1st century BCE", -200, -1),
        ("1st century BCE–1st century CE", -100, 99),
        ("1797–98", 1797, 1798),
        ("1904–5", 1904, 1905),
        ("1885-1890", 1885, 1890),
        ("ca. 1500", 1500, 1500),
        ("ca.1580–1590", 1580, 1590),
        ("1970s", 1970, 1979),
        ("1880s–90s", 1880, 1899),
        ("700s", 700, 799),
        ("late 1800s", 1875, 1899),
        ("ca. 2446–2389 B.C.", -2446, -2389),
        ("300 BCE–200 CE", -300, 200),
        ("300 B.C.–A.D. 200", -300, 200),
        ("30 BCE–14 CE", -30, 14),
        ("June 9, 1797", 1797, 1797),
        ("recto: ca. 1640; verso: ca. 1700–1720", 1640, 1720),
        ("894–1156 (radiocarbon date, 95% probability)", 894, 1156),
        ("10,000 BCE", -10000, -10000),
        ("1795/96 CE", 1795, 1796),
        ("painting 3rd qtr. 18th century", 1750, 1775),
        ("3rd–12th centruy", 200, 1199),
        ("mid-to late13th century", 1225, 1299),
    ],
)
def test_parse_years(text, begin, end):
    assert tuple(p.parse_years(texts(text)).iloc[0]) == (begin, end)


@pytest.mark.parametrize("text", ["unknown", "?", "n.d.", "Dynasty 19", "19th dynasty"])
def test_parse_years_without_year(text):
    assert p.parse_years(texts(text)).iloc[0].isna().all()


@pytest.mark.parametrize(
    "text, begin, end",
    [
        ("Dhu'l Hijja 839 AH/June–July 1436 CE", 1436, 1436),
        ("dated 1212 AH/ 1797–98 CE", 1797, 1798),
        ("1205–1210 AH/1790–1796 CE", 1790, 1796),
        ("dated 932? AH/1525? CE", 1525, 1525),
        ("dated 401 AH", 1010, 1010),
        ("AH 1212/1797 CE", 1797, 1797),
        ("dated 37? AH/98? CE", 980, 989),
        ("1210 AH/1795/96 CE", 1795, 1796),
    ],
)
def test_hijri_dates(text, begin, end):
    series = texts(text)
    assert p.has_hijri(series).all()
    assert tuple(p.parse_years(p.extract_ce_text(series)).iloc[0]) == (begin, end)


def test_unreadable_hijri_date_has_no_year():
    result = p.parse_years(p.extract_ce_text(texts("4 AH?/4 CE ?")))
    assert result.iloc[0].isna().all()


def test_date_flags():
    series = texts(
        "ca. 1500", "13th century or later", "12th century (?)", "probably 9th century", "1500"
    )
    assert p.is_approximate(series).tolist() == [True, False, False, False, False]
    assert p.is_uncertain_date(series).tolist() == [False, True, True, True, False]


def test_year_to_century():
    years = pd.Series([800, 899, 1800, 1900, -900, -801, 0, None], dtype="Int64")
    result = p.year_to_century(years)
    assert result[:7].tolist() == [9, 9, 19, 20, -9, -9, 1]
    assert pd.isna(result[7])


# ---------------------------------------------------------------- Ülke


def clean_country(text):
    """Ülke adımlarının tamamını sırayla uygular."""
    first = p.pick_first_country(texts(text))["country"]
    return p.standardize_country(
        p.strip_modern_prefix(p.resolve_uncertain_country(first))
    ).iloc[0]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Iran|Iran", "Iran"),
        ("Syria|Egypt", "Syria"),
        ("Egypt or Syria", "Egypt"),
        ("Algeria, Tunisia, or Morocco", "Algeria"),
        ("probably Iran", "Iran"),
        ("Egypt possibly (modern)", "Egypt"),
        ("possibly from the Balkans", "Balkans"),
        ("present-day Uzbekistan", "Uzbekistan"),
        ("Present-day Pakistan", "Pakistan"),
        ("modern-day Afghanistan", "Afghanistan"),
        ("Northwestern Iran or Azerbaijan", "Iran"),
        ("Central or Southern India or Sri Lanka", "India"),
        ("probably west-central Turkey", "Turkey"),
        ("Sothern Turkmenistan", "Turkmenistan"),
        ("iran", "Iran"),
        ("Tunesia", "Tunisia"),
        ("Central Asia or Iran", "Central Asia"),
        ("South Africa", "South Africa"),
        ("North Korea", "North Korea"),
        ("Bosnia and Herzegovina", "Bosnia and Herzegovina"),
        ("Iran, reputedly from Nishapur", "Iran"),
        ("France (?)", "France"),
        ("Myanmar (formerly Burma)", "Myanmar"),
    ],
)
def test_country(text, expected):
    assert clean_country(text) == expected


def test_non_country_text_is_empty():
    assert pd.isna(clean_country("Modern cast of 39.40.39a"))


def test_country_flags():
    series = texts(
        "Egypt or Syria", "probably Iran", "Iran", "Bosnia and Herzegovina", "France (?)"
    )
    assert p.is_uncertain_country(series).tolist() == [True, True, False, False, True]
    multiple = p.pick_first_country(texts("Iran|Iran", "Iran|China"))["multiple"]
    assert multiple.tolist() == [False, True]


# ---------------------------------------------------------------- Malzeme


@pytest.mark.parametrize(
    "text, main, materials",
    [
        ("Stucco; carved", "stucco", "stucco"),
        (
            "Ink, opaque watercolor, and gold on paper",
            "paper",
            "ink|opaque watercolor|gold|paper",
        ),
        ("Wool, linen; plain weave, tapestry weave", "wool", "wool|linen"),
        ("Stonepaste; painted on opaque white glaze", "stonepaste", "stonepaste"),
        ("Wool (warp, weft and pile); symmetrically knotted pile", "wool", "wool"),
        ("Gold, pearls, rubies", "gold", "gold|pearl|ruby"),
        ("Glass, greenish; blown", "glass", "glass"),
        ("Silk, metal wrapped thread; brocaded", "silk", "silk|metal thread"),
        ("Oil on canvas", "canvas", "oil|canvas"),
        ("Eathenware; glazed", "earthenware", "earthenware"),
        ("Sheet gold decorated with granulation", "gold", "gold"),
        ("Composite body; glazed", "composite body", "composite body"),
        (
            "Manuscript: Ink and gold on dyed paper\r\nBinding: Leather; gilded",
            "paper",
            "ink|gold|paper|leather",
        ),
    ],
)
def test_materials(text, main, materials):
    row = p.parse_materials(texts(text)).iloc[0]
    assert row["main_material"] == main
    assert row["materials"] == materials


def test_split_medium():
    result = p.split_medium(texts("Stucco; carved, painted", "[no medium available]"))
    assert tuple(result.iloc[0]) == ("Stucco", "carved, painted")
    assert result.iloc[1].isna().all()


def test_classification():
    result = p.split_classification(
        texts(
            "Textiles-Woven",
            "Accessory-Foot and Leg wear-Womenswear",
            "Ceramics",
            "Codices|(not assigned)",
            "(not assigned)",
        )
    ).astype("object")
    assert result["classification_main"].fillna("-").tolist() == [
        "Textiles", "Accessory", "Ceramics", "Codices", "-",
    ]
    assert result["classification_sub"].fillna("-").tolist() == [
        "Woven", "Foot and Leg wear-Womenswear", "-", "-", "-",
    ]


# ---------------------------------------------------------------- Boyut


def measures(text):
    """Metindeki dolu ölçüleri {tür: değer} olarak döndürür."""
    parts = p.split_dimension_text(texts(text))
    cm = parts.drop(columns="weight_text").apply(p.to_cm).iloc[0]
    result = cm.rename(lambda name: name.removesuffix("_text")).dropna().to_dict()
    weight = p.to_kg(parts["weight_text"]).iloc[0]
    return result if pd.isna(weight) else result | {"weight": weight}


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            "H. 7 1/2 in. (19.1 cm)\r\nDiam. 6 1/4 in. (15.9 cm)",
            {"height": 19.1, "diameter": 15.9},
        ),
        ("Ht. 13/16 in. (2.1 cm)", {"height": 2.1}),
        (
            "Max. H. 3 in. (7.6 cm)\r\nMax. W. 2 in. (5.1 cm)",
            {"height": 7.6, "width": 5.1},
        ),
        ("H. 8 3/8 in.", {"height": 21.27}),
        ("H. 13/16 in.", {"height": 2.06}),
        ("L. 15 ft. 3 in.", {"length": 464.82}),
        ("L 4x W3.5 x H2", {"length": 4.0, "width": 3.5, "height": 2.0}),
        (
            "H. 1 in. (2.5 cm)\r\nWt. 26 lb. 4 oz. (11.91 kg)",
            {"height": 2.5, "weight": 11.91},
        ),
        ("Wt. 0.1 oz. (2.84 g)", {"weight": 0.00284}),
        ("Wt. 2 lb. 8 oz.", {"weight": 1.13398}),
        ("D 19.5cm, H. 3cm", {"depth": 19.5, "height": 3.0}),
        ("H. 4 in. (9. 9 cm)", {"height": 9.9}),
        ("Th. 3/8 in. (.9 cm)", {"thickness": 0.9}),
        ("Sheet: 3 7/16 × 2 1/2 in. (8.7 × 6.4 cm)", {"height": 8.7, "width": 6.4}),
        ("8 x 10 in.", {"height": 20.32, "width": 25.4}),
        ("L. 1.7 × H. 1.6 cm (11/16 × 5/8 in.)", {"length": 1.7, "height": 1.6}),
        ("Diam. of rim: 9 1/4 in. (23.5 cm)", {"diameter": 23.5}),
        ("Length at CB: 39 1/2 in. (100.3 cm)", {"length": 100.3}),
        (
            "Page: H 14 1/8 in. (35.9 cm)\r\n           W. 24 3/8 in. (61.9 cm)\r\n"
            "Frame: H. 18 9/16 in. (47.1 cm)\r\n  W. 28 7/8 (73.3 cm)\r\n  D. 3/4 in. (1.9 cm)",
            {"height": 35.9, "width": 61.9},
        ),
        ("H. 3 7/8 in. (9.9m)\r\nW. 1 in. (2.5 cm)", {"height": 9.9, "width": 2.5}),
        ("L. 2.5 m", {"length": 250.0}),
        ("Diam. Base: 3 15/16 in. (10 cm)", {"diameter": 10.0}),
        ("H. left edge: 107in. (271.8cm)", {"height": 271.8}),
        (
            "Jacket (a): \r\n  H. 29 in. (73.7 cm)\r\n  W. 33 1/2 in. (85.1 cm)\r\n"
            "Hat (c):\r\n  H. 3 3/4 in. (9.5 cm)\r\n  D. 8 1/4 in. (21 cm)",
            {"height": 73.7, "width": 85.1},
        ),
        (
            "30.95.1a: Ht. 2 in. (5.1 cm)\r\n30.95.1b: \r\nDiam. 4 in. (10.2 cm)",
            {"height": 5.1},
        ),
        ("[no dimensions available]", {}),
    ],
)
def test_dimensions(text, expected):
    assert measures(text) == pytest.approx(expected)
