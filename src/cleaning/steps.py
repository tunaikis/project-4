"""17 temizlik adımı. Her adım DataFrame alır, DataFrame döndürür ve kendini loglar.

Docstring'lerdeki "Sorun" ve "Çözüm" bölümleri log'a, oradan da
CLEANING_REPORT.md'ye ve web sayfasına aynen taşınır.
"""

import pandas as pd

from src import config
from src.cleaning import parsers
from src.cleaning.logger import CleaningLogger, changed, step, to_records
from src.cleaning.parsers import on_unique

ARTIST_COLUMNS = {
    "Artist Display Name": "display_name",
    "Artist Role": "role",
    "Artist Nationality": "nationality",
    "Artist Begin Date": "begin_year",
    "Artist End Date": "end_year",
    "Artist Gender": "gender",
}
SIZE_NAMES = ["height", "width", "depth", "diameter", "length"]


@step(1, "Bilgi taşımayan sütunları atma", ["Repository"])
def step_01_drop_constant(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Sabit sütunları atar.

    Sorun: Bazı sütunlar tüm veri setinde her satırda aynı değeri taşır, yani hiçbir
        bilgi vermez (ör. Repository).
    Çözüm: Farklı değer sayısı 1 olan sütunlar kodla bulunup atıldı. Yalnızca İslam
        Sanatı'nda boş olan Culture, Period gibi sütunlar diğer bölümlerde dolu
        olduğu için korundu.
    """
    if log.full_run:
        constant = df.columns[df.nunique(dropna=False).eq(1)].tolist()
    else:
        constant = df.columns.intersection(config.CONSTANT_COLUMNS).tolist()
    result = df.drop(columns=constant)
    after = pd.DataFrame("(sütun atıldı)", index=df.index, columns=constant)
    log.record(df, pd.Series(bool(constant), index=df.index), df[constant], after, {"dropped": constant})
    return result


@step(2, "Genel metin normalleştirme", ["Tüm metin sütunları"])
def step_02_normalize_text(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Boşlukları ve yer tutucuları düzeltir.

    Sorun: Metinlerde baştaki/sondaki boşluklar, çift boşluklar ve görünmez karakterler
        var. Ayrıca boş metinler ve yalnızca "|" işaretlerinden oluşan yer tutucular
        (ör. Artist Gender'da "|", "||") dolu değer gibi görünüyor.
    Çözüm: Görünmez karakterler silindi, boşluklar teke indirildi ve uçlar kırpıldı.
        Satır sonları (\\r\\n) boyutları ayırdığı için korundu. Boş metinler ve "|"
        yer tutucuları gerçek boş değere (NaN) çevrildi.
    """

    def normalize(text: pd.Series) -> pd.Series:
        clean = (
            text.str.replace("[​‌‍⁠﻿­]", "", regex=True)
            .str.replace("[ \t  -  　]+", " ", regex=True)
            .str.strip()
        )
        return clean.mask(clean.str.fullmatch(r"[|\s]*", na=False))

    result = df.apply(lambda column: on_unique(column, normalize)["value"])
    diff = df.apply(lambda column: changed(column, result[column.name]))
    per_column = diff.sum().sort_values(ascending=False)
    placeholders = int((df.notna() & result.isna()).sum().sum())
    # Örnekler, değişikliğin en görünür olduğu iki sütundan verilir.
    shown = ["Artist Gender", "Artist Begin Date"]
    quote = lambda frame: ('"' + frame + '"').where(frame.notna())  # boşluklar görünsün
    log.record(
        df.assign(Department=result["Department"]),
        diff.any(axis=1),
        quote(df[shown]),
        quote(result[shown]),
        {
            "cells_changed": int(per_column.sum()),
            "cells_to_null": placeholders,
            "top_columns": per_column.head(8).to_dict(),
        },
        example_mask=diff[shown].all(axis=1),
    )
    return result


@step(3, "Hicri tarihler", ["Object Date"])
def step_03_hijri(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Hicri tarihlerin miladi kısmını çıkarır.

    Sorun: Bazı tarihler iki takvimle yazılmış: "Dhu'l Hijja 839 AH/June–July 1436 CE".
        Düz okunursa 839 miladi yıl sanılır.
    Çözüm: Hicri kısım (AH) metinden çıkarılıp miladi kısım bırakıldı ve date_has_hijri
        bayrağı kondu. Miladi karşılığı hiç yazılmamışsa Hicri yıl formülle
        (yıl × 0,970229 + 621,57) çevrildi. Ham metin Object Date'te duruyor.
    """
    text = on_unique(df["Object Date"], parsers.extract_ce_text)["value"]
    hijri = parsers.has_hijri(df["Object Date"])
    result = df.assign(date_ce_text=text, date_has_hijri=hijri)
    log.record(df, hijri, df[["Object Date"]], result[["date_ce_text"]])
    return result


@step(4, "Yüzyıl ifadeleri", ["Object Date"])
def step_04_centuries(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Yüzyıl ifadelerini yıl aralığına çevirir.

    Sorun: Tarihlerin çoğu yıl değil, "9th century", "14th–15th century" ya da
        "late 19th or early 20th century" gibi sözel ifadeler; sıralanamaz ve çizilemez.
    Çözüm: Her ifade year_begin/year_end aralığına çevrildi. N. yüzyıl = (N-1)×100 ile
        (N-1)×100+99 arası. early = 0–25, mid = 25–75, late = 75–99, first half = 0–50,
        second half = 50–99; çeyrekler 25'er yıl. Bu kural, Met'in İslam Sanatı'ndaki
        kendi yıllarından ölçülerek seçildi. Milattan önceki yıllar negatiftir.
    """
    years = on_unique(df["date_ce_text"], parsers.parse_years)
    century = df["date_ce_text"].str.contains(r"(?i)cent(?:ur|ru)", na=False)
    result = df.assign(
        year_begin=years["year_begin"].where(century), year_end=years["year_end"].where(century)
    )
    solved = century & result["year_begin"].notna()
    log.record(
        df, solved, df[["Object Date"]], result[["year_begin", "year_end"]],
        {"unresolved": int((century & ~solved).sum())},
    )
    return result


@step(5, "Yıllar, yaklaşık ve belirsiz tarihler", ["Object Date"])
def step_05_years_and_flags(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Düz yılları çözer; yaklaşık ve belirsiz tarihleri işaretler.

    Sorun: Yıllar "ca. 1500", "1797–98", "1970s", "300 B.C.–A.D. 200" gibi çok farklı
        biçimlerde. "ca.", "or later", "(?)", "probably" gibi sözcükler ise kesinlik
        bilgisini metnin içinde saklıyor.
    Çözüm: Yüzyıl içermeyen tarihler de year_begin/year_end'e çevrildi, kısaltılmış
        bitişler tamamlandı (1797–98 → 1798). "ca." için date_is_approx; or, (?),
        probably, possibly, perhaps, unknown için date_is_uncertain bayrağı kondu.
        Hiçbir kayıt silinmedi. year_begin'den century sütunu türetildi.
    """
    years = on_unique(df["date_ce_text"], parsers.parse_years)
    result = df.assign(
        year_begin=df["year_begin"].fillna(years["year_begin"]),
        year_end=df["year_end"].fillna(years["year_end"]),
        date_is_approx=parsers.is_approximate(df["Object Date"]),
        date_is_uncertain=parsers.is_uncertain_date(df["Object Date"]),
    )
    result["century"] = parsers.year_to_century(result["year_begin"])
    flagged = result["date_is_approx"] | result["date_is_uncertain"]
    filled = df["year_begin"].isna() & result["year_begin"].notna()
    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    columns = ["year_begin", "year_end", "date_is_approx", "date_is_uncertain", "century"]
    log.record(
        df, flagged | filled, df[["Object Date"]], result[columns],
        {
            "approx_islamic": int((result["date_is_approx"] & islamic).sum()),
            "uncertain_islamic": int((result["date_is_uncertain"] & islamic).sum()),
            "no_year_islamic": int((result["year_begin"].isna() & islamic).sum()),
            "no_year_total": int((result["year_begin"].isna() & df["Object Date"].notna()).sum()),
        },
    )
    return result


@step(6, "Met yıllarıyla doğrulama", ["Object Begin Date", "Object End Date"])
def step_06_validate_years(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Bizim yıllarımızı Met'in yıllarıyla karşılaştırır.

    Sorun: Metinden çıkardığımız yılların doğru olduğundan emin olmak gerekir. Met'in
        kendi yıl sütunları var ama onlar da metin tipinde ve bazen hatalı.
    Çözüm: Met'in yılları sayıya çevrildi (met_year_begin/met_year_end) ve bizimkilerle
        karşılaştırıldı. Tam eşleşme ve ±25 yıl toleranslı uyum oranları ölçüldü.
        Uyuşmayan kayıtlar silinmedi, date_matches_met = False ile işaretlendi.
    """
    result = df.assign(
        met_year_begin=parsers.to_number(df["Object Begin Date"]).astype("Int64"),
        met_year_end=parsers.to_number(df["Object End Date"]).astype("Int64"),
    )
    begin_gap = (result["year_begin"] - result["met_year_begin"]).abs()
    end_gap = (result["year_end"] - result["met_year_end"]).abs()
    gap = pd.concat([begin_gap, end_gap], axis=1).max(axis=1, skipna=False)
    result["date_matches_met"] = gap.le(config.YEAR_TOLERANCE).where(gap.notna()).astype("boolean")

    def summary(rows: pd.Series) -> dict:
        part = gap[rows & gap.notna()]
        return {
            "compared": int(len(part)),
            "exact_pct": round(float(part.eq(0).mean() * 100), 2) if len(part) else None,
            "tolerance_pct": round(float(part.le(config.YEAR_TOLERANCE).mean() * 100), 2)
            if len(part)
            else None,
        }

    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    worst = result.assign(gap=gap)[islamic].dropna(subset="gap").sort_values("gap", ascending=False)
    worst = worst.drop_duplicates("Object Date").head(10)
    shown = ["Object ID", "Object Date", "year_begin", "year_end", "met_year_begin", "met_year_end", "gap"]
    mismatch = result["date_matches_met"].eq(False).fillna(False)
    log.record(
        df, mismatch, result[["Object Date", "met_year_begin", "met_year_end"]],
        result[["year_begin", "year_end", "date_matches_met"]],
        {
            "islamic": summary(islamic),
            "all_departments": summary(pd.Series(True, index=df.index)),
            "tolerance_years": config.YEAR_TOLERANCE,
            "worst_islamic": to_records(worst[shown]),
            "most_common_islamic": result.loc[mismatch & islamic, "Object Date"]
            .value_counts().head(5).to_dict(),
        },
    )
    return result


@step(7, "Ülke tekrarları", ["Country"])
def step_07_repeated_countries(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """'|' ile ayrılmış ülke listesini tek ülkeye indirir.

    Sorun: Ülke sütununda "|" ile birleşmiş değerler var. Kimi aynı ülkenin tekrarı
        ("Iran|Iran"), kimi farklı ülkeler ("Syria|Egypt").
    Çözüm: Liste bölünüp ilk ülke alındı. Farklı ülkeler varsa country_is_uncertain
        bayrağı kondu. Ham metin country_raw sütununda saklandı.
    """
    first = on_unique(df["Country"], parsers.pick_first_country)
    result = df.assign(
        country_raw=df["Country"],
        country=first["country"],
        country_is_uncertain=first["multiple"].eq(True).fillna(False).astype(bool),
    )
    piped = df["Country"].str.contains("|", regex=False, na=False)
    log.record(
        df, piped, df[["Country"]], result[["country", "country_is_uncertain"]],
        {"different_countries": int(result["country_is_uncertain"].sum())},
    )
    return result


@step(8, "Belirsiz ülkeler", ["Country"])
def step_08_uncertain_countries(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """'or', 'probably' gibi ifadeleri bayrağa çevirir.

    Sorun: "Egypt or Syria", "probably Iran", "Egypt possibly", "France (?)" gibi
        belirsiz ifadeler aynı ülkeyi onlarca farklı yazıma bölüyor.
    Çözüm: Belirsizlik sözcükleri ve parantez içi notlar atıldı, sayılan ülkelerden
        ilki alındı ve country_is_uncertain = True yapıldı. "Bosnia and Herzegovina"
        gibi adında "and" geçen ülkeler korundu.
    """
    uncertain = parsers.is_uncertain_country(df["country"])
    resolved = on_unique(df["country"], parsers.resolve_uncertain_country)["value"]
    result = df.assign(
        country=resolved, country_is_uncertain=df["country_is_uncertain"] | uncertain
    )
    log.record(
        df, uncertain | changed(df["country"], resolved), df[["country"]],
        result[["country", "country_is_uncertain"]],
    )
    return result


@step(9, "Modern ülke ifadeleri", ["Country"])
def step_09_modern_countries(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """'present-day' önekini atar.

    Sorun: "present-day Uzbekistan" ile "Uzbekistan" aynı yer ama iki ayrı ülke gibi
        sayılıyor.
    Çözüm: present-day / modern-day / modern önekleri büyük-küçük harfe bakılmadan atıldı.
    """
    country = on_unique(df["country"], parsers.strip_modern_prefix)["value"]
    result = df.assign(country=country)
    log.record(df, changed(df["country"], country), df[["country"]], result[["country"]])
    return result


@step(10, "Ülke adı standardı ve boş ülkeler", ["Country"])
def step_10_standard_countries(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Yön öneklerini, yazım hatalarını ve boşlukları giderir.

    Sorun: Kalan yazım farkları: yön önekleri ("Northwestern Iran"), küçük harf ("iran"),
        yazım hataları ("Tunesia", "Indiaal"), ülke olmayan metin ("Modern cast of
        39.40.39a") ve boş değerler.
    Çözüm: Yön önekleri atıldı (South Africa, Central Asia gibi adın parçası olanlar hariç),
        baş harf büyütüldü, yazım hataları sözlükle düzeltildi, boşlar "Unknown" yapıldı.
        Bölge ayrıntısı country_raw sütununda duruyor.
    """
    country = on_unique(df["country"], parsers.standardize_country)["value"]
    country = country.fillna(config.UNKNOWN_COUNTRY)
    result = df.assign(country=country)
    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    log.record(
        df, changed(df["country"], country), df[["country"]], result[["country"]],
        {
            "distinct_before_islamic": int(df.loc[islamic, "country_raw"].nunique()),
            "distinct_after_islamic": int(country[islamic].nunique()),
            "distinct_before_total": int(df["country_raw"].nunique()),
            "distinct_after_total": int(country.nunique()),
            "blank_islamic": int(df.loc[islamic, "country_raw"].isna().sum()),
            "uncertain_islamic": int(df.loc[islamic, "country_is_uncertain"].sum()),
        },
    )
    return result


@step(11, "Malzeme ve tekniği ayırma", ["Medium"])
def step_11_split_medium(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Malzeme ile tekniği iki sütuna ayırır.

    Sorun: Medium sütunu iki ayrı bilgiyi tek metinde tutuyor: "Stucco; carved".
        Boş değer yerine "[no medium available]" yazılmış kayıtlar da var.
    Çözüm: İlk noktalı virgülden öncesi medium, sonrası technique sütununa alındı.
        "[no medium available]" boş değere çevrildi. Ham metin medium_raw'da.
    """
    parts = on_unique(df["Medium"], parsers.split_medium)
    result = df.assign(
        medium_raw=df["Medium"], medium=parts["medium"], technique=parts["technique"]
    )
    log.record(
        df, df["Medium"].str.contains(";", regex=False, na=False), df[["Medium"]],
        result[["medium", "technique"]],
    )
    return result


@step(12, "Ana malzemeyi çıkarma", ["Medium"])
def step_12_materials(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Serbest metinden malzeme listesini ve ana malzemeyi çıkarır.

    Sorun: Malzemeler serbest metin: "Ink, opaque watercolor, and gold on paper". Aynı
        malzeme tekil/çoğul, büyük/küçük harf ve farklı yazımlarla geçiyor; gruplanamıyor.
    Çözüm: Metin virgül ve bağlaçlardan bölündü, parantezler ve renk/işlem sözcükleri
        atıldı, adlar küçük harf ve tekil yapıldı. "on X" kalıbında ana malzeme X'tir
        (→ paper), yoksa ilk malzemedir. Tüm malzemeler liste olarak materials
        sütununda saklandı.
    """
    parsed = on_unique(df["medium_raw"], parsers.parse_materials)
    result = df.assign(
        main_material=parsed["main_material"], materials=parsed["materials"].str.split("|")
    )
    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    # Bu sütundaki yalnızca harf büyüklüğü/boşluk farklarının etkisi ayrıca ölçülür.
    lowered = df.loc[islamic, "medium_raw"].str.lower().str.replace(r"\s+", " ", regex=True)
    log.record(
        df, result["main_material"].notna(), df[["medium_raw"]],
        result[["main_material", "materials"]],
        {
            "distinct_medium_islamic": int(df.loc[islamic, "medium_raw"].nunique()),
            "distinct_medium_lowered_islamic": int(lowered.nunique()),
            "distinct_main_material_islamic": int(result.loc[islamic, "main_material"].nunique()),
            "no_main_material_islamic": int(result.loc[islamic, "main_material"].isna().sum()),
            "top_materials_islamic": result.loc[islamic, "main_material"].value_counts().head(15).to_dict(),
        },
    )
    return result


@step(13, "Sınıflandırmayı bölme", ["Classification"])
def step_13_classification(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Sınıflandırmayı ana ve alt kategoriye böler.

    Sorun: Hiyerarşi tek metinde: "Textiles-Woven". "Codices|(not assigned)" gibi
        yer tutuculu çoklu değerler de var.
    Çözüm: İlk tireden bölünüp classification_main ve classification_sub yapıldı.
        "|" varsa ilk sınıf alındı, "(not assigned)" boş değere çevrildi.
    """
    parts = on_unique(df["Classification"], parsers.split_classification)
    result = df.assign(**{name: parts[name] for name in parts})
    log.record(
        df, changed(df["Classification"], result["classification_main"]),
        df[["Classification"]], result[["classification_main", "classification_sub"]],
        {"with_dash_islamic": int(
            (df["Classification"].str.contains("-", na=False)
             & df["Department"].eq(config.DEPARTMENT_NAME)).sum()
        )},
    )
    return result


@step(14, "Çok satırlı boyutlar", ["Dimensions"])
def step_14_split_dimensions(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Çok satırlı boyut metnini ölçü türlerine ayırır.

    Sorun: Bir hücrede birden çok ölçü alt alta yazılmış ve aynı ölçünün birçok etiketi
        var: "H.", "Ht.", "Height:", "Max. H.". Çerçeve ve paspartu ölçüleri de karışıyor.
    Çözüm: Etiketler tek ada indirilip her ölçü türü ayrı metin sütununa alındı. Çok
        parçalı eserlerde yalnızca ilk (asıl) parçanın ölçüleri alındı; çerçeve ve
        paspartu (Frame/Mat/Mount) ölçüleri atıldı. Etiketsiz "48.9 x 35.6 cm" yazımında Met'in
        sırası olan yükseklik × genişlik × derinlik kullanıldı.
    """
    parts = on_unique(df["Dimensions"], parsers.split_dimension_text)
    result = df.assign(**{name: parts[name] for name in parts})
    multi_line = df["Dimensions"].str.contains("\n", regex=False, na=False)
    found = parts.notna().any(axis=1)
    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    log.record(
        df, found, df[["Dimensions"]], parts,
        {
            "multi_line_islamic": int((multi_line & islamic).sum()),
            "blank_islamic": int((df["Dimensions"].isna() & islamic).sum()),
            "unparsed_islamic": int((df["Dimensions"].notna() & ~found & islamic).sum()),
        },
    )
    return result


@step(15, "Boyutları sayıya çevirme", ["Dimensions"])
def step_15_numeric_dimensions(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Ölçüleri cm'ye, ağırlıkları kg'a çevirir.

    Sorun: Ölçüler "8 3/8 in. (21.3 cm)" ve "Wt. 26 lb. 4 oz. (11.91 kg)" gibi metin.
        Kiminde cm yok, kiminde birim hiç yazılmamış ("L 4 x W 3 x H 2").
    Çözüm: Yazılı cm değeri tercih edildi; yoksa kesirli inç 2,54 ile, lb/oz ise kg'a
        çevrildi. Birimsiz kayıtlar 1948 tarihli alımla gelen Nişabur alçı parçalarıdır; aynı
        gruptaki birimli kardeşleri de 0,5 cm'e yuvarlandığı için cm kabul edildi.
        Kalınlık (Th.), derinlik boşsa derinliğe yazıldı. İnçle çelişen "m" birimi
        ("3 7/8 in. (9.9m)") yazım hatası sayılıp cm okundu. Sıfır ve imkânsız büyük
        değerler boşaltıldı; inç ile cm'si çelişen kayıtlar sayıldı.
    """
    texts = df[[f"{name}_text" for name in [*SIZE_NAMES, "thickness"]]]
    metric = texts.apply(lambda column: on_unique(column, parsers.metric_cm)["value"])
    inches = texts.apply(lambda column: on_unique(column, parsers.inches_to_cm)["value"])
    sizes = metric.fillna(inches).round(2)
    sizes.columns = sizes.columns.str.replace("_text", "_cm")
    sizes["depth_cm"] = sizes["depth_cm"].fillna(sizes["thickness_cm"])
    sizes = sizes.drop(columns="thickness_cm")
    weight = on_unique(df["weight_text"], parsers.to_kg)["value"]

    bad_size = sizes.le(0) | sizes.gt(config.MAX_PLAUSIBLE_CM)
    bad_weight = weight.le(0) | weight.gt(config.MAX_PLAUSIBLE_KG)
    sizes, weight = sizes.mask(bad_size), weight.mask(bad_weight)
    unit_assumed = parsers.is_unitless_lwh(df["Dimensions"])

    result = df.drop(columns=[*texts.columns, "weight_text"]).assign(
        **{name: sizes[name] for name in sizes},
        weight_kg=weight,
        dimension_unit_assumed=unit_assumed,
    )
    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    mismatch = (
        ((metric - inches).abs() / inches).gt(config.UNIT_MISMATCH_RATIO)
        & (metric - inches).abs().gt(0.5)
    ).any(axis=1)
    from_inches = (metric.isna() & inches.notna()).any(axis=1)
    dirty = result.loc[mismatch & islamic, ["Object ID", "Dimensions", *sizes.columns]].head(5)
    log.record(
        df, sizes.notna().any(axis=1) | weight.notna(), df[["Dimensions"]],
        result[[*sizes.columns, "weight_kg"]],
        {
            "from_inches_islamic": int((from_inches & islamic).sum()),
            "unit_assumed_islamic": int((unit_assumed & islamic).sum()),
            "weights_islamic": int((weight.notna() & islamic).sum()),
            "impossible_islamic": int(((bad_size.any(axis=1) | bad_weight) & islamic).sum()),
            "impossible_total": int((bad_size.any(axis=1) | bad_weight).sum()),
            "inch_cm_conflict_islamic": int((mismatch & islamic).sum()),
            "inch_cm_conflict_examples": to_records(dirty),
        },
    )
    return result


@step(16, "Sergi bayrağı ve tür dönüşümleri", ["Gallery Number", "AccessionYear", "Metadata Date", "Is Public Domain"])
def step_16_on_view_and_types(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Sergide mi bayrağını üretir ve kalan sütunları doğru türe çevirir.

    Sorun: Eserin sergide olup olmadığı açıkça yazmıyor. Evet/hayır, yıl ve güncelleme
        tarihi sütunları da metin tipinde ("True", "1948", "1/30/2025 4:54:21 AM").
    Çözüm: Gallery Number doluysa is_on_view = True yapıldı. BU BİR VARSAYIMDIR: Met bunu
        doğrudan bildirmiyor. Evet/hayır sütunları boolean'a, AccessionYear yıla,
        Metadata Date YYYY-AA-GG biçimine çevrildi.
    """
    stamp = df["Metadata Date"]
    parsed = pd.to_datetime(stamp, format="%m/%d/%Y %I:%M:%S %p", errors="coerce")
    from_api = pd.to_datetime(stamp.str.slice(0, 10), format="%Y-%m-%d", errors="coerce")
    result = df.assign(
        is_on_view=df["Gallery Number"].notna(),
        is_public_domain=df["Is Public Domain"].str.lower().eq("true").fillna(False).astype(bool),
        is_highlight=df["Is Highlight"].str.lower().eq("true").fillna(False).astype(bool),
        accession_year=parsers.to_number(
            df["AccessionYear"].str.extract(r"(\d{4})")[0]
        ).astype("Int64"),
        metadata_date=parsed.fillna(from_api).dt.strftime("%Y-%m-%d"),
        object_id=parsers.to_number(df["Object ID"]).astype("Int64"),
    )
    log.record(
        df, result["is_on_view"],
        df[["Gallery Number", "Is Public Domain", "AccessionYear", "Metadata Date"]],
        result[["is_on_view", "is_public_domain", "accession_year", "metadata_date"]],
        {"unparsed_metadata_dates": int((stamp.notna() & result["metadata_date"].isna()).sum())},
    )
    return result


@step(17, "Sanatçılar", ["Constituent ID", *ARTIST_COLUMNS])
def step_17_artists(df: pd.DataFrame, log: CleaningLogger) -> pd.DataFrame:
    """Paralel sanatçı listelerini ayırır (uzun tablo: explode_artists).

    Sorun: Bir eserin sanatçıları, "|" ile ayrılmış paralel sütunlarda duruyor; yıllar sağdan
        boşluklu ("1869      "). Ayrıca Constituent ID bozuk: son hanesi kesilmiş
        (Hafiz: 132290 yerine 13229) ve çoklu sanatçılarda ID'ler ayraçsız birleşmiş
        ("13084713229013014"). Aynı kesik ID farklı sanatçılara ait olabiliyor.
    Çözüm: Paralel sütunlar aynı sıra korunarak bölünüp satırlara açıldı, yıllar sayıya
        çevrildi (9999 = yaşıyor → boş). Bozuk ID yerine ad + doğum + ölüm yılından
        kararlı bir artist_id üretildi. Sanatçısı olmayan eserler silinmedi,
        "Unknown artist" altında toplandı.
    """
    name = df["Artist Display Name"]
    result = df.assign(artist_count=name.str.count(r"\|").add(1).fillna(0).astype("int64"))
    artists = explode_artists(result)
    names = artists.groupby("object_id")["display_name"].agg(" + ".join)
    years = (
        year_text(artists["begin_year"]) + "–" + year_text(artists["end_year"])
    ).groupby(artists["object_id"]).agg(" + ".join)
    after = pd.DataFrame(
        {"display_name": result["object_id"].map(names), "years": result["object_id"].map(years)}
    )

    islamic = df["Department"].eq(config.DEPARTMENT_NAME)
    single = df[result["artist_count"].eq(1)]
    shared_ids = single.groupby("Constituent ID")["Artist Display Name"].nunique().gt(1).sum()
    # Örneklerde çok sanatçılı eserler öne alınır.
    order = result["artist_count"].sort_values(ascending=False, kind="stable").index
    log.record(
        df.loc[order], name.notna().loc[order],
        df.loc[order, ["Constituent ID", "Artist Display Name", "Artist Begin Date"]],
        after.loc[order],
        {
            "multi_artist_islamic": int((result["artist_count"].gt(1) & islamic).sum()),
            "no_artist_islamic": int((name.isna() & islamic).sum()),
            "truncated_ids_shared_by_artists": int(shared_ids),
            "distinct_artists_total": int(artists["artist_id"].nunique()),
        },
    )
    return result


def year_text(year: pd.Series) -> pd.Series:
    """Yılı metne çevirir; bilinmeyen yıl '?' olur (boş kalırsa birleştirme de boşalır)."""
    return year.astype("str").fillna("?").replace("<NA>", "?")


def make_artist_id(artists: pd.DataFrame) -> pd.Series:
    """Ad + doğum + ölüm yılından her çalıştırmada aynı kalan pozitif tamsayı üretir."""
    key = (
        artists["display_name"].str.casefold()
        + "|" + year_text(artists["begin_year"])
        + "|" + year_text(artists["end_year"])
    ).astype("object")
    hashed = pd.util.hash_pandas_object(key, index=False).to_numpy()
    return pd.Series((hashed >> 1).astype("int64"), index=artists.index)


def explode_artists(df: pd.DataFrame) -> pd.DataFrame:
    """Her (eser, sanatçı) çifti için bir satır döndürür."""
    rows = df.loc[df["Artist Display Name"].notna(), ["object_id", "Department", *ARTIST_COLUMNS]]
    count = rows["Artist Display Name"].str.count(r"\|")
    # 2. adımda boşaltılan "||" yer tutucuları, uzunluklar eşit kalsın diye geri konur.
    blank = pd.Series("|", index=rows.index, dtype="str").str.repeat(count.astype(int))
    lists = rows[list(ARTIST_COLUMNS)].apply(lambda column: column.fillna(blank).str.split("|"))
    long = (
        rows[["object_id", "Department"]]
        .join(lists)
        .explode(list(ARTIST_COLUMNS), ignore_index=True)
        .rename(columns=ARTIST_COLUMNS)
    )
    text = ["display_name", "role", "nationality", "gender"]
    long[text] = long[text].apply(parsers.blank_to_na)
    years = long[["begin_year", "end_year"]].apply(
        lambda column: parsers.to_number(column.astype("str").str.extract(r"^\s*(-?\d{1,4})")[0])
    )
    long[["begin_year", "end_year"]] = years.mask(years.eq(config.LIVING_ARTIST_END_YEAR)).astype("Int64")
    long["role"] = long["role"].fillna("Unspecified")
    long = long.dropna(subset="display_name").reset_index(drop=True)
    long["artist_id"] = make_artist_id(long)
    return long.drop_duplicates(["object_id", "artist_id", "role"]).reset_index(drop=True)


def run_checks(df: pd.DataFrame) -> list[dict]:
    """İslam Sanatı'nda sorun çıkması beklenmeyen noktaları denetler."""
    part = df[df["Department"].eq(config.DEPARTMENT_NAME)]
    gallery, year = part["Gallery Number"].dropna(), part["AccessionYear"].dropna()
    checks = [
        ("Tekrar eden eser kimliği (Object ID)", part["Object ID"].duplicated()),
        ("Tekrar eden envanter numarası (Object Number)", part["Object Number"].duplicated()),
        ("Galeri sütununda sayı olmayan metin", ~gallery.str.fullmatch(r"\d+[A-Z]?")),
        ("Dört haneli yıl olmayan giriş yılı", ~year.str.fullmatch(r"\d{4}")),
        ("Met yıllarında başlangıç > bitiş", part["met_year_begin"].gt(part["met_year_end"])),
        ("Bizim yıllarımızda başlangıç > bitiş", part["year_begin"].gt(part["year_end"])),
    ]
    frame = pd.DataFrame(checks, columns=["check", "mask"])
    frame["problems"] = frame["mask"].map(lambda mask: int(mask.fillna(False).sum()))
    return to_records(frame[["check", "problems"]].assign(ok=frame["problems"].eq(0)))
