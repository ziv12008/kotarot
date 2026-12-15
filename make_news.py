"""Every run: one short Hebrew audio file per site (headline, subheadline, reporter) + a page to listen to them."""
import asyncio, datetime, html, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

import edge_tts  # shortcut: free Microsoft Edge voice, unofficial and may break; swap to Google Cloud TTS if it does

# (file name, name read aloud, RSS feed)
SITES = [
    ("ynet", "ynet", "https://www.ynet.co.il/Integration/StoryRss2.xml"),
    ("haaretz", "הארץ", "https://www.haaretz.co.il/srv/htz---all-articles"),
    ("maariv", "מעריב", "https://www.maariv.co.il/Rss/RssChadashot"),
]
VOICE = "he-IL-AvriNeural"
OUT = Path(__file__).with_name("site")
DC = "{http://purl.org/dc/elements/1.1/}creator"


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def top_item(url):
    # shortcut: newest item in the feed, not the homepage's main slot; scrape the homepage if Dad wants the editor's pick
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    item = ET.fromstring(urllib.request.urlopen(req, timeout=20).read()).find("./channel/item")
    title, sub = clean(item.findtext("title")), clean(item.findtext("description"))
    author = clean(item.findtext(DC) or item.findtext("Author"))  # ynet's feed has no reporter
    return title, "" if sub == title else sub[:300], author


def spoken(name, now, title, sub, author):
    parts = [f"{name}, {now.hour}:{now.minute:02d}.", f"{title}.", f"{sub}." if sub else "", f"מאת {author}." if author else ""]
    return " ".join(p for p in parts if p)


async def main():
    t = datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))
    t -= datetime.timedelta(minutes=t.minute % 10, seconds=t.second)  # Dad's rule: at 6:27 say "6:20"
    OUT.mkdir(exist_ok=True)
    rows = []
    for slug, name, url in SITES:
        try:
            title, sub, author = top_item(url)
        except Exception as e:  # one broken site must not kill the others
            print(f"skip {slug}: {e}", file=sys.stderr)
            continue
        await edge_tts.Communicate(spoken(name, t, title, sub, author), VOICE).save(str(OUT / f"{slug}.mp3"))
        rows.append(f"<h2>{html.escape(name)}</h2><p><b>{html.escape(title)}</b><br>{html.escape(sub)}"
                    f"<br><small>{html.escape(author)}</small></p><audio controls src='{slug}.mp3'></audio>")
    if not rows:
        sys.exit("no site worked")
    (OUT / "index.html").write_text(
        "<!doctype html><html dir='rtl' lang='he'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'><title>כותרות</title>"
        "<body style='font-family:system-ui;max-width:600px;margin:auto;padding:16px'>"
        f"<h1>הכותרות נכון ל-{t:%H:%M}</h1>{''.join(rows)}</body></html>", encoding="utf-8")


if __name__ == "__main__":
    assert spoken("הארץ", datetime.datetime(2026, 1, 1, 6, 20), "כ", "", "א") == "הארץ, 6:20. כ. מאת א."
    asyncio.run(main())
