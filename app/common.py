"""Tüm sayfaların ortak parçaları: veri okuma, sol menü, renkler, grafik biçimi."""

import json
import sys
from contextlib import closing
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, load  # noqa: E402

# Renk körlüğüne uygunluğu bu sırayla doğrulanmış palet; sıra değiştirilmemeli.
SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
OTHER_COLOR = "#c4c4c4"
OTHER = "Diğer"
BLUE = SERIES_COLORS[0]
BLUE_RAMP = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
INK, INK_SECONDARY, GRID = "#191919", "#666666", "#e7e7e7"


def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Veritabanını okur; sonuç, veritabanı dosyası değişene kadar önbellekte kalır."""
    return _query(sql, params, str(config.DB_PATH), config.DB_PATH.stat().st_mtime_ns)


@st.cache_data(show_spinner=False, max_entries=100)
def _query(sql: str, params: tuple, path: str, version: int) -> pd.DataFrame:
    """Önbellekli okuma; path ve version önbellek anahtarının parçasıdır."""
    with closing(load.connect()) as conn:
        return pd.read_sql(sql, conn, params=list(params))


def setup_page(title: str, icon: str) -> None:
    """Sayfa ayarı, başlık ve sol menüdeki okunmamış bildirim sayısı."""
    st.set_page_config(page_title=title, page_icon=icon, layout="wide")
    if not config.DB_PATH.exists():
        st.error("Veritabanı bulunamadı. Önce `python run_pipeline.py` komutunu çalıştırın.")
        st.stop()
    unread = query("SELECT COUNT(*) AS n FROM notifications WHERE is_read = 0")["n"].iloc[0]
    st.sidebar.page_link(
        "pages/5_Bildirimler.py", label=f"Okunmamış bildirim: {unread}", icon="🔔"
    )
    st.title(title)


def cleaning_log() -> pd.DataFrame:
    """Son tam çalıştırmanın temizlik log'u (JSON sütunları açılmış)."""
    log = query(
        "SELECT * FROM cleaning_log WHERE run_id = (SELECT MAX(run_id) FROM cleaning_log) "
        "ORDER BY step_no"
    )
    columns = ["columns", "examples_before", "examples_after", "details"]
    return log.assign(**log[columns].map(json.loads))


def metrics() -> dict:
    """Son tam çalıştırmanın ölçümleri."""
    rows = query(
        "SELECT name, value FROM pipeline_metrics "
        "WHERE run_id = (SELECT MAX(run_id) FROM pipeline_metrics)"
    )
    return rows.set_index("name")["value"].map(json.loads).to_dict()


def number(value: float) -> str:
    """15756 -> 15.756"""
    return f"{value:,.0f}".replace(",", ".")


def color_map(values: pd.Series, count: int = len(SERIES_COLORS)) -> dict[str, str]:
    """En sık değerlere sabit renk verir. Filtrelenmemiş veriyle çağrılmalıdır."""
    top = values.value_counts().index[:count]
    return dict(zip(top, SERIES_COLORS)) | {OTHER: OTHER_COLOR}


def fold_other(values: pd.Series, colors: dict[str, str]) -> pd.Series:
    """Rengi olmayan değerleri 'Diğer' altında toplar."""
    return values.where(values.isin(list(colors)), OTHER)


def show(fig: go.Figure, height: int = 420, **layout) -> None:
    """Grafiğe ortak sade biçimi uygular ve çizer."""
    fig.update_layout(
        height=height,
        margin={"l": 10, "r": 10, "t": 30, "b": 10},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"color": INK, "size": 13},
        separators=",.",
        legend={"title": None, "orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        **layout,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, tickfont_color=INK_SECONDARY, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont_color=INK_SECONDARY, automargin=True)
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})


def horizontal_bars(labels: pd.Series, values: pd.Series, text: pd.Series, hover: str) -> go.Figure:
    """Tek renkli, ucu değer etiketli yatay çubuk grafik."""
    fig = go.Figure(
        go.Bar(
            x=values, y=labels, text=text, orientation="h", marker_color=BLUE, width=0.6,
            textposition="outside", cliponaxis=False, hovertemplate=hover,
        )
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(range=[0, values.max() * 1.3 or 1], tickformat=",")  # etikete yer bırak
    fig.update_layout(barcornerradius=4)
    return fig
