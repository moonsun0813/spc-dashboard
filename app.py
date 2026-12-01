"""SECOM 半導體製程 SPC 儀表板。"""
import sqlite3

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.load_data import DB_PATH, main as build_db
from src.spc import imr_limits, moving_range, western_electric

RULES = ["rule1", "rule2", "rule3", "rule4"]

st.set_page_config(page_title="SECOM SPC 儀表板", layout="wide")


# ---------- 讀取資料 ----------

def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """執行 SQL，回傳 DataFrame。"""
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


@st.cache_data
def load_sensor_list() -> list[str]:
    return query("SELECT DISTINCT sensor FROM sensors ORDER BY sensor")["sensor"].tolist()


@st.cache_data
def load_sensor(sensor: str) -> pd.DataFrame:
    df = query(
        """
        SELECT m.id, m.timestamp, m.label, s.value
        FROM sensors s JOIN measurements m ON s.id = m.id
        WHERE s.sensor = ?
        ORDER BY m.id
        """,
        (sensor,),
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


# ---------- 第一次執行時建立資料庫 ----------

if not DB_PATH.exists():
    with st.spinner("第一次執行，正在建立資料庫…"):
        build_db()

# ---------- 側邊欄 ----------

st.sidebar.header("設定")
sensor = st.sidebar.selectbox("感測器", load_sensor_list())
n_phase1 = st.sidebar.slider("Phase I 筆數", min_value=50, max_value=1000, value=300, step=50)
rules = st.sidebar.multiselect("判異規則", RULES, default=RULES)

# ---------- 計算管制界限與判異 ----------

df = load_sensor(sensor)
try:
    lim = imr_limits(df["value"].iloc[:n_phase1])
    flags = western_electric(df["value"], lim["center"], lim["sigma"])
except ValueError as e:
    st.error(f"這個感測器無法計算管制界限：{e}")
    st.stop()

if rules:
    df["rules"] = flags[rules].apply(lambda row: ", ".join(r for r in rules if row[r]), axis=1)
else:
    df["rules"] = ""
df["alarm"] = df["rules"] != ""

# ---------- 數字卡片 ----------

st.title("SECOM 半導體製程 SPC 儀表板")
c1, c2, c3 = st.columns(3)
c1.metric("總筆數", f"{len(df)}")
c2.metric("不通過率", f"{df['label'].mean():.1%}")
c3.metric(f"{sensor} 異常點數", f"{int(df['alarm'].sum())}")

# 各規則觸發次數
if rules:
    st.caption("各規則觸發點數：" + "　".join(f"{r}: {int(flags[r].sum())}" for r in rules))

phase1_end = df["timestamp"].iloc[n_phase1 - 1]

# ---------- I 管制圖 ----------

st.subheader("I 管制圖")
fig = go.Figure()
fig.add_vrect(x0=df["timestamp"].iloc[0], x1=phase1_end,
              fillcolor="gray", opacity=0.15, line_width=0,
              annotation_text="Phase I", annotation_position="top left")
fig.add_trace(go.Scatter(
    x=df["timestamp"], y=df["value"], mode="lines+markers", name="量測值",
    marker=dict(size=4), line=dict(width=1),
))

# 中心線、管制界限
for name, y, dash in [("UCL", lim["ucl"], "dash"),
                      ("CL", lim["center"], "solid"),
                      ("LCL", lim["lcl"], "dash")]:
    fig.add_hline(y=y, line_dash=dash, annotation_text=name)

# ±1σ、±2σ 參考線
for k in (1, 2):
    for sign in (1, -1):
        fig.add_hline(y=lim["center"] + sign * k * lim["sigma"],
                      line_dash="dot", line_width=1, opacity=0.4)

# 不通過的生產紀錄
fails = df[df["label"] == 1]
fig.add_trace(go.Scatter(
    x=fails["timestamp"], y=fails["value"], mode="markers", name="不通過",
    marker=dict(symbol="x", color="orange", size=9),
))

# 異常點
alarm = df[df["alarm"]]
fig.add_trace(go.Scatter(
    x=alarm["timestamp"], y=alarm["value"], mode="markers", name="異常點",
    marker=dict(color="red", size=7), text=alarm["rules"],
    hovertemplate="%{x}<br>值 = %{y}<br>%{text}<extra></extra>",
))
fig.update_layout(height=450, xaxis_title="時間", yaxis_title=sensor)
st.plotly_chart(fig)

# ---------- MR 管制圖 ----------

st.subheader("MR 管制圖")
df["mr"] = moving_range(df["value"])
fig_mr = go.Figure()
fig_mr.add_vrect(x0=df["timestamp"].iloc[0], x1=phase1_end,
                 fillcolor="gray", opacity=0.15, line_width=0)
fig_mr.add_trace(go.Scatter(
    x=df["timestamp"], y=df["mr"], mode="lines+markers", name="MR",
    marker=dict(size=3), line=dict(width=1),
))
fig_mr.add_hline(y=lim["mr_bar"], annotation_text="MR̄")
fig_mr.add_hline(y=lim["mr_ucl"], line_dash="dash", annotation_text="UCL")
fig_mr.update_layout(height=300, xaxis_title="時間", yaxis_title="移動全距")
st.plotly_chart(fig_mr)

# ---------- 異常點列表 ----------

st.subheader("異常點列表")
table = df.loc[df["alarm"], ["timestamp", "value", "label", "rules"]].copy()
table.insert(0, "phase", np.where(table.index < n_phase1, "I", "II"))
table.columns = ["階段", "時間", "數值", "不通過", "觸發規則"]
st.dataframe(table, hide_index=True)
st.download_button(
    "下載 CSV",
    data=table.to_csv(index=False).encode("utf-8-sig"),
    file_name=f"{sensor}_alarms.csv",
    mime="text/csv",
)