"""Filtrelenebilir İslam Sanatı dashboard'u."""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from common import (
    BLUE,
    BLUE_RAMP,
    OTHER,
    color_map,
    fold_other,
    horizontal_bars,
    number,
    query,
    setup_page,
    show,
)

# Haritada karşılığı bugünkü ülke sınırlarında olan adlar (ISO-3 kodları).
ISO3 = {
    "Afghanistan": "AFG", "Albania": "ALB", "Algeria": "DZA", "Armenia": "ARM",
    "Azerbaijan": "AZE", "Bangladesh": "BGD", "Bosnia": "BIH", "Bosnia and Herzegovina": "BIH",
    "Bulgaria": "BGR", "Canada": "CAN", "China": "CHN", "Cyprus": "CYP", "Egypt": "EGY",
    "England": "GBR", "Ethiopia": "ETH", "France": "FRA", "Georgia": "GEO", "Germany": "DEU",
    "Greece": "GRC", "Hungary": "HUN", "India": "IND", "Indonesia": "IDN", "Iran": "IRN",
    "Iraq": "IRQ", "Israel": "ISR", "Italy": "ITA", "Japan": "JPN", "Jordan": "JOR",
    "Kazakhstan": "KAZ", "Kenya": "KEN", "Kuwait": "KWT", "Kyrgyzstan": "KGZ",
    "Lebanon": "LBN", "Macedonia": "MKD", "Mali": "MLI", "Morocco": "MAR", "Myanmar": "MMR",
    "Nepal": "NPL", "Netherlands": "NLD", "Nigeria": "NGA", "Pakistan": "PAK",
    "Palestine": "PSE", "Philippines": "PHL", "Poland": "POL", "Romania": "ROU",
    "Russia": "RUS", "Saudi Arabia": "SAU", "Senegal": "SEN", "Spain": "ESP",
    "Sri Lanka": "LKA", "Sudan": "SDN", "Syria": "SYR", "Tajikistan": "TJK",
    "Tunisia": "TUN", "Turkey": "TUR", "Turkmenistan": "TKM", "United Kingdom": "GBR",
    "United States": "USA", "Uzbekistan": "UZB", "Yemen": "YEM",
}
MIN_WORKS_FOR_SHARE = 20
FLAGS = ["date_is_approx", "date_is_uncertain", "country_is_uncertain", "is_on_view", "is_public_domain"]


def century_label(century: int) -> str:
    """19 -> '19. yy', -1 -> 'MÖ 1. yy'"""
    return f"MÖ {-century}. yy" if century < 0 else f"{century}. yy"


def load_objects() -> pd.DataFrame:
    """Eserleri ülke adıyla birlikte okur, boş kategorileri adlandırır."""
    frame = query("SELECT o.*, c.name AS country FROM objects o JOIN countries c USING (country_id)")
    frame[FLAGS] = frame[FLAGS].astype(bool)
    names = {"classification_main": "Sınıflandırılmamış", "main_material": "Bilinmiyor"}
    return frame.fillna(names)


def sidebar_filters(data: pd.DataFrame) -> pd.DataFrame:
    """Sol paneldeki filtreleri çizer ve uygular."""
    side = st.sidebar
    side.header("Filtreler")
    centuries = sorted(data["century"].dropna().astype(int).unique())
    low, high = side.select_slider(
        "Yüzyıl aralığı", centuries, value=(centuries[0], centuries[-1]), format_func=century_label
    )
    countries = side.multiselect("Ülke", data["country"].value_counts().index, placeholder="Hepsi")
    classes = side.multiselect(
        "Sınıflandırma", data["classification_main"].value_counts().index, placeholder="Hepsi"
    )
    materials = side.multiselect(
        "Ana malzeme", data["main_material"].value_counts().index, placeholder="Hepsi"
    )
    on_view = side.radio("Sergide mi?", ["Hepsi", "Evet", "Hayır"], horizontal=True)
    public = side.radio("Kamu malı mı?", ["Hepsi", "Evet", "Hayır"], horizontal=True)
    uncertain = side.checkbox("Belirsiz kayıtları dahil et", value=True)

    full_range = (low, high) == (centuries[0], centuries[-1])
    # Yılı bilinmeyen eserler yalnızca yüzyıl filtresi kullanılmadığında görünür.
    mask = data["century"].between(low, high) | (full_range & data["century"].isna())
    mask &= data["country"].isin(countries) | (not countries)
    mask &= data["classification_main"].isin(classes) | (not classes)
    mask &= data["main_material"].isin(materials) | (not materials)
    mask &= (on_view == "Hepsi") | data["is_on_view"].eq(on_view == "Evet")
    mask &= (public == "Hepsi") | data["is_public_domain"].eq(public == "Evet")
    mask &= uncertain | ~(data["date_is_uncertain"] | data["country_is_uncertain"])
    return data[mask]


def count_by_century(frame: pd.DataFrame, column: str, colors: dict) -> pd.DataFrame:
    """Yüzyıl ve kategoriye göre eser sayısı; olmayan çiftler 0 ile doldurulur."""
    part = frame.dropna(subset="century")
    table = pd.crosstab(part["century"].astype(int), fold_other(part[column], colors))
    order = [name for name in colors if name in table]
    long = table[order].reset_index().melt(id_vars="century", var_name="group", value_name="count")
    return long.assign(label=long["century"].map(century_label))


def map_chart(frame: pd.DataFrame) -> None:
    """Ülkelere göre eser sayısı haritası (logaritmik renk)."""
    totals = frame["country"].value_counts().rename_axis("country").reset_index(name="count")
    totals["iso"] = totals["country"].map(ISO3)
    placed = totals.dropna(subset="iso").groupby("iso", as_index=False).agg(
        country=("country", " / ".join), count=("count", "sum")
    )
    ticks = [1, 10, 100, 1000, 5000]
    fig = go.Figure(
        go.Choropleth(
            locations=placed["iso"], z=np.log10(placed["count"]), text=placed["country"],
            customdata=placed["count"], colorscale=BLUE_RAMP, zmin=0, zmax=np.log10(7000),
            marker_line_color="#ffffff", marker_line_width=0.5,
            hovertemplate="%{text}: %{customdata:,} eser<extra></extra>",
            colorbar={
                "title": "Eser", "tickvals": np.log10(ticks), "ticktext": [number(t) for t in ticks],
                "thickness": 12, "len": 0.7,
            },
        )
    )
    fig.update_geos(
        showframe=False, showcoastlines=False, landcolor="#efefef", projection_type="natural earth",
        lataxis_range=[-15, 62], lonaxis_range=[-25, 130],
    )
    show(fig, height=460)
    missing = totals[totals["iso"].isna()]
    if len(missing):
        listed = ", ".join(missing["country"].head(6))
        st.caption(
            f"Renk ölçeği logaritmiktir. Bugünkü bir ülkeye karşılık gelmeyen "
            f"{number(missing['count'].sum())} eser haritada yok ({listed})."
        )


def size_charts(frame: pd.DataFrame, colors: dict) -> None:
    """Yükseklik–genişlik saçılımı ve ağırlık dağılımı."""
    left, right = st.columns(2)
    with left:
        st.subheader("Eserlerin boyutları")
        sizes = frame.assign(height=frame["height_cm"].fillna(frame["length_cm"]))
        sizes = sizes.dropna(subset=["height", "width_cm"])
        sizes["group"] = fold_other(sizes["classification_main"], colors)
        fig = px.scatter(
            sizes, x="width_cm", y="height", color="group", color_discrete_map=colors,
            category_orders={"group": [OTHER, *[name for name in colors if name != OTHER]]},
            log_x=True, log_y=True, opacity=0.55, hover_name="title", render_mode="webgl",
            labels={"width_cm": "Genişlik (cm)", "height": "Yükseklik veya uzunluk (cm)", "group": "Sınıf"},
        )
        fig.update_traces(marker_size=6)
        ticks = {"tickvals": [0.1, 1, 10, 100, 1000], "ticktext": ["0,1", "1", "10", "100", "1.000"]}
        show(fig, xaxis=ticks, yaxis=ticks)
        st.caption(f"Her nokta bir eser ({number(len(sizes))}). Eksenler logaritmiktir.")
    with right:
        st.subheader("Ağırlık dağılımı")
        weights = frame["weight_kg"].dropna()
        edges = [0, 0.001, 0.01, 0.1, 1, 10, 100, np.inf]
        names = ["1 g altı", "1–10 g", "10–100 g", "100 g–1 kg", "1–10 kg", "10–100 kg", "100 kg üstü"]
        bins = pd.cut(weights, edges, labels=names).value_counts().reindex(names)
        fig = go.Figure(
            go.Bar(
                x=names, y=bins, marker_color=BLUE, width=0.6, text=bins.map(number),
                textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:,} eser<extra></extra>",
            )
        )
        show(fig, barcornerradius=4, yaxis_title="Eser sayısı")
        st.caption(f"Yalnızca ağırlığı yazılmış {number(len(weights))} eser.")


def uncertainty_chart(frame: pd.DataFrame) -> None:
    """Belirsizlik bayraklarının oranları."""
    shares = pd.Series(
        {
            "Tarihi belirsiz (probably, or, ?)": frame["date_is_uncertain"].mean(),
            "Tarihi yaklaşık (ca.)": frame["date_is_approx"].mean(),
            "Ülkesi belirsiz": frame["country_is_uncertain"].mean(),
            "Ülkesi bilinmiyor": frame["country"].eq("Unknown").mean(),
            "Tarihi veya ülkesi belirsiz": (
                frame["date_is_uncertain"] | frame["country_is_uncertain"]
            ).mean(),
        }
    ).mul(100)
    labels = "%" + shares.round(1).astype(str).str.replace(".", ",", regex=False)
    show(
        horizontal_bars(shares.index, shares, labels, "%{y}: %{text}<extra></extra>"),
        height=290,
        xaxis_title="Eserlerin oranı (%)",
    )


setup_page("Dashboard", "📊")
everything = load_objects()
# Renkler filtrelenmemiş veriye göre atanır: filtre değişince kategorinin rengi değişmez.
class_colors = color_map(everything["classification_main"])
material_colors = color_map(everything["main_material"])
selected = sidebar_filters(everything)

if selected.empty:
    st.info("Bu filtrelere uyan eser yok. Soldaki filtrelerden birini kaldırın.")
    st.stop()

cards = st.columns(4)
cards[0].metric("Toplam eser", number(len(selected)))
cards[1].metric("Ülke veya bölge", number(selected.loc[selected["country"].ne("Unknown"), "country"].nunique()))
cards[2].metric(
    "Sergideki eser", number(selected["is_on_view"].sum()), help="Varsayım: galeri numarası dolu olan eser sergidedir."
)
cards[3].metric("Kamu malı oranı", f"%{selected['is_public_domain'].mean() * 100:.1f}".replace(".", ","))

st.subheader("Eserler nereden geliyor?")
map_chart(selected)

st.subheader("Yüzyıllara göre eser sayısı")
by_class = count_by_century(selected, "classification_main", class_colors)
figure = px.bar(
    by_class, x="label", y="count", color="group", color_discrete_map=class_colors,
    category_orders={"label": by_class["label"].unique().tolist()},
    labels={"label": "Yüzyıl (başlangıç yılına göre)", "count": "Eser sayısı", "group": "Sınıf"},
)
figure.update_traces(marker_line_color="#ffffff", marker_line_width=1)
show(figure, bargap=0.35)

st.subheader("Yüzyıllara göre ana malzemenin payı")
by_material = count_by_century(selected, "main_material", material_colors)
by_material = by_material[
    by_material.groupby("century")["count"].transform("sum").ge(MIN_WORKS_FOR_SHARE)
]
figure = px.area(
    by_material, x="label", y="count", color="group", color_discrete_map=material_colors, groupnorm="percent",
    category_orders={"label": by_material["label"].unique().tolist()}, custom_data=["count"],
    labels={"label": "Yüzyıl (başlangıç yılına göre)", "count": "Pay (%)", "group": "Malzeme"},
)
figure.for_each_trace(lambda trace: trace.update(fillcolor=material_colors[trace.name]))
figure.update_traces(
    line={"width": 1, "color": "#ffffff"}, hovertemplate="%{fullData.name}: %{customdata[0]:,} eser (%{y:.0f}%)<extra></extra>"
)
show(figure, hovermode="x unified", yaxis={"title": "Pay (%)", "range": [0, 100]})
st.caption(f"{MIN_WORKS_FOR_SHARE} eserden azı olan yüzyıllar, payları yanıltıcı olacağı için gösterilmez.")

st.subheader("Sınıflandırma")
tree = selected.assign(sub=selected["classification_sub"].fillna("Alt sınıf yok"))
tree = tree.groupby(["classification_main", "sub"], as_index=False).size()
tree["group"] = fold_other(tree["classification_main"], class_colors)
figure = px.treemap(
    tree, path=["classification_main", "sub"], values="size", color="group", color_discrete_map=class_colors | {"(?)": "#c4c4c4"}
)
figure.update_traces(hovertemplate="%{label}: %{value:,} eser<extra></extra>", marker_line_color="#ffffff")
show(figure, height=480)

# Saçılımda en fazla üç renk güvenle ayırt edilebildiği için kalanlar "Diğer"dir.
size_charts(selected, color_map(everything["classification_main"], count=3))

st.subheader("Verinin ne kadarı belirsiz?")
uncertainty_chart(selected)

with st.expander(f"Seçilen eserler (tablo, {number(len(selected))} satır)"):
    st.dataframe(
        selected[
            ["object_id", "title", "date_text", "century", "country", "classification_main", "main_material",
             "height_cm", "width_cm", "weight_kg", "link_resource"]
        ],
        hide_index=True,
        column_config={"link_resource": st.column_config.LinkColumn("Met sayfası", display_text="Aç")},
    )
