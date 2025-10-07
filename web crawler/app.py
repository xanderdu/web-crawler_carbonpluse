from flask import Flask, render_template, request
import feedparser
import urllib.parse
from email.utils import parsedate_to_datetime

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def index():
    results = []
    error = None
    keyword = ""
    filter_word = ""
    language = "zh"  # 預設語言

    if request.method == "POST":
        keyword = request.form.get("keyword", "").strip()
        filter_word = request.form.get("filter", "").strip()
        language = request.form.get("language", "zh")

        if not keyword:
            error = "❗請輸入搜尋關鍵字"
        else:
            encoded_keyword = urllib.parse.quote(keyword)

            if language == "en":
                rss_url = f"https://news.google.com/rss/search?q={encoded_keyword}&hl=en&gl=US&ceid=US:en"
            else:
                rss_url = f"https://news.google.com/rss/search?q={encoded_keyword}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"

            try:
                feed = feedparser.parse(rss_url)

                for entry in feed.entries:
                    title = entry.title
                    link = entry.link
                    published = entry.published if "published" in entry else None

                    # 篩選 + 避免無時間的項目
                    if published and (not filter_word or filter_word.lower() in title.lower()):
                        results.append((title, link, published))

                # 依時間新到舊排序
                results.sort(key=lambda x: parsedate_to_datetime(x[2]), reverse=True)

                print(f"✅ 共找到 {len(results)} 筆新聞")
                for title, link, published in results:
                    print("📰", title, "| 🕒", published)

            except Exception as e:
                error = f"⚠️ 發生錯誤：{e}"

    return render_template("index.html",
                           results=results,
                           error=error,
                           keyword=keyword,
                           filter_word=filter_word,
                           language=language)

if __name__ == "__main__":
    app.run(debug=True)
