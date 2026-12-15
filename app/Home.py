"""Ana sayfa: projenin tanıtımı, pipeline şeması ve ana sayılar."""

import streamlit as st
from common import metrics, number, query, setup_page

setup_page("Met Müzesi · İslam Sanatı Veri Pipeline'ı", "🕌")

info = metrics()
runs = query("SELECT * FROM pipeline_runs WHERE status = 'success' ORDER BY run_id DESC")
objects = query("SELECT COUNT(*) AS n FROM objects")["n"].iloc[0]
steps = query("SELECT COUNT(DISTINCT step_no) AS n FROM cleaning_log")["n"].iloc[0]

st.markdown(
    "The Metropolitan Museum of Art'ın açık koleksiyon verisi büyük ama kirli: tarihler cümle "
    "gibi, ülkeler yüzlerce farklı yazımla, boyutlar alt alta tek hücrede. Bu proje ham dosyayı "
    "indirir, **tamamen kodla** temizler, veritabanına yükler ve burada gösterir."
)

columns = st.columns(4)
columns[0].metric("Ham satır", number(info["rows_raw"]))
columns[1].metric("Temiz satır", number(info["rows_clean"]), help="Hiçbir satır silinmedi")
columns[2].metric("İslam Sanatı eseri", number(objects))
columns[3].metric("Temizlik adımı", int(steps))

st.subheader("Pipeline nasıl çalışıyor?")
st.graphviz_chart(
    f"""
    digraph {{
        rankdir=LR; bgcolor="transparent";
        node [shape=box, style="rounded,filled", fillcolor="#eaf3fe", color="#257de0",
              fontname="Arial", fontsize=12, margin="0.2,0.12"];
        edge [color="#666666", fontname="Arial", fontsize=10, fontcolor="#666666"];
        raw [label="Ham CSV\\n{info['csv_mb']:.0f} MB"];
        clean [label="Temizlik\\n{steps} adım"];
        parquet [label="Parquet\\n{info['parquet_mb']:.0f} MB"];
        db [label="SQLite\\n{number(objects)} eser"];
        web [label="Web sayfası\\nve dashboard"];
        api [label="Met API\\ngüncellemeler", fillcolor="#f6f6f6", color="#999999"];
        tg [label="Bildirimler\\nTelegram", fillcolor="#f6f6f6", color="#999999"];
        raw -> clean [label="clean.py"];
        clean -> parquet;
        parquet -> db [label="load.py"];
        db -> web;
        api -> db [label="update.py", style=dashed];
        db -> tg [label="alerts.py", style=dashed];
    }}
    """,
    width="stretch",
)

st.subheader("Sayfalar")
st.page_link("pages/1_Ham_Veri.py", label="Ham Veri: kirli verinin gerçek örnekleri", icon="🧾")
st.page_link("pages/2_Temizlik_Adimlari.py", label="Temizlik Adımları: sorun, çözüm, önce/sonra", icon="🧹")
st.page_link("pages/3_Veritabani.py", label="Veritabanı: tablolar ve ilişkiler", icon="🗄️")
st.page_link("pages/4_Dashboard.py", label="Dashboard: koleksiyonu keşfet", icon="📊")
st.page_link("pages/5_Bildirimler.py", label="Bildirimler: kurallar ve güncellemeler", icon="🔔")

last = runs.iloc[0]
kind = {"full": "tam çalıştırma", "api_update": "API güncellemesi"}[last["source"]]
st.caption(
    f"Son başarılı işlem: {last['finished_at']} ({kind}). "
    "Veri: The Metropolitan Museum of Art Open Access, CC0."
)
