"""Write books.json from a public Goodreads shelf (default: "read").

Goodreads publishes every public shelf as an RSS feed, so no API key is needed.
Set GOODREADS_USER_ID to the number in your Goodreads profile URL.
"""
import html, json, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

USER = os.environ.get("GOODREADS_USER_ID", "").strip()
SHELF = os.environ.get("GOODREADS_SHELF", "read").strip() or "read"
MIN_RATING = int(os.environ.get("GOODREADS_MIN_RATING", "3"))  # unrated books are kept
OUT = os.environ.get("OUT", "books.json")

if not USER:
    sys.exit("GOODREADS_USER_ID is not set; nothing to sync.")

def text(item, tag):
    el = item.find(tag)
    return (el.text or "").strip() if el is not None and el.text else ""

def plain(s):  # Goodreads reviews are HTML
    s = re.sub(r"<br\s*/?>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(s)).strip()

books, seen = [], set()
for page in range(1, 30):
    url = f"https://www.goodreads.com/review/list_rss/{USER}?shelf={SHELF}&page={page}"
    req = urllib.request.Request(url, headers={"User-Agent": "simonhorowitz.com book sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        root = ET.fromstring(r.read())
    items = root.findall("./channel/item")
    if not items:
        break
    for it in items:
        bid = text(it, "book_id")
        if not bid or bid in seen:
            continue
        seen.add(bid)
        rating = int(text(it, "user_rating") or 0)
        if rating and rating < MIN_RATING:
            continue
        shelves = [s.strip() for s in text(it, "user_shelves").split(",") if s.strip() and s.strip() not in ("read", "currently-reading", "to-read")]
        book = {
            "id": f"gr-{bid}",
            "label": text(it, "title"),
            "by": text(it, "author_name"),
            "review": plain(text(it, "user_review")),
            "rating": rating,
            "read": text(it, "user_read_at") or text(it, "user_date_added"),
            "url": text(it, "link").split("?")[0],
            "facets": shelves,
        }
        books.append({k: v for k, v in book.items() if v not in ("", 0, [])})

with open(OUT, "w") as f:
    json.dump(books, f, ensure_ascii=False, indent=1)
print(f"Wrote {len(books)} books to {OUT}")
