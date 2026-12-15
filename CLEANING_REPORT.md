# Cleaning Report: Met Museum Islamic Art

> This file is generated automatically from the cleaning log by `src/report.py`; it is not edited by hand.

## Summary

- Raw data: 503,713 rows, 54 columns
- Clean data: 503,713 rows, 87 columns (no row was deleted)
- Islamic Art objects loaded into the database: 15,756
- Cleaning steps: 17

The raw file is never changed. Uncertain records are not deleted; they are marked with flag columns. Cleaning uses only vectorized pandas/numpy functions.

| No | Step | Rows affected | Islamic Art |
|---|---|---|---|
| 1 | Dropping columns that carry no information | 503,713 | 15,756 |
| 2 | General text normalization | 322,710 | 3,630 |
| 3 | Hijri dates | 752 | 670 |
| 4 | Century expressions | 131,154 | 13,845 |
| 5 | Years, approximate and uncertain dates | 367,611 | 4,263 |
| 6 | Validation against the Met's years | 43,126 | 1,947 |
| 7 | Repeated countries | 1,283 | 324 |
| 8 | Uncertain countries | 2,057 | 841 |
| 9 | Present-day country phrases | 473 | 291 |
| 10 | Standard country names and missing countries | 429,466 | 793 |
| 11 | Separating material and technique | 48,205 | 11,046 |
| 12 | Extracting the main material | 492,909 | 15,699 |
| 13 | Splitting the classification | 157,590 | 2,770 |
| 14 | Multi-line dimensions | 419,772 | 14,768 |
| 15 | Converting dimensions to numbers | 419,346 | 14,760 |
| 16 | On-view flag and type conversions | 45,032 | 1,147 |
| 17 | Artists | 304,000 | 776 |

## Steps

### 1. Dropping columns that carry no information

**Columns:** Repository

**Problem:** Some columns hold the same value in every row of the whole data set, so they give no information (e.g. Repository).

**Solution:** Columns with only 1 distinct value were found by code and dropped. Columns such as Culture and Period, which are empty only in Islamic Art, were kept because other departments use them.

**Rows affected:** 503,713 (Islamic Art: 15,756)

| Before: Repository | After: Repository |
|---|---|
| Metropolitan Museum of Art, New York, NY | (column dropped) |

### 2. General text normalization

**Columns:** All text columns

**Problem:** Texts contain leading/trailing spaces, double spaces and invisible characters. Empty texts and placeholders made only of "|" signs (e.g. "|", "||" in Artist Gender) also look like real values.

**Solution:** Invisible characters were removed, repeated spaces were reduced to one and the ends were trimmed. Line breaks (\r\n) were kept because they separate dimensions. Empty texts and "|" placeholders were converted to real missing values (NaN).

**Rows affected:** 322,710 (Islamic Art: 3,630)

- Cells changed: 1,450,476; 783,751 of them were placeholders and became missing values.

| Before: Artist Gender | Before: Artist Begin Date | After: Artist Gender | After: Artist Begin Date |
|---|---|---|---|
| "\|\|" | "          \|1414      \|1003      " | *(empty)* | "\|1414 \|1003" |
| "\|\|\|\|" | "1325      \|1367      \|1500      \|          \|1600      " | *(empty)* | "1325 \|1367 \|1500 \| \|1600" |
| "\|\|" | "1213      \|1325      \|1453      " | *(empty)* | "1213 \|1325 \|1453" |
| "\|" | "          \|1213      " | *(empty)* | "\|1213" |
| "\|" | "1228      \|          " | *(empty)* | "1228 \|" |

### 3. Hijri dates

**Columns:** Object Date

**Problem:** Some dates are written in two calendars: "Dhu'l Hijja 839 AH/June–July 1436 CE". Read directly, 839 would be taken as a CE year.

**Solution:** The Hijri part (AH) was removed from the text, the CE part was kept and the date_has_hijri flag was set. If no CE date is given, the Hijri year was converted with a formula (year × 0.970229 + 621.57). The raw text stays in Object Date.

**Rows affected:** 752 (Islamic Art: 670)

| Before: Object Date | After: date_ce_text |
|---|---|
| dated 1212 AH/ 1797–98 CE | dated 1797–98 CE |
| dated 401 AH/1010–11 CE | dated 1010–11 CE |
| dated 1205 AH/1790–91 CE | dated 1790–91 CE |
| dated 1301 AH/1883–1884 CE | dated 1883–1884 CE |
| dated 282 AH/895 CE | dated 895 CE |

### 4. Century expressions

**Columns:** Object Date

**Problem:** Most dates are not years but phrases such as "9th century", "14th–15th century" or "late 19th or early 20th century"; they cannot be sorted or plotted.

**Solution:** Each phrase was converted to a year_begin/year_end range. The Nth century runs from (N-1)×100 to (N-1)×100+99. early = 0–25, mid = 25–75, late = 75–99, first half = 0–50, second half = 50–99; quarters are 25 years each. This rule was chosen by measuring the Met's own years in Islamic Art. BCE years are negative.

**Rows affected:** 131,154 (Islamic Art: 13,845)

- Records that mention a century but could not be parsed (all departments): 175

| Before: Object Date | After: year_begin | After: year_end |
|---|---|---|
| early 19th century | 1800 | 1825 |
| 19th century | 1800 | 1899 |
| late 19th–early 20th century | 1875 | 1925 |
| mid-19th–early 20th century | 1825 | 1925 |
| 19th–20th century | 1800 | 1999 |

### 5. Years, approximate and uncertain dates

**Columns:** Object Date

**Problem:** Years come in many forms: "ca. 1500", "1797–98", "1970s", "300 B.C.–A.D. 200". Words such as "ca.", "or later", "(?)" and "probably" hide the certainty of the date inside the text.

**Solution:** Dates without a century were also converted to year_begin/year_end, and shortened end years were completed (1797–98 → 1798). "ca." sets the date_is_approx flag; or, (?), probably, possibly, perhaps and unknown set date_is_uncertain. No record was deleted. The century column was derived from year_begin.

**Rows affected:** 367,611 (Islamic Art: 4,263)

- In Islamic Art, approximate dates: 731, uncertain dates: 2,374, no year extracted: 18

| Before: Object Date | After: year_begin | After: year_end | After: date_is_approx | After: date_is_uncertain | After: century |
|---|---|---|---|---|---|
| ca. 1701 | 1701 | 1701 | True | False | 18 |
| ca. 1915 | 1915 | 1915 | True | False | 20 |
| ca. mid-19th–early 20th century | 1825 | 1925 | True | False | 19 |
| 1800–1941 | 1800 | 1941 | False | False | 19 |
| ca. 1989 | 1989 | 1989 | True | False | 20 |

### 6. Validation against the Met's years

**Columns:** Object Begin Date, Object End Date

**Problem:** We need to be sure that the years we extracted from the text are correct. The Met has its own year columns, but they are also stored as text and are sometimes wrong.

**Solution:** The Met's years were converted to numbers (met_year_begin/met_year_end) and compared with ours. The exact match rate and the match rate within ±25 years were measured. Records that do not match were not deleted; they were marked with date_matches_met = False.

**Rows affected:** 43,126 (Islamic Art: 1,947)

| Before: Object Date | Before: met_year_begin | Before: met_year_end | After: year_begin | After: year_end | After: date_matches_met |
|---|---|---|---|---|---|
| late 19th–20th century | 1875 | 1950 | 1875 | 1999 | False |
| 20th century | 1900 | 1951 | 1900 | 1999 | False |
| 20th century | 1900 | 1962 | 1900 | 1999 | False |
| 20th century | 1900 | 1973 | 1900 | 1999 | False |
| 19th–20th century | 1800 | 1953 | 1800 | 1999 | False |

### 7. Repeated countries

**Columns:** Country

**Problem:** The country column has values joined with "|". Some repeat the same country ("Iran|Iran"), others list different ones ("Syria|Egypt").

**Solution:** The list was split and the first country was taken. If the countries differ, the country_is_uncertain flag was set. The raw text was kept in the country_raw column.

**Rows affected:** 1,283 (Islamic Art: 324)

- Records with different countries (all departments): 632

| Before: Country | After: country | After: country_is_uncertain |
|---|---|---|
| Syria\|Egypt | Syria | True |
| Northern Iraq or Western Iran\|Afghanistan | Northern Iraq or Western Iran | True |
| Iraq or Syria\|Egypt | Iraq or Syria | True |
| Spain\|Egypt | Spain | True |
| Egypt or Syria\|Egypt | Egypt or Syria | True |

### 8. Uncertain countries

**Columns:** Country

**Problem:** Uncertain phrases such as "Egypt or Syria", "probably Iran", "Egypt possibly" and "France (?)" split the same country into dozens of spellings.

**Solution:** Words of doubt and notes in parentheses were removed, the first of the listed countries was taken and country_is_uncertain was set to True. Countries with "and" in their name, such as "Bosnia and Herzegovina", were protected.

**Rows affected:** 2,057 (Islamic Art: 841)

| Before: country | After: country | After: country_is_uncertain |
|---|---|---|
| possibly from the Balkans | Balkans | True |
| Algeria or Morocco | Algeria | True |
| probably Turkey | Turkey | True |
| probably from the Balkans | Balkans | True |
| probably Balkans or Anatolia | Balkans | True |

### 9. Present-day country phrases

**Columns:** Country

**Problem:** "present-day Uzbekistan" and "Uzbekistan" are the same place but are counted as two countries.

**Solution:** The prefixes present-day / modern-day / modern were removed, ignoring upper and lower case.

**Rows affected:** 473 (Islamic Art: 291)

| Before: country | After: country |
|---|---|
| present-day Uzbekistan | Uzbekistan |
| present-day Afghanistan | Afghanistan |
| present-day Greece | Greece |
| present-day Pakistan | Pakistan |
| present-day Saudi Arabia | Saudi Arabia |

### 10. Standard country names and missing countries

**Columns:** Country

**Problem:** Remaining spelling differences: direction prefixes ("Northwestern Iran"), lower case ("iran"), typos ("Tunesia", "Indiaal"), text that is not a country ("Modern cast of 39.40.39a") and missing values.

**Solution:** Direction prefixes were removed (except where they are part of the name, such as South Africa and Central Asia), the first letter was capitalized, typos were fixed with a dictionary and missing values became "Unknown". The regional detail stays in country_raw.

**Rows affected:** 429,466 (Islamic Art: 793)

- Distinct country spellings in Islamic Art: 310 → 67
- In all departments: 985 → 275
- Missing country (Islamic Art): 551; marked uncertain: 955

| Before: country | After: country |
|---|---|
| *(empty)* | Unknown |
| Northern Syria | Syria |
| Tunesia | Tunisia |
| iran | Iran |
| Northwestern Syria | Syria |

### 11. Separating material and technique

**Columns:** Medium

**Problem:** The Medium column keeps two kinds of information in one text: "Stucco; carved". Some records say "[no medium available]" instead of being empty.

**Solution:** The part before the first semicolon went to medium and the rest to technique. "[no medium available]" was converted to a missing value. The raw text is in medium_raw.

**Rows affected:** 48,205 (Islamic Art: 11,046)

| Before: Medium | After: medium | After: technique |
|---|---|---|
| Green glass; cut and inlaid with gold | Green glass | cut and inlaid with gold |
| Silk; brocaded | Silk | brocaded |
| Silk, metal wrapped thread; embroidered | Silk, metal wrapped thread | embroidered |
| Silk, cotton, wool, metal wrapped thread, metal, and paper; satin weave; plain weave; braided; felt | Silk, cotton, wool, metal wrapped thread, metal, and paper | satin weave; plain weave; braided; felt |
| Silk; ikat woven | Silk | ikat woven |

### 12. Extracting the main material

**Columns:** Medium

**Problem:** Materials are free text: "Ink, opaque watercolor, and gold on paper". The same material appears in singular/plural, upper/lower case and different spellings, so it cannot be grouped.

**Solution:** The text was split at commas and conjunctions, parentheses and color/process words were removed, and names were made lower case and singular. In the pattern "on X" the main material is X (→ paper); otherwise it is the first material. All materials were kept as a list in the materials column.

**Rows affected:** 492,909 (Islamic Art: 15,699)

- Islamic Art had 3,781 distinct material texts (3,752 after only lowercasing); 196 main materials remain.
- No main material found: 57

| Before: medium_raw | After: main_material | After: materials |
|---|---|---|
| Green glass; cut and inlaid with gold | glass | glass |
| Color and gold on paper | paper | gold, paper |
| Silk; brocaded | silk | silk |
| Silk, metal wrapped thread; embroidered | silk | silk, metal thread |
| Silk, cotton, wool, metal wrapped thread, metal, and paper; satin weave; plain weave; braided; felt | silk | silk, cotton, wool, metal thread, metal, paper |

### 13. Splitting the classification

**Columns:** Classification

**Problem:** The hierarchy is in one text: "Textiles-Woven". There are also multiple values with placeholders, such as "Codices|(not assigned)".

**Solution:** The text was split at the first hyphen into classification_main and classification_sub. If there is a "|", the first class was taken; "(not assigned)" was converted to a missing value.

**Rows affected:** 157,590 (Islamic Art: 2,770)

- Classifications with a hyphen in Islamic Art: 2,762

| Before: Classification | After: classification_main | After: classification_sub |
|---|---|---|
| Outerwear-Womenswear | Outerwear | Womenswear |
| Main dress-Childrenswear-Boy's | Main dress | Childrenswear-Boy's |
| Main dress-Womenswear | Main dress | Womenswear |
| Accessory-Waist | Accessory | Waist |
| Main dress-Menswear | Main dress | Menswear |

### 14. Multi-line dimensions

**Columns:** Dimensions

**Problem:** One cell holds several measurements on separate lines, and the same measurement has many labels: "H.", "Ht.", "Height:", "Max. H.". Frame and mat sizes are mixed in as well.

**Solution:** Labels were reduced to one name and each kind of measurement went to its own text column. For objects with several parts, only the sizes of the first (main) part were taken; Frame/Mat/Mount sizes were dropped. For unlabelled text such as "48.9 x 35.6 cm", the Met's order was used: height × width × depth.

**Rows affected:** 419,772 (Islamic Art: 14,768)

- In Islamic Art, multi-line dimensions: 13,617, missing: 807, no measurement extracted: 181

| Before: Dimensions | After: height_text | After: width_text | After: diameter_text | After: length_text |
|---|---|---|---|---|
| H. 7 1/2 in. (19.1 cm) ⏎ Diam. 6 1/4 in. (15.9 cm) | 7 1/2 in. (19.1 cm) | *(empty)* | 6 1/4 in. (15.9 cm) | *(empty)* |
| Page: H 14 1/8 in. (35.9 cm) ⏎  W. 24 3/8 in. (61.9 cm) ⏎ Frame: H. 18 9/16 in. (47.1 cm) ⏎  W. 28 7/8 (73.3 cm) ⏎  D. 3/4 in. (1.9 cm) | 14 1/8 in. (35.9 cm) | 24 3/8 in. (61.9 cm) | *(empty)* | *(empty)* |
| L. at center back 62 in. (158 cm) | *(empty)* | *(empty)* | *(empty)* | 62 in. (158 cm) |
| Jacket (a):  ⏎  H. 29 in. (73.7 cm) ⏎  W. 33 1/2 in. (85.1 cm) ⏎ Trousers (b): ⏎  H. 29 7/8 in. (75.9 cm) ⏎  W. 20 3/4 in. (52.7 cm) ⏎ Hat (c): ⏎  H. 3 3/4 i... | 29 in. (73.7 cm) | 33 1/2 in. (85.1 cm) | *(empty)* | *(empty)* |
| Length at CB: 56 in. (142.2 cm) | *(empty)* | *(empty)* | *(empty)* | 56 in. (142.2 cm) |

### 15. Converting dimensions to numbers

**Columns:** Dimensions

**Problem:** Measurements are text, such as "8 3/8 in. (21.3 cm)" and "Wt. 26 lb. 4 oz. (11.91 kg)". Some have no cm value and some have no unit at all ("L 4 x W 3 x H 2").

**Solution:** The written cm value was preferred; otherwise fractional inches were converted with 2.54 and lb/oz were converted to kg. The records without a unit are stucco fragments from Nishapur that came with a 1948 purchase; they were accepted as cm because related pieces in the same group that do have a unit are also rounded to 0.5 cm. Thickness (Th.) was written to depth when depth was missing. An "m" unit that conflicts with the inches ("3 7/8 in. (9.9m)") was treated as a typo and read as cm. Zero and impossibly large values were emptied; records whose inch and cm values conflict were counted.

**Rows affected:** 419,346 (Islamic Art: 14,760)

- In Islamic Art, converted from inches: 100, unit assumed to be cm: 357, with a weight: 1,533
- Emptied because the value is impossible: 1 (all departments: 3)
- Records whose inch and cm values conflict: 120 (e.g. "15 1/4 in. (23.5 cm)"; the inch value equals 38.7 cm)

| Before: Dimensions | After: height_cm | After: width_cm | After: diameter_cm | After: length_cm |
|---|---|---|---|---|
| H. 7 1/2 in. (19.1 cm) ⏎ Diam. 6 1/4 in. (15.9 cm) | 19.1 | *(empty)* | 15.9 | *(empty)* |
| Page: H 14 1/8 in. (35.9 cm) ⏎  W. 24 3/8 in. (61.9 cm) ⏎ Frame: H. 18 9/16 in. (47.1 cm) ⏎  W. 28 7/8 (73.3 cm) ⏎  D. 3/4 in. (1.9 cm) | 35.9 | 61.9 | *(empty)* | *(empty)* |
| L. at center back 62 in. (158 cm) | *(empty)* | *(empty)* | *(empty)* | 158.0 |
| Jacket (a):  ⏎  H. 29 in. (73.7 cm) ⏎  W. 33 1/2 in. (85.1 cm) ⏎ Trousers (b): ⏎  H. 29 7/8 in. (75.9 cm) ⏎  W. 20 3/4 in. (52.7 cm) ⏎ Hat (c): ⏎  H. 3 3/4 i... | 73.7 | 85.1 | *(empty)* | *(empty)* |
| Length at CB: 56 in. (142.2 cm) | *(empty)* | *(empty)* | *(empty)* | 142.2 |

### 16. On-view flag and type conversions

**Columns:** Gallery Number, AccessionYear, Metadata Date, Is Public Domain

**Problem:** The data does not say directly whether an object is on view. The yes/no, year and update date columns are also text ("True", "1948", "1/30/2025 4:54:21 AM").

**Solution:** If Gallery Number is filled, is_on_view was set to True. THIS IS AN ASSUMPTION: the Met does not state it directly. Yes/no columns were converted to boolean, AccessionYear to a year and Metadata Date to the YYYY-MM-DD format.

**Rows affected:** 45,032 (Islamic Art: 1,147)

| Before: Gallery Number | Before: Is Public Domain | Before: AccessionYear | Before: Metadata Date | After: is_on_view | After: is_public_domain | After: accession_year | After: metadata_date |
|---|---|---|---|---|---|---|---|
| 599 | True | 1972 | 3/6/2026 4:55:44 AM | True | True | 1972 | 2026-03-06 |
| 803 | True | 1942 | 11/4/2026 4:52:48 AM | True | True | 1942 | 2026-11-04 |
| 458 | True | 1948 | 11/4/2026 4:52:48 AM | True | True | 1948 | 2026-11-04 |
| 803 | False | 1970 | 11/4/2026 4:52:48 AM | True | False | 1970 | 2026-11-04 |
| 599 | True | 1979 | 3/6/2026 4:55:44 AM | True | True | 1979 | 2026-03-06 |

### 17. Artists

**Columns:** Constituent ID, Artist Display Name, Artist Role, Artist Nationality, Artist Begin Date, Artist End Date, Artist Gender

**Problem:** The artists of an object are stored in parallel columns separated by "|", and years have trailing spaces ("1869 "). Constituent ID is also broken: its last digit is cut off (Hafiz: 13229 instead of 132290), and for several artists the IDs are joined without a separator ("13084713229013014"). The same truncated ID can belong to different artists.

**Solution:** The parallel columns were split in the same order and expanded into rows, and years were converted to numbers (9999 = still living → missing). Instead of the broken ID, a stable artist_id was generated from name + birth year + death year. Objects without an artist were not deleted; they were grouped under "Unknown artist".

**Rows affected:** 304,000 (Islamic Art: 776)

- In Islamic Art, objects with several artists: 226, objects without an artist: 14,980
- Truncated IDs shared by more than one artist: 6,192

| Before: Constituent ID | Before: Artist Display Name | Before: Artist Begin Date | After: display_name | After: years |
|---|---|---|---|---|
| 13306313306413306513306613306713035713477313451 | Bin Shams ad-Din Sheikh Muhammad\|'Ali Naqi ibn Shaikh 'Abbasi:\|Aqa Nuyan\|Ghulam Parmak\|Fadl Ali\|Abu'l Qasim Firdausi\|Muhammad Zaman\|Mu'in Musavvir | \| \| \| \| \|0935 \|1624 \|1605 | Bin Shams ad-Din Sheikh Muhammad + 'Ali Naqi ibn Shaikh 'Abbasi: + Aqa Nuyan + Ghulam Parmak + Fadl Ali + Abu'l Qasim Firdausi + Muhammad Zaman + Mu'in Musavvir | ?–? + ?–? + ?–? + ?–? + ?–? + 935–1020 + 1624–1725 + 1605–1722 |
| 13229013276413276513276613276 | Hafiz\|Luthfi\|Hilali\|Mu’in\|Asir | 1325 \|1367 \|1500 \| \|1600 | Hafiz + Luthfi + Hilali + Mu’in + Asir | 1325–1390 + 1367–1470 + 1500–1530 + ?–? + 1600–1640 |
| 13027713013913027813065 | Sultan Muhammad Nur\|Mahmud Muzahib\|Shaikh Zada\|Nizami | 1448 \|1475 \|1485 \|1141 | Sultan Muhammad Nur + Mahmud Muzahib + Shaikh Zada + Nizami | 1448–1561 + 1475–1585 + 1485–1575 + 1141–1209 |
| 13027713027813065313013 | Sultan Muhammad Nur\|Shaikh Zada\|Nizami\|Mahmud Muzahib | 1448 \|1485 \|1141 \|1475 | Sultan Muhammad Nur + Shaikh Zada + Nizami + Mahmud Muzahib | 1448–1561 + 1485–1575 + 1141–1209 + 1475–1585 |
| 13271813271413350 | Amir Shahi of Sabzavar\|Maulana Nur al-Din `Abd al-Rahman Jami\|Nasir Khusrau | \|1414 \|1003 | Amir Shahi of Sabzavar + Maulana Nur al-Din `Abd al-Rahman Jami + Nasir Khusrau | ?–1453 + 1414–1492 + 1003–1066 |

## Validation: comparison with the Met's years

| Scope | Compared | Exact match (%) | Within ±25 years (%) |
|---|---|---|---|
| Islamic Art | 15738 | 77.03 | 87.63 |
| All departments | 487012 | 61.9 | 91.14 |

Most mismatches in Islamic Art come from a single phrase. For "probably 8th–12th century" the Met wrote 800–1300 in most records; by its own general rule this range should be 700–1199. Texts that most often do not match:

| Date text | Objects that do not match |
|---|---|
| probably 8th–12th century | 1706 |
| 20th century | 59 |
| 19th–20th century | 21 |
| early 20th century | 8 |
| late 19th–early 20th century | 7 |

Largest mismatches (mostly typos on the Met's side):

| Object ID | Object Date | year_begin | year_end | met_year_begin | met_year_end | gap |
|---|---|---|---|---|---|---|
| 457353 | dated 1285 AH/1869 CE | 1869 | 1869 | 168 | 1870 | 1701 |
| 449678 | ca. 1311–335 | 335 | 1311 | 1306 | 1316 | 971 |
| 451790 | 20th century | 1900 | 1999 | 1000 | 1999 | 900 |
| 451068 | 19- 20th century | 1900 | 1999 | 1100 | 1199 | 800 |
| 446683 | 20th century; or 12th–13th century, with alterations first half 20th century | 1100 | 1999 | 1900 | 1950 | 800 |
| 451803 | late 11th–12th century, with 20th century fills | 1075 | 1999 | 1075 | 1199 | 800 |
| 448263 | late 11th–12th century, with additions first half 20th century | 1075 | 1950 | 1075 | 1199 | 751 |
| 447188 | late 12th–13th century, with 20th-century fills | 1175 | 1999 | 1175 | 1299 | 700 |
| 451384 | late 12th–early 13th century, with early 20th century additions | 1175 | 1925 | 1175 | 1225 | 700 |
| 451895 | late 12th–13th century, probably with early 20th century additions | 1175 | 1925 | 1175 | 1299 | 626 |

## Checks that found no problem (Islamic Art)

| Check | Problem records | Result |
|---|---|---|
| Duplicate Object ID | 0 | ✅ No problem |
| Duplicate inventory number (Object Number) | 0 | ✅ No problem |
| Non-numeric text in the gallery column | 0 | ✅ No problem |
| Accession year that is not a four-digit year | 0 | ✅ No problem |
| Begin > end in the Met's years | 0 | ✅ No problem |
| Begin > end in our years | 0 | ✅ No problem |

## Assumptions

- **On view:** The Met does not state this directly. An object with a gallery number was counted as on view.
- **early / mid / late:** Years 0–25, 25–75 and 75–99 of the century. The rule was measured from the Met's own years for Islamic Art; other departments follow less consistent rules.
- **Uncertain date:** Every date containing or, (?), probably, possibly, perhaps or unknown was counted as uncertain.
- **Several countries:** The first country written was taken and the record was marked uncertain.
- **Region names:** Names such as "Northwestern Iran" were reduced to the country; the detail is in `country_raw`.
- **Dimensions without a unit:** Those in the form "L 4 x W 3 x H 2" were accepted as cm and marked with `dimension_unit_assumed`.
- **Objects with several parts:** Only the sizes of the first (main) part were taken.
- **If inches and cm conflict**, the cm value was used; the number of such records is in step 15.
- **Main material:** X in the pattern "on X", otherwise the first material written.
- **Artist gender:** The Met only writes "Female". A missing value does not mean "male", so it was left empty.
- **Scope:** Cleaning was applied to all departments, but the steps were designed for the Islamic Art data.

## Problems left out of scope

- Inconsistent object names ("Fragment" / "Textile fragment") were not merged.
- The content of titles (language, punctuation, parentheses) was not corrected; only spaces were cleaned.
- Very rare material names (e.g. "loom-woven plain weave cloth") were not grouped by hand.
- A small number of dimensions written as sentences, such as "8 in. high 6 in. wide", were not parsed and were left empty.
- Errors in the Met's own year columns were not corrected, only reported.
- The real values of truncated artist IDs were not fetched one by one from the API.

## Parquet gains

| Read | File (MB) | Columns | Rows | Time (s) |
|---|---|---|---|---|
| CSV (full) | 341.3 | 54 | 503,713 | 6.39 |
| Parquet (full) | 65.9 | 87 | 503,713 | 0.221 |
| Parquet (selective) | 65.9 | 37 | 15,756 | 0.148 |

`src/load.py` reads only the columns it needs and only the Islamic Art rows from Parquet. This is about **43 times** faster than reading the whole CSV. Times were measured in this run and vary by computer.
