"""Every run: one short Hebrew MP3 per headline (headline, subheadline, reporter), playlists for the iPhone shortcut, and a page.

site/<slug>/0.mp3        "ynet, 22:20."  (intro, said once per site)
site/<slug>/1..5.mp3     one headline each
site/<slug>.txt          the site's MP3 URLs in order, one per line  -> "read me the whole site"
site/all.txt             every site in order                        -> "full review"
site/<slug>.json         {headline: MP3 URL}                         -> "pick one headline"
"""
import asyncio, datetime, shutil, html, json, os, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

import edge_tts  # shortcut: free Microsoft Edge voice, unofficial and may break; swap to Google Cloud TTS if it does

# (slug, name read aloud, RSS feed)
SITES = [
    ("ynet", "ynet", "https://www.ynet.co.il/Integration/StoryRss2.xml"),
    ("haaretz", "הארץ", "https://www.haaretz.co.il/srv/htz---all-articles"),
    ("maariv", "מעריב", "https://www.maariv.co.il/Rss/RssChadashot"),
    ("n12", "חדשות 12", "https://rcs.mako.co.il/rss/news-israel.xml"),
    # ישראל היום: the feed answers 403 to GitHub servers (checked 2026-12-15)
    ("globes", "גלובס", "https://www.globes.co.il/webservice/rss/rssfeeder.asmx/FeederNode?iID=2"),
]
PER_SITE = 5
VOICE = "he-IL-AvriNeural"
BASE = os.environ.get("BASE_URL", "https://ziv12008.github.io/kotarot/")
OUT = Path(__file__).with_name("site")
DC = "{http://purl.org/dc/elements/1.1/}creator"


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def items(url):
    # shortcut: newest items in the feed, not the homepage's main slots; scrape the homepage if Dad wants the editor's pick
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for item in ET.fromstring(urllib.request.urlopen(req, timeout=20).read()).findall("./channel/item")[:PER_SITE]:
        title, sub = clean(item.findtext("title")), clean(item.findtext("description"))
        author = clean(item.findtext(DC) or item.findtext("Author"))  # ynet's feed has no reporter
        yield title, "" if sub == title else sub[:300], author


def spoken(title, sub, author):
    return " ".join(p for p in [f"{title}.", f"{sub}." if sub else "", f"מאת {author}." if author else ""] if p)


async def build_site(slug, name, url, t):
    d = OUT / slug
    d.mkdir(parents=True, exist_ok=True)
    news = list(items(url))
    jobs = [edge_tts.Communicate(f"{name}, {t.hour}:{t.minute:02d}.", VOICE).save(str(d / "0.mp3"))]
    jobs += [edge_tts.Communicate(spoken(*n), VOICE).save(str(d / f"{i}.mp3")) for i, n in enumerate(news, 1)]
    await asyncio.gather(*jobs)
    urls = [f"{BASE}{slug}/{i}.mp3" for i in range(len(news) + 1)]
    (OUT / f"{slug}.txt").write_text("\n".join(urls), encoding="utf-8")
    (OUT / f"{slug}.json").write_text(json.dumps({n[0]: u for n, u in zip(news, urls[1:])}, ensure_ascii=False), encoding="utf-8")
    rows = "".join(f"<p><b>{html.escape(ti)}</b><br>{html.escape(su)}<br><small>{html.escape(au)}</small><br>"
                   f"<audio controls preload='none' src='{slug}/{i}.mp3'></audio></p>" for i, (ti, su, au) in enumerate(news, 1))
    return urls, f"<h2>{html.escape(name)}</h2>{rows}"


async def main():
    t = datetime.datetime.now(ZoneInfo("Asia/Jerusalem"))
    t -= datetime.timedelta(minutes=t.minute % 10, seconds=t.second)  # Dad's rule: at 6:27 say "6:20"
    all_urls, sections = [], []
    for slug, name, url in SITES:
        try:
            urls, section = await build_site(slug, name, url, t)
        except Exception as e:  # one broken site must not kill the others
            print(f"skip {slug}: {e}", file=sys.stderr)
            continue
        all_urls += urls
        sections.append(section)
    if not sections:
        sys.exit("no site worked")
    shutil.copy(Path(__file__).with_name("setup.html"), OUT / "setup.html")
    (OUT / "all.txt").write_text("\n".join(all_urls), encoding="utf-8")
    (OUT / "index.html").write_text(
        "<!doctype html><html dir='rtl' lang='he'><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'><title>כותרות</title>"
        "<body style='font-family:system-ui;max-width:600px;margin:auto;padding:16px'>"
        f"<h1>הכותרות נכון ל-{t:%H:%M}</h1><p><a href='setup.html'>איך בונים את הקיצור באייפון</a></p>{''.join(sections)}</body></html>", encoding="utf-8")


if __name__ == "__main__":
    assert spoken("כ", "", "א") == "כ. מאת א." and spoken("כ", "מ", "") == "כ. מ."
    asyncio.run(main())
