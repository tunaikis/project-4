"""Ham verideki gerçek kirli örnekler ve boş değer oranları."""

import pandas as pd
import streamlit as st
from common import horizontal_bars, metrics, number, setup_page, show

setup_page("Ham Veri", "🧾")
info = metrics()
profile = info["raw_profile"]

st.markdown(
    f"Ham dosyada **{number(info['rows_raw'])} satır** ve **{info['columns_raw']} sütun** var. "
    "Aşağıdaki örnekler İslam Sanatı bölümünden, hiç değiştirilmeden alındı."
)

st.subheader("Sorun türüne göre gerçek örnekler")
problems = profile["samples"]
choice = st.selectbox(
    "Sorun türü", list(problems), format_func=lambda name: f"{name} ({number(problems[name]['count'])} eser)"
)
sample = problems[choice]
st.markdown(f"Sütun: `{sample['column']}` · Etkilenen eser: **{number(sample['count'])}**")
st.code("\n――――――\n".join(sample["examples"]), language=None)

st.subheader("Sorunların yaygınlığı")
counts = pd.DataFrame(
    {"problem": list(problems), "count": [item["count"] for item in problems.values()]}
).sort_values("count", ascending=False)
show(
    horizontal_bars(
        counts["problem"], counts["count"], counts["count"].map(number), "%{y}: %{x:,} eser<extra></extra>"
    ),
    height=470,
    xaxis_title="Eser sayısı",
)

st.subheader("Sütunlardaki boş değer oranı")
nulls = pd.DataFrame(profile["null_pct"])
st.caption(
    f"{int(nulls['null_pct'].eq(100).sum())} sütun İslam Sanatı'nda tamamen boş, "
    f"{int(nulls['null_pct'].eq(0).sum())} sütun hiç boş değil. Yalnızca arada kalanlar çizildi."
)
partial = nulls[nulls["null_pct"].between(0, 100, inclusive="neither")].sort_values(
    "null_pct", ascending=False
)
show(
    horizontal_bars(
        partial["column"], partial["null_pct"],
        "%" + partial["null_pct"].astype(str).str.replace(".", ",", regex=False),
        "%{y}: %{text} boş<extra></extra>",
    ),
    height=760,
    xaxis={"title": "Boş değer oranı (%)", "range": [0, 108]},
)
with st.expander("Tüm sütunlar (tablo)"):
    st.dataframe(nulls.rename(columns={"column": "Sütun", "null_pct": "Boş (%)"}), hide_index=True)
