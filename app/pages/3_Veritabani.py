"""Veritabanı tabloları, ilişki şeması ve örnek satırlar."""

import pandas as pd
import streamlit as st
from common import number, query, setup_page

TABLES = {
    "objects": "Her satır bir eser",
    "countries": "Temizlenmiş, tekil ülke adları",
    "artists": "Sanatçılar",
    "object_artists": "Eser–sanatçı ilişkisi (çoka çok)",
    "object_materials": "Bir eserin tüm malzemeleri",
    "pipeline_runs": "Pipeline çalıştırma geçmişi",
    "cleaning_log": "Temizlik adımlarının kaydı",
    "pipeline_metrics": "Süreler, ham veri profili, kontroller",
    "alert_rules": "Bildirim kuralları",
    "notifications": "Gönderilen bildirimler",
}

setup_page("Veritabanı", "🗄️")
st.markdown("Temiz veri, `db/schema.sql` ile kurulan bir **SQLite** veritabanında durur.")

st.subheader("Tablolar")
# Döngü 10 tablo adı üzerindedir; satırlar üzerinde değil.
counts = [int(query(f"SELECT COUNT(*) AS n FROM {name}")["n"].iloc[0]) for name in TABLES]
st.dataframe(
    pd.DataFrame(
        {"Tablo": list(TABLES), "İçerik": list(TABLES.values()), "Satır": [number(n) for n in counts]}
    ),
    hide_index=True,
    width="stretch",
)

st.subheader("İlişki şeması")
st.graphviz_chart(
    """
    digraph {
        rankdir=LR; bgcolor="transparent"; nodesep=0.35; ranksep=0.9;
        node [shape=record, style=filled, fillcolor="#eaf3fe", color="#257de0", fontname="Arial", fontsize=11];
        edge [color="#666666", fontname="Arial", fontsize=10, fontcolor="#666666"];
        countries [label="countries|PK country_id\\lname\\l"];
        objects [label="objects|PK object_id\\lFK country_id\\ltitle, year_begin, century\\lmain_material, height_cm ...\\l"];
        artists [label="artists|PK artist_id\\ldisplay_name, nationality\\l"];
        object_artists [label="object_artists|FK object_id\\lFK artist_id\\lrole\\l"];
        object_materials [label="object_materials|FK object_id\\lmaterial, is_main\\l"];
        notifications [label="notifications|PK notification_id\\lFK rule_id, FK object_id\\lmessage, telegram_sent\\l", fillcolor="#f6f6f6", color="#999999"];
        alert_rules [label="alert_rules|PK rule_id\\lrule_type, params\\l", fillcolor="#f6f6f6", color="#999999"];
        pipeline_runs [label="pipeline_runs|PK run_id\\lstatus, source\\l", fillcolor="#f6f6f6", color="#999999"];
        cleaning_log [label="cleaning_log|FK run_id, step_no\\lproblem, fix\\l", fillcolor="#f6f6f6", color="#999999"];
        pipeline_metrics [label="pipeline_metrics|FK run_id, name\\lvalue\\l", fillcolor="#f6f6f6", color="#999999"];
        countries -> objects [label="1 : N"];
        objects -> object_artists [label="1 : N"];
        artists -> object_artists [label="1 : N", constraint=false];
        objects -> object_materials [label="1 : N"];
        objects -> notifications [label="1 : N"];
        alert_rules -> notifications [label="1 : N", constraint=false];
        pipeline_runs -> cleaning_log [label="1 : N"];
        pipeline_runs -> pipeline_metrics [label="1 : N"];
    }
    """,
    width="stretch",
)
st.caption("Mavi: eser verisi. Gri: pipeline kayıtları ve bildirimler.")

st.subheader("Örnek satırlar")
table = st.selectbox("Tablo", list(TABLES))
rows = query(f"SELECT * FROM {table} LIMIT 20")
# 19 haneli kimlikler tarayıcıda yuvarlanmasın diye metin olarak gösterilir.
ids = rows.columns.intersection(["artist_id"])
st.dataframe(rows.astype({name: "str" for name in ids}), hide_index=True, width="stretch")

with st.expander("schema.sql"):
    from src import config

    st.code(config.SCHEMA_SQL.read_text(encoding="utf-8"), language="sql")
