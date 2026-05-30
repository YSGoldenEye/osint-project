"""
OSINT 분석 시스템 - Streamlit 대시보드
실행: streamlit run dashboard.py
"""

import streamlit as st
import sqlite3
import json
import pandas as pd
import networkx as nx
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path

DB_PATH = "osint_research.db"

st.set_page_config(
    page_title="OSINT 탐지 분석 대시보드",
    page_icon="🔍",
    layout="wide",
)

st.title("🔍 공개 메신저 채널 위험 게시물 탐지 시스템")
st.caption("본 시스템은 가상 데이터 기반 연구용 분석 보조 도구입니다. AI 결과는 참고용이며 최종 판단은 사람이 수행합니다.")

# ── 데이터 로드 ──────────────────────────────────────────
@st.cache_data(ttl=30)
def load_posts():
    if not Path(DB_PATH).exists():
        return pd.DataFrame()
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM posts ORDER BY final_score DESC", con)
    con.close()
    df["contacts"] = df["contacts"].apply(lambda x: json.loads(x) if x else [])
    df["keywords"] = df["keywords"].apply(lambda x: json.loads(x) if x else [])
    return df

@st.cache_data(ttl=30)
def load_contacts():
    if not Path(DB_PATH).exists():
        return pd.DataFrame()
    con = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM contacts ORDER BY post_count DESC", con)
    con.close()
    return df

df = load_posts()
contacts_df = load_contacts()

if df.empty:
    st.warning("⚠️ 데이터가 없습니다. `python run_pipeline.py`를 먼저 실행하세요.")
    st.stop()

# ── 요약 지표 ────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("수집 게시글", f"{len(df):,}건")
c2.metric("고위험", f"{(df.risk_level=='high').sum()}건",
          delta=f"{(df.risk_level=='high').mean()*100:.1f}%", delta_color="inverse")
c3.metric("의심", f"{(df.risk_level=='medium').sum()}건")
c4.metric("반복 연락수단",
          f"{(contacts_df.post_count >= 2).sum()}개" if not contacts_df.empty else "0개")

st.divider()

# ── 차트 행 ──────────────────────────────────────────────
col_a, col_b = st.columns(2)

with col_a:
    st.subheader("위험도 분포")
    counts = df.risk_level.value_counts().reindex(["high","medium","low"], fill_value=0)
    fig = px.pie(values=counts.values, names=["고위험","의심","정상"],
                 color_discrete_sequence=["#E24B4A","#EF9F27","#639922"],
                 hole=0.5)
    fig.update_layout(margin=dict(t=20,b=20,l=0,r=0), height=240,
                      showlegend=True, legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)

with col_b:
    st.subheader("채널별 고위험 게시글 수")
    ch = (df[df.risk_level=="high"].groupby("channel_id")
          .size().reset_index(name="count").sort_values("count", ascending=True))
    fig2 = px.bar(ch, x="count", y="channel_id", orientation="h",
                  color_discrete_sequence=["#378ADD"])
    fig2.update_layout(margin=dict(t=20,b=20,l=0,r=0), height=240,
                       xaxis_title="건수", yaxis_title="")
    st.plotly_chart(fig2, use_container_width=True)

# ── 게시글 목록 ──────────────────────────────────────────
st.subheader("탐지 게시글 목록")

risk_filter = st.selectbox("위험도 필터", ["전체","고위험","의심","정상"],
                            horizontal=True if hasattr(st,"horizontal") else False)
mapping = {"전체": None, "고위험": "high", "의심": "medium", "정상": "low"}
filtered = df if mapping[risk_filter] is None else df[df.risk_level == mapping[risk_filter]]

show_df = filtered[["post_id","channel_id","risk_level","final_score",
                     "text_clean","contacts"]].copy()
show_df.columns = ["ID","채널","위험도","점수","게시글 내용","연락수단"]
show_df["위험도"] = show_df["위험도"].map({"high":"🔴 고위험","medium":"🟡 의심","low":"🟢 정상"})
show_df["점수"] = show_df["점수"].round(1)
show_df["연락수단"] = show_df["연락수단"].apply(lambda x: ", ".join(x) if x else "-")
st.dataframe(show_df, use_container_width=True, height=300)

# ── 반복 연락수단 ────────────────────────────────────────
if not contacts_df.empty:
    st.subheader("반복 연락수단 TOP 10")
    top10 = contacts_df.head(10)[["contact_id","post_count","channel_count"]]
    top10.columns = ["연락수단 ID","등장 게시글 수","채널 수"]
    st.dataframe(top10, use_container_width=True, height=280)

# ── 관계망 시각화 ────────────────────────────────────────
st.subheader("계정 · 게시글 · 연락수단 관계망")

graph_path = Path("output/graph.json")
if graph_path.exists():
    with open(graph_path, encoding="utf-8") as f:
        gdata = json.load(f)

    G = nx.Graph()
    for n in gdata["nodes"]:
        G.add_node(n["id"], **{k:v for k,v in n.items() if k!="id"})
    for e in gdata["edges"]:
        G.add_edge(e["source"], e["target"])

    pos = nx.spring_layout(G, seed=42, k=1.5)

    color_map = {"account": "#7F77DD", "post_high": "#E24B4A",
                 "post_medium": "#EF9F27", "post_low": "#639922",
                 "contact": "#185FA5"}

    edge_x, edge_y = [], []
    for u, v in G.edges():
        x0,y0 = pos[u]; x1,y1 = pos[v]
        edge_x += [x0,x1,None]; edge_y += [y0,y1,None]

    edge_trace = go.Scatter(x=edge_x, y=edge_y, mode="lines",
                            line=dict(width=0.7, color="#cccccc"),
                            hoverinfo="none")

    node_x, node_y, node_color, node_text = [], [], [], []
    for node in G.nodes():
        x, y = pos[node]
        node_x.append(x); node_y.append(y)
        d = G.nodes[node]
        t = d.get("type","")
        if t == "account":
            node_color.append("#7F77DD")
        elif t == "post":
            rl = d.get("risk_level","low")
            node_color.append({"high":"#E24B4A","medium":"#EF9F27","low":"#639922"}.get(rl,"#aaa"))
        elif t == "contact":
            node_color.append("#185FA5")
        else:
            node_color.append("#aaaaaa")
        node_text.append(node.split(":")[-1][:12])

    node_trace = go.Scatter(x=node_x, y=node_y, mode="markers+text",
                            text=node_text, textposition="top center",
                            textfont=dict(size=8),
                            marker=dict(size=10, color=node_color,
                                        line=dict(width=0.5, color="white")),
                            hoverinfo="text")

    fig3 = go.Figure(data=[edge_trace, node_trace],
                     layout=go.Layout(
                         height=420,
                         showlegend=False,
                         margin=dict(t=10,b=10,l=10,r=10),
                         xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                         yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                     ))
    st.plotly_chart(fig3, use_container_width=True)
else:
    st.info("관계망 데이터가 없습니다. 파이프라인을 실행하세요.")

# ── CSV 다운로드 ─────────────────────────────────────────
st.divider()
csv_data = filtered[["post_id","channel_id","risk_level","final_score","text_clean"]]\
    .to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
st.download_button("📥 결과 CSV 다운로드", csv_data,
                   file_name="osint_results.csv", mime="text/csv")

# ── 성능 평가 섹션 ────────────────────────────────────────
st.divider()
st.subheader("탐지 성능 평가 결과")

eval_path = Path("output/evaluation_report.json")
if eval_path.exists():
    with open(eval_path, encoding="utf-8") as f:
        ev = json.load(f)

    e1, e2, e3, e4 = st.columns(4)
    e1.metric("전체 정확도", f"{ev['accuracy']*100:.2f}%")
    e2.metric("오탐 건수 (FP)", f"{ev['false_positive_count']}건",
              delta=f"오탐률 {ev['false_positive_rate']*100:.1f}%", delta_color="inverse")
    e3.metric("미탐 건수 (FN)", f"{ev['false_negative_count']}건",
              delta=f"미탐률 {ev['false_negative_rate']*100:.1f}%", delta_color="inverse")
    classes = list(ev["f1_per_class"].keys())
    avg_f1 = sum(ev["f1_per_class"].values()) / len(classes)
    e4.metric("평균 F1-Score", f"{avg_f1:.4f}")

    col_ev1, col_ev2 = st.columns(2)

    with col_ev1:
        st.markdown("**클래스별 Precision / Recall / F1**")
        perf_data = []
        for cls in classes:
            perf_data.append({
                "클래스": cls,
                "정밀도": ev["precision_per_class"][cls],
                "재현율": ev["recall_per_class"][cls],
                "F1": ev["f1_per_class"][cls],
            })
        perf_df = pd.DataFrame(perf_data)
        fig_perf = px.bar(
            perf_df.melt(id_vars="클래스", var_name="지표", value_name="값"),
            x="클래스", y="값", color="지표", barmode="group",
            color_discrete_sequence=["#378ADD", "#EF9F27", "#639922"],
            range_y=[0, 1.05],
        )
        fig_perf.update_layout(height=260, margin=dict(t=10, b=10, l=0, r=0),
                               legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig_perf, use_container_width=True)

    with col_ev2:
        st.markdown("**혼동 행렬 (Confusion Matrix)**")
        cm = ev["confusion_matrix"]
        cm_df = pd.DataFrame(cm,
                             index=["실제:정상", "실제:의심", "실제:고위험"],
                             columns=["예측:정상", "예측:의심", "예측:고위험"])
        fig_cm = px.imshow(cm_df, text_auto=True,
                           color_continuous_scale=["#EAF3DE", "#185FA5"],
                           aspect="auto")
        fig_cm.update_layout(height=260, margin=dict(t=10, b=10, l=0, r=0))
        st.plotly_chart(fig_cm, use_container_width=True)

    with st.expander("오탐(FP) / 미탐(FN) 사례 보기"):
        fc1, fc2 = st.columns(2)
        with fc1:
            st.markdown("**오탐 사례** — 정상 → 의심/고위험 오분류")
            if ev["fp_examples"]:
                for ex in ev["fp_examples"]:
                    st.caption(f"`{ex['post_id']}` 점수={ex['final_score']:.1f}  {ex['text_clean'][:50]}")
            else:
                st.caption("오탐 없음")
        with fc2:
            st.markdown("**미탐 사례** — 의심/고위험 → 정상 오분류")
            for ex in ev["fn_examples"]:
                st.caption(f"`{ex['post_id']}` 점수={ex['final_score']:.1f}  {ex['text_clean'][:50]}")

    with st.expander("전체 Classification Report 보기"):
        st.code(ev["class_report_text"], language="text")
else:
    st.info("평가 데이터가 없습니다. `python evaluate.py`를 실행하세요.")
