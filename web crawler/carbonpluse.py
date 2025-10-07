# carbonpluse.py
# ------------------------------------------------------------
# 抓取 Carbon Pulse Europe 分類 (site=cpp) 的 RSS 清單，支援翻頁
# 產出：carbon_pulse_europe.csv 與 carbon_pulse_europe.json
# 需求套件：
#   pip install feedparser pandas dateparser cloudscraper beautifulsoup4 lxml
# ------------------------------------------------------------

import time
import json
from pathlib import Path
from urllib.parse import urljoin
import feedparser
import pandas as pd
import dateparser
import cloudscraper
from bs4 import BeautifulSoup

BASE       = "https://carbon-pulse.com"
CATEGORY   = "category/emea/europe"
SITE_QS    = "site=cpp"
START_FEED = f"{BASE}/{CATEGORY}/feed/?{SITE_QS}"  # 第 1 頁 RSS

# -----------------------------
# 解析單筆 RSS entry
# -----------------------------
def parse_entry(e):
    title = (e.get("title") or "").strip()
    link  = (e.get("link") or "").strip()

    # 日期（published > updated）
    dt_text = e.get("published") or e.get("updated") or ""
    try:
        dt = dateparser.parse(dt_text, languages=["en"])
        published_at = dt.isoformat() if dt else dt_text
    except Exception:
        published_at = dt_text

    author = e.get("author", "")
    source = "Carbon Pulse"

    # 摘要（content:encoded > summary > description），移除 HTML
    summary = ""
    if "content" in e and e["content"]:
        summary = BeautifulSoup(e["content"][0].get("value", ""), "lxml").get_text(" ", strip=True)
    elif "summary" in e and e["summary"]:
        summary = BeautifulSoup(e["summary"], "lxml").get_text(" ", strip=True)
    elif "description" in e and e["description"]:
        summary = BeautifulSoup(e["description"], "lxml").get_text(" ", strip=True)

    return {
        "title": title,
        "url": link,
        "published_at": published_at,
        "summary": summary,
        "author": author,
        "source": source,
        "category": "EMEA/Europe",
    }

# -----------------------------
# 抓取單一 RSS 頁面：先用 feedparser；若無資料再用 cloudscraper 把 XML 拉回來
# -----------------------------
def fetch_feed_page(feed_url, timeout=25):
    fp = feedparser.parse(feed_url)
    if fp.get("entries"):
        return fp

    # 備援（增加 UA / cookies）
    scraper = cloudscraper.create_scraper(
        browser={"browser": "chrome", "platform": "windows", "mobile": False}
    )
    scraper.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome Safari",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.8",
        "Referer": BASE,
    })
    res = scraper.get(feed_url, timeout=timeout)
    res.raise_for_status()
    return feedparser.parse(res.text)

# -----------------------------
# 主流程：翻頁抓取
# max_pages：最多抓幾頁（每頁通常 10 則）
# sleep_sec：頁與頁之間的等待秒數（禮貌節流）
# item_limit：抓到 N 則就提前停（None 表示不限制）
# -----------------------------
def crawl_via_rss(start_feed=START_FEED, max_pages=12, sleep_sec=2.5, item_limit=None):
    all_rows = []
    for page in range(1, max_pages + 1):
        feed_url = f"{start_feed}&paged={page}" if page > 1 else start_feed
        print(f"[RSS p{page}] GET {feed_url}")
        fp = fetch_feed_page(feed_url)
        entries = fp.get("entries", [])
        if not entries:
            print("  -> no entries, stop.")
            break

        rows = [parse_entry(e) for e in entries]
        print(f"  -> {len(rows)} entries")
        all_rows.extend(rows)

        if item_limit is not None and len(all_rows) >= item_limit:
            print(f"  -> reached {item_limit} items, stop.")
            break

        time.sleep(sleep_sec)
    return all_rows

# -----------------------------
# 輸出：CSV + JSON
# - 去重：以 url 為主鍵
# - 日期轉為 datetime 後排序（新到舊），再轉回字串
# - JSON 用 default=str 解決 Timestamp 無法序列化
# -----------------------------
def save_outputs(rows, out_csv="carbon_pulse_europe.csv", out_json="carbon_pulse_europe.json"):
    df = pd.DataFrame(rows)

    if not df.empty:
        # 去重
        if "url" in df.columns:
            df.drop_duplicates(subset=["url"], inplace=True)

        # 日期處理與排序（新到舊），並轉成統一字串避免 JSON Timestamp 問題
        if "published_at" in df.columns:
            df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce", utc=True)
            df.sort_values("published_at", ascending=False, inplace=True)
            df["published_at"] = df["published_at"].dt.tz_convert("UTC").dt.strftime("%Y-%m-%d %H:%M:%S").fillna("")

        # 轉空字串，避免 CSV/JSON 出現 NaN
        df = df.fillna("")

    # CSV
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")

    # JSON（雙保險：default=str）
    records = df.to_dict(orient="records")
    Path(out_json).write_text(
        json.dumps(records, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8"
    )

    print(f"Saved: {out_csv} ({len(df)} rows)")
    print(f"Saved: {out_json}")

# -----------------------------
# CLI 入口
# -----------------------------
if __name__ == "__main__":
    rows = crawl_via_rss(
        start_feed=START_FEED,
        max_pages=12,      # 最多抓 12 頁（約 120 則）
        sleep_sec=2.5,     # 每頁之間等 2.5 秒
        item_limit=None    # 例如 200 想提早停就設 200
    )
    save_outputs(rows)
