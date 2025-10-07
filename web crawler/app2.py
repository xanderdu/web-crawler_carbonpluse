# app.py
import pandas as pd
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="新聞爬蟲看板", layout="wide")

st.title("新聞爬蟲看板")
st.caption("資料來源：你的 crow.py 爬蟲匯出檔")

# 讀檔：支援 CSV 或 JSON（list[dict] 形式）
DATA_CANDIDATES = ["news.csv", "news.json", r"h:\我的雲端硬碟\09.中興大學\05.碩士論文\新聞爬蟲\news.csv"]
df = None
for p in DATA_CANDIDATES:
    if Path(p).exists():
        if p.endswith(".csv"):
            df = pd.read_csv(p)
        else:
            df = pd.read_json(p)
        st.success(f"已載入資料：{p}")
        break

if df is None:
    st.warning("找不到資料檔（news.csv 或 news.json）。請先把爬蟲結果輸出成其中一種格式。")
else:
    # 常見欄位：title, url, source, published_at, summary
    # 讓使用者搜尋 / 篩選
    with st.sidebar:
        st.subheader("篩選")
        keyword = st.text_input("關鍵字（搜尋標題/摘要）")
        sources = sorted(list(df["source"].dropna().unique())) if "source" in df.columns else []
        sel_sources = st.multiselect("來源", sources, default=sources)
        date_col = "published_at" if "published_at" in df.columns else None

    q = df.copy()

    # 清理欄位型態
    if date_col:
        q[date_col] = pd.to_datetime(q[date_col], errors="coerce")

    # 關鍵字過濾
    if keyword:
        kw = keyword.lower()
        title_mask = q["title"].str.lower().str.contains(kw, na=False) if "title" in q.columns else False
        summ_mask  = q["summary"].str.lower().str.contains(kw, na=False) if "summary" in q.columns else False
        q = q[ title_mask | summ_mask ]

    # 來源過濾
    if "source" in q.columns and sel_sources:
        q = q[q["source"].isin(sel_sources)]

    # 排序（預設新到舊）
    if date_col and q[date_col].notna().any():
        q = q.sort_values(date_col, ascending=False)

    st.dataframe(q, use_container_width=True)

    # 下載按鈕
    st.download_button("下載目前結果（CSV）", q.to_csv(index=False).encode("utf-8-sig"), file_name="filtered_news.csv")
