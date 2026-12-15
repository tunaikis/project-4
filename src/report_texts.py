"""CLEANING_REPORT.md'nin İngilizce metinleri.

Adımların Türkçe açıklamaları steps.py'deki docstring'lerdedir ve web sayfasında görünür.
Orada bir adım değişirse buradaki İngilizce karşılığı da güncellenmelidir.
"""

# Adım no -> (ad, sorun, çözüm)
STEP_TEXTS = {
    1: (
        "Dropping columns that carry no information",
        "Some columns hold the same value in every row of the whole data set, so they give no "
        "information (e.g. Repository).",
        "Columns with only 1 distinct value were found by code and dropped. Columns such as Culture "
        "and Period, which are empty only in Islamic Art, were kept because other departments use them.",
    ),
    2: (
        "General text normalization",
        "Texts contain leading/trailing spaces, double spaces and invisible characters. Empty texts "
        "and placeholders made only of \"|\" signs (e.g. \"|\", \"||\" in Artist Gender) also look like "
        "real values.",
        "Invisible characters were removed, repeated spaces were reduced to one and the ends were "
        "trimmed. Line breaks (\\r\\n) were kept because they separate dimensions. Empty texts and "
        "\"|\" placeholders were converted to real missing values (NaN).",
    ),
    3: (
        "Hijri dates",
        "Some dates are written in two calendars: \"Dhu'l Hijja 839 AH/June–July 1436 CE\". Read "
        "directly, 839 would be taken as a CE year.",
        "The Hijri part (AH) was removed from the text, the CE part was kept and the date_has_hijri "
        "flag was set. If no CE date is given, the Hijri year was converted with a formula "
        "(year × 0.970229 + 621.57). The raw text stays in Object Date.",
    ),
    4: (
        "Century expressions",
        "Most dates are not years but phrases such as \"9th century\", \"14th–15th century\" or "
        "\"late 19th or early 20th century\"; they cannot be sorted or plotted.",
        "Each phrase was converted to a year_begin/year_end range. The Nth century runs from "
        "(N-1)×100 to (N-1)×100+99. early = 0–25, mid = 25–75, late = 75–99, first half = 0–50, "
        "second half = 50–99; quarters are 25 years each. This rule was chosen by measuring the Met's "
        "own years in Islamic Art. BCE years are negative.",
    ),
    5: (
        "Years, approximate and uncertain dates",
        "Years come in many forms: \"ca. 1500\", \"1797–98\", \"1970s\", \"300 B.C.–A.D. 200\". Words "
        "such as \"ca.\", \"or later\", \"(?)\" and \"probably\" hide the certainty of the date inside "
        "the text.",
        "Dates without a century were also converted to year_begin/year_end, and shortened end years "
        "were completed (1797–98 → 1798). \"ca.\" sets the date_is_approx flag; or, (?), probably, "
        "possibly, perhaps and unknown set date_is_uncertain. No record was deleted. The century "
        "column was derived from year_begin.",
    ),
    6: (
        "Validation against the Met's years",
        "We need to be sure that the years we extracted from the text are correct. The Met has its "
        "own year columns, but they are also stored as text and are sometimes wrong.",
        "The Met's years were converted to numbers (met_year_begin/met_year_end) and compared with "
        "ours. The exact match rate and the match rate within ±25 years were measured. Records that "
        "do not match were not deleted; they were marked with date_matches_met = False.",
    ),
    7: (
        "Repeated countries",
        "The country column has values joined with \"|\". Some repeat the same country "
        "(\"Iran|Iran\"), others list different ones (\"Syria|Egypt\").",
        "The list was split and the first country was taken. If the countries differ, the "
        "country_is_uncertain flag was set. The raw text was kept in the country_raw column.",
    ),
    8: (
        "Uncertain countries",
        "Uncertain phrases such as \"Egypt or Syria\", \"probably Iran\", \"Egypt possibly\" and "
        "\"France (?)\" split the same country into dozens of spellings.",
        "Words of doubt and notes in parentheses were removed, the first of the listed countries was "
        "taken and country_is_uncertain was set to True. Countries with \"and\" in their name, such as "
        "\"Bosnia and Herzegovina\", were protected.",
    ),
    9: (
        "Present-day country phrases",
        "\"present-day Uzbekistan\" and \"Uzbekistan\" are the same place but are counted as two "
        "countries.",
        "The prefixes present-day / modern-day / modern were removed, ignoring upper and lower case.",
    ),
    10: (
        "Standard country names and missing countries",
        "Remaining spelling differences: direction prefixes (\"Northwestern Iran\"), lower case "
        "(\"iran\"), typos (\"Tunesia\", \"Indiaal\"), text that is not a country (\"Modern cast of "
        "39.40.39a\") and missing values.",
        "Direction prefixes were removed (except where they are part of the name, such as South "
        "Africa and Central Asia), the first letter was capitalized, typos were fixed with a "
        "dictionary and missing values became \"Unknown\". The regional detail stays in country_raw.",
    ),
    11: (
        "Separating material and technique",
        "The Medium column keeps two kinds of information in one text: \"Stucco; carved\". Some "
        "records say \"[no medium available]\" instead of being empty.",
        "The part before the first semicolon went to medium and the rest to technique. \"[no medium "
        "available]\" was converted to a missing value. The raw text is in medium_raw.",
    ),
    12: (
        "Extracting the main material",
        "Materials are free text: \"Ink, opaque watercolor, and gold on paper\". The same material "
        "appears in singular/plural, upper/lower case and different spellings, so it cannot be grouped.",
        "The text was split at commas and conjunctions, parentheses and color/process words were "
        "removed, and names were made lower case and singular. In the pattern \"on X\" the main "
        "material is X (→ paper); otherwise it is the first material. All materials were kept as a "
        "list in the materials column.",
    ),
    13: (
        "Splitting the classification",
        "The hierarchy is in one text: \"Textiles-Woven\". There are also multiple values with "
        "placeholders, such as \"Codices|(not assigned)\".",
        "The text was split at the first hyphen into classification_main and classification_sub. If "
        "there is a \"|\", the first class was taken; \"(not assigned)\" was converted to a missing "
        "value.",
    ),
    14: (
        "Multi-line dimensions",
        "One cell holds several measurements on separate lines, and the same measurement has many "
        "labels: \"H.\", \"Ht.\", \"Height:\", \"Max. H.\". Frame and mat sizes are mixed in as well.",
        "Labels were reduced to one name and each kind of measurement went to its own text column. "
        "For objects with several parts, only the sizes of the first (main) part were taken; "
        "Frame/Mat/Mount sizes were dropped. For unlabelled text such as \"48.9 x 35.6 cm\", the "
        "Met's order was used: height × width × depth.",
    ),
    15: (
        "Converting dimensions to numbers",
        "Measurements are text, such as \"8 3/8 in. (21.3 cm)\" and \"Wt. 26 lb. 4 oz. (11.91 kg)\". "
        "Some have no cm value and some have no unit at all (\"L 4 x W 3 x H 2\").",
        "The written cm value was preferred; otherwise fractional inches were converted with 2.54 and "
        "lb/oz were converted to kg. The records without a unit are stucco fragments from Nishapur "
        "that came with a 1948 purchase; they were accepted as cm because related pieces in the same "
        "group that do have a unit are also rounded to 0.5 cm. Thickness (Th.) was written to depth "
        "when depth was missing. An \"m\" unit that conflicts with the inches (\"3 7/8 in. (9.9m)\") "
        "was treated as a typo and read as cm. Zero and impossibly large values were emptied; records "
        "whose inch and cm values conflict were counted.",
    ),
    16: (
        "On-view flag and type conversions",
        "The data does not say directly whether an object is on view. The yes/no, year and update "
        "date columns are also text (\"True\", \"1948\", \"1/30/2025 4:54:21 AM\").",
        "If Gallery Number is filled, is_on_view was set to True. THIS IS AN ASSUMPTION: the Met does "
        "not state it directly. Yes/no columns were converted to boolean, AccessionYear to a year and "
        "Metadata Date to the YYYY-MM-DD format.",
    ),
    17: (
        "Artists",
        "The artists of an object are stored in parallel columns separated by \"|\", and years have "
        "trailing spaces (\"1869 \"). Constituent ID is also broken: its last digit is cut off "
        "(Hafiz: 13229 instead of 132290), and for several artists the IDs are joined without a "
        "separator (\"13084713229013014\"). The same truncated ID can belong to different artists.",
        "The parallel columns were split in the same order and expanded into rows, and years were "
        "converted to numbers (9999 = still living → missing). Instead of the broken ID, a stable "
        "artist_id was generated from name + birth year + death year. Objects without an artist were "
        "not deleted; they were grouped under \"Unknown artist\".",
    ),
}

# Log'daki Türkçe kontrol adları ve sabit değerler -> İngilizce
CHECK_NAMES = {
    "Tekrar eden eser kimliği (Object ID)": "Duplicate Object ID",
    "Tekrar eden envanter numarası (Object Number)": "Duplicate inventory number (Object Number)",
    "Galeri sütununda sayı olmayan metin": "Non-numeric text in the gallery column",
    "Dört haneli yıl olmayan giriş yılı": "Accession year that is not a four-digit year",
    "Met yıllarında başlangıç > bitiş": "Begin > end in the Met's years",
    "Bizim yıllarımızda başlangıç > bitiş": "Begin > end in our years",
}
LOG_VALUES = {
    "Tüm metin sütunları": "All text columns",
    "(sütun atıldı)": "(column dropped)",
}

ASSUMPTIONS = [
    "**On view:** The Met does not state this directly. An object with a gallery number was counted "
    "as on view.",
    "**early / mid / late:** Years 0–25, 25–75 and 75–99 of the century. The rule was measured from "
    "the Met's own years for Islamic Art; other departments follow less consistent rules.",
    "**Uncertain date:** Every date containing or, (?), probably, possibly, perhaps or unknown was "
    "counted as uncertain.",
    "**Several countries:** The first country written was taken and the record was marked uncertain.",
    "**Region names:** Names such as \"Northwestern Iran\" were reduced to the country; the detail is "
    "in `country_raw`.",
    "**Dimensions without a unit:** Those in the form \"L 4 x W 3 x H 2\" were accepted as cm and "
    "marked with `dimension_unit_assumed`.",
    "**Objects with several parts:** Only the sizes of the first (main) part were taken.",
    "**If inches and cm conflict**, the cm value was used; the number of such records is in step 15.",
    "**Main material:** X in the pattern \"on X\", otherwise the first material written.",
    "**Artist gender:** The Met only writes \"Female\". A missing value does not mean \"male\", so it "
    "was left empty.",
    "**Scope:** Cleaning was applied to all departments, but the steps were designed for the Islamic "
    "Art data.",
]
OUT_OF_SCOPE = [
    "Inconsistent object names (\"Fragment\" / \"Textile fragment\") were not merged.",
    "The content of titles (language, punctuation, parentheses) was not corrected; only spaces were "
    "cleaned.",
    "Very rare material names (e.g. \"loom-woven plain weave cloth\") were not grouped by hand.",
    "A small number of dimensions written as sentences, such as \"8 in. high 6 in. wide\", were not "
    "parsed and were left empty.",
    "Errors in the Met's own year columns were not corrected, only reported.",
    "The real values of truncated artist IDs were not fetched one by one from the API.",
]
