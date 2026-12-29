import json
import os
import subprocess
import sys
import time
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote
from pytrends.request import TrendReq

BOT_TOKEN = os.environ["BOT_TOKEN"]
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
CHAT_ID = os.environ["CHAT_ID"]

TG_DOMAIN = "api." + "telegram.org"
BASE_URL = f"https://{TG_DOMAIN}/bot{BOT_TOKEN}"

# 1. Search Hot Viral YouTube Videos
YT_DOMAIN = "www." + "youtube.com"
yt_queries = ["home loan interest rate hike India", "Noida property flat buying", "PMAY 2.0 subsidy"]
hot_videos = []

print("Fetching YouTube videos...")
for q in yt_queries:
    try:
        cmd = [sys.executable, "-m", "yt_dlp", f"ytsearch3:{q}", "--dump-json", "--no-warnings"]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=45).stdout
        for line in out.strip().splitlines():
            v = json.loads(line)
            views = v.get("view_count") or 0
            if views > 1000:
                hot_videos.append({
                    "title": v.get("title"),
                    "views": views,
                    "channel": v.get("channel") or v.get("uploader"),
                    "url": f"https://{YT_DOMAIN}/watch?v={v.get('id')}"
                })
    except Exception as e:
        print(f"YT error for '{q}': {e}")

hot_videos.sort(key=lambda x: x["views"], reverse=True)
top_yt = hot_videos[:2]

# 2. Fetch Google News
NEWS_DOMAIN = "news." + "google.com"
def fetch_google_news(query, limit=2):
    try:
        q = quote(query)
        url = f"https://{NEWS_DOMAIN}/rss/search?q={q}+when:2d&hl=en-IN&gl=IN&ceid=IN:en"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        root = ET.fromstring(resp.content)
        return [{"title": i.find("title").text, "link": i.find("link").text} for i in root.findall("./channel/item")[:limit]]
    except Exception as e:
        print(f"News error: {e}")
        return []

print("Fetching Google News...")
ncr_news = fetch_google_news('("Noida Authority" OR "Greater Noida" OR "YEIDA" OR "UP RERA" OR "flat registry" OR "homebuyers") -youth -school -software', 2)
loan_news = fetch_google_news('("home loan interest rate" OR "Budget 2027" housing OR "PMAY 2.0" OR "RBI repo rate") India', 2)

# 3. Fetch Live Google Trends
print("Fetching Google Trends...")
pytrends = TrendReq(hl="en-IN", tz=330)
trends = []
for kw in ["home loan India", "PMAY 2.0", "stamp duty India", "UP RERA", "Noida property"]:
    try:
        pytrends.build_payload([kw], cat=0, timeframe="now 7-d", geo="IN")
        rising = pytrends.related_queries().get(kw, {}).get("rising")
        if rising is not None and not rising.empty:
            trends.append(f"{rising.iloc[0]['query']} (+{int(rising.iloc[0]['value'])}%)")
        time.sleep(2)
    except Exception as e:
        print(f"Trends error for '{kw}': {e}")

raw_data = f"Top Viral YT Videos: {top_yt}\nNCR News: {ncr_news}\nLoan News: {loan_news}\nGoogle Trends: {trends}"

# 4. Ask Gemini AI (with 3 retries)
print("Generating AI brief with Gemini...")
prompt = f"""
You are a viral YouTube Shorts & Instagram Reels growth strategist for '@pehlagharguide' (Noida/NCR first-time home buyers, home loans, RERA).
Analyze today's live data:
{raw_data}

Send a crisp, mobile-friendly Telegram brief with these exact 4 sections:
1. 🔥 HOT VIRAL REFERENCE VIDEO: Share the top YouTube video title, channel, view count, and exact URL from the data, plus 1 line on WHY it went viral.
2. 📰 LATEST NEWS & TREND PROOF: Share the single most relevant NCR/Home Loan news headline + its verification link (or top Google Trend).
3. 🎬 YOUR UPGRADED 35-SEC HINGLISH SCRIPT (Original & Better): Write a teleprompter-ready script inspired by that hot topic (never copy word-for-word; make the 3-second rupee-loss/warning hook sharper for Noida/Indian flat buyers, give 3 crisp points, and end with a Pehla Ghar Guide subscribe/follow CTA).
4. 📌 PACKAGING: 1 high-CTR YouTube Shorts Title + 1 Instagram Reel Caption with hashtags.

Keep total length under 2800 characters.
"""

GEM_DOMAIN = "generativelanguage." + "googleapis.com"
gem_url = f"https://{GEM_DOMAIN}/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"

ai_brief = ""
for attempt in range(3):
    try:
        gem_resp = requests.post(gem_url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60).json()
        if "candidates" in gem_resp:
            ai_brief = gem_resp["candidates"][0]["content"]["parts"][0]["text"]
            break
        raise RuntimeError(gem_resp.get("error", {}).get("message", "Unknown Gemini error"))
    except Exception as e:
        print(f"Attempt {attempt + 1} failed: {e}")
        if attempt < 2:
            time.sleep(6)
        else:
            yt_line = f"• {top_yt[0]['title']} ({top_yt[0]['views']} views)\n  🔗 {top_yt[0]['url']}" if top_yt else "• Check home loan / Noida property"
            news_line = f"• {ncr_news[0]['title']}\n  🔗 {ncr_news[0]['link']}" if ncr_news else "• Check RERA / Home Loan news"
            ai_brief = (
                f"📢 PEHLA GHAR GUIDE — DAILY VIRAL RADAR\n\n"
                f"🔥 HOT VIRAL YOUTUBE VIDEO:\n{yt_line}\n\n"
                f"📰 LATEST NCR NEWS:\n{news_line}\n\n"
                f"📈 GOOGLE TRENDS: {trends}\n\n"
                f"⚠️ Note: {e}"
            )

resp = requests.post(
    f"{BASE_URL}/sendMessage",
    json={"chat_id": CHAT_ID, "text": ai_brief[:4000], "disable_web_page_preview": False},
    timeout=15
).json()
print("Telegram Response:", resp)
