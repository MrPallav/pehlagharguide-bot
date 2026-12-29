name: Pehla Ghar Guide Daily Brief

on:
  schedule:
    # 02:30 UTC = 8:00 AM IST | 11:30 UTC = 5:00 PM IST
    - cron: '30 2,11 * * *'
  workflow_dispatch:

jobs:
  send-brief:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install requests pytrends yt-dlp
      - env:
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          CHAT_ID: ${{ secrets.CHAT_ID }}
        run: python daily_phone_brief.py
