import json
from pathlib import Path

import pandas as pd
import streamlit as st

DATA = Path(__file__).parent.parent / "data"


@st.cache_data
def load():
    return json.loads((DATA / "ontology.json").read_text()), (DATA / "airbnb_business_ontology.ttl").read_text()


onto, ttl = load()
labels = {e["id"]: e["label"] for e in onto["entities"]}

st.caption("Business ontology derived from the semantic view `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW`.")
st.download_button("Download OWL ontology (.ttl)", ttl, "airbnb_business_ontology.ttl",
                   mime="text/turtle", icon=":material/download:")

with st.container(border=True):
    st.subheader("Entity relationship diagram")
    lines = ['digraph G { rankdir=LR; node [shape=box, style="rounded,filled", fontname=Helvetica];']
    colors = {"Fact / Event": "#dbeafe", "Master entity": "#dcfce7", "Reference data": "#fef9c3"}
    for e in onto["entities"]:
        lines.append(f'"{e["id"]}" [label="{e["label"]}\\n({e["kind"]})", fillcolor="{colors.get(e["kind"], "#f1f5f9")}"];')
        if e.get("parent"):
            lines.append(f'"{e["id"]}" -> "{e["parent"]}" [label="is a", style=dotted];')
    for r in onto["relationships"]:
        style = "solid" if r["in_semantic_view"] else "dashed"
        lines.append(f'"{r["source"]}" -> "{r["target"]}" [label="{r["name"]}", style={style}];')
    lines.append("}")
    st.graphviz_chart("\n".join(lines), use_container_width=True)
    st.caption("Solid: join in the semantic view. Dashed: logical link. Dotted: specialisation.")

tab_e, tab_r, tab_m, tab_g = st.tabs(["Entities", "Relationships", "Metrics", "Glossary & rules"])

with tab_e:
    choice = st.selectbox("Entity", list(labels), format_func=labels.get)
    e = next(x for x in onto["entities"] if x["id"] == choice)
    st.markdown(f"**{e['label']}** · :blue-badge[{e['kind']}]")
    st.write(e["def"])
    c = st.columns(3)
    c[0].metric("Rows", e["rows"])
    c[1].metric("Key", e["key"])
    c[2].metric("Source table", e["table"])
    st.markdown("**Synonyms:** " + ", ".join(e["synonyms"]))
    st.dataframe(pd.DataFrame(e["attrs"], columns=["Property", "Column", "Type", "Meaning"]),
                 hide_index=True, use_container_width=True)

with tab_r:
    rel = pd.DataFrame(onto["relationships"])
    rel["source"] = rel["source"].map(labels)
    rel["target"] = rel["target"].map(labels)
    rel["in_semantic_view"] = rel["in_semantic_view"].map({True: "Join", False: "Logical only"})
    st.dataframe(rel, hide_index=True, use_container_width=True)
    st.markdown("**Value sets**")
    st.dataframe(pd.DataFrame([{"Concept": k, "Meaning": v["meaning"], "Allowed values": ", ".join(v["values"])}
                               for k, v in onto["value_sets"].items()]), hide_index=True, use_container_width=True)

with tab_m:
    m = pd.DataFrame(onto["metrics"])
    m["entity"] = m["entity"].map(labels)
    st.dataframe(m, hide_index=True, use_container_width=True)

with tab_g:
    term = st.text_input("Search the glossary", placeholder="e.g. property, owner, snapshot")
    rows = [{"Term": e["label"], "Definition": e["def"], "Synonyms": ", ".join(e["synonyms"])} for e in onto["entities"]]
    g = pd.DataFrame(rows).sort_values("Term")
    if term:
        g = g[g.apply(lambda r: term.lower() in " ".join(r).lower(), axis=1)]
    st.dataframe(g, hide_index=True, use_container_width=True)
    st.markdown("**Business rules**")
    for i, r in enumerate(onto["rules"], 1):
        st.markdown(f"{i}. {r}")
