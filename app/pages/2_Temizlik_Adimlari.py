"""Temizlik log'undan otomatik oluşan adım adım açıklama."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import BLUE_RAMP, cleaning_log, horizontal_bars, metrics, number, setup_page, show

setup_page("Temizlik Adımları", "🧹")
log, info = cleaning_log(), metrics()
timing = info["read_timing"]

st.markdown("Bu sayfa temizlik log'undan otomatik oluşur. Her adım için sorun, çözüm ve gerçek örnekler var.")

left, right = st.columns(2)
with left:
    st.subheader("Ham veriden veritabanına")
    stages = ["Ham CSV", "Temiz Parquet", "Veritabanı (İslam Sanatı)"]
    values = [info["rows_raw"], info["rows_clean"], timing["selected_rows"]]
    fig = go.Figure(
        go.Funnel(
            y=stages, x=values, text=[number(value) for value in values], textinfo="text",
            textposition=["inside", "inside", "outside"], marker_color=BLUE_RAMP[2],
            hovertemplate="%{y}: %{text} satır<extra></extra>",
        )
    )
    show(fig, height=300)
    st.caption("Temizlikte hiç satır silinmez. Son düşüş, yalnızca İslam Sanatı'nın yüklenmesindendir.")
with right:
    st.subheader("Adımların etkisi (İslam Sanatı)")
    show(
        horizontal_bars(
            log["step_no"].astype(str) + ". " + log["step_name"], log["rows_affected_islamic"],
            log["rows_affected_islamic"].map(number), "%{y}: %{x:,} satır<extra></extra>",
        ),
        height=520,
        xaxis_title="Etkilenen satır",
    )

st.subheader("Adımlar")
# Döngü 17 adımın arayüz kutuları üzerindedir, veri işlemez.
for step in log.to_dict("records"):
    with st.expander(
        f"**{step['step_no']}. {step['step_name']}** · {number(step['rows_affected_islamic'])} eser"
    ):
        st.markdown(f"**Sorun:** {step['problem'].replace('|', chr(92) + '|')}")
        st.markdown(f"**Çözüm:** {step['fix'].replace('|', chr(92) + '|')}")
        st.caption(
            f"Sütunlar: {', '.join(step['columns'])} · Tüm bölümlerde etkilenen satır: "
            f"{number(step['rows_affected'])}"
        )
        before, after = st.columns(2)
        before.markdown("Önce")
        before.dataframe(pd.DataFrame(step["examples_before"]), hide_index=True)
        after.markdown("Sonra")
        after.dataframe(pd.DataFrame(step["examples_after"]), hide_index=True)

st.subheader("Met'in yıllarıyla doğrulama")
check = log.loc[log["step_no"].eq(6), "details"].iloc[0]
cards = st.columns(3)
cards[0].metric("Karşılaştırılan eser", number(check["islamic"]["compared"]))
cards[1].metric("Tam eşleşme", f"%{check['islamic']['exact_pct']:.1f}".replace(".", ","))
cards[2].metric(
    f"±{check['tolerance_years']} yıl içinde", f"%{check['islamic']['tolerance_pct']:.1f}".replace(".", ",")
)
text, count = next(iter(check["most_common_islamic"].items()))
st.markdown(
    f"Uyuşmayan kayıtların **{number(count)}** tanesi tek bir ifadeden geliyor: *{text}*. "
    "Met bu ifade için kendi genel kuralından farklı yıllar yazmış."
)
with st.expander("En büyük uyuşmazlıklar"):
    st.dataframe(pd.DataFrame(check["worst_islamic"]), hide_index=True)

st.subheader("Parquet kazancı")
speed = pd.DataFrame(
    {
        "read": ["CSV (tamamı)", "Parquet (tamamı)", "Parquet (yalnızca gereken)"],
        "seconds": [info["csv_read_seconds"], timing["parquet_full_seconds"], timing["parquet_selective_seconds"]],
    }
)
labels = speed["seconds"].map("{:.2f} sn".format).str.replace(".", ",", regex=False)
show(
    horizontal_bars(speed["read"], speed["seconds"], labels, "%{y}: %{text}<extra></extra>"),
    height=230,
    xaxis_title="Okuma süresi (saniye)",
)
st.caption(
    f"Dosya boyutu {info['csv_mb']:.0f} MB'tan {info['parquet_mb']:.0f} MB'a indi. Veritabanına yükleyen "
    f"script {timing['total_columns']} sütundan {timing['selected_columns']} tanesini okur."
)

st.subheader("Sorun çıkmayan kontroller")
checks = pd.DataFrame(info["checks"])
checks["ok"] = checks["ok"].map({True: "✅ Sorun yok", False: "⚠️ İncelenmeli"})
st.dataframe(
    checks.rename(columns={"check": "Kontrol", "problems": "Sorunlu kayıt", "ok": "Sonuç"}), hide_index=True
)
