"""Write books.json from Goodreads.

Two sources, used together when both exist:
  1. goodreads_library_export.csv in the repo (Goodreads: My Books > Import and export > Export library).
     It has reviews, ratings and publishers for every book.
  2. The public RSS feed of a shelf (default "read"), which needs the profile visible to anyone.
Set GOODREADS_USER_ID to the number in your Goodreads profile URL.
"""
import csv, html, json, os, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET

USER = os.environ.get("GOODREADS_USER_ID", "").strip()
SHELF = os.environ.get("GOODREADS_SHELF", "read").strip() or "read"
MIN_RATING = int(os.environ.get("GOODREADS_MIN_RATING", "3"))  # unrated books are kept
OUT = os.environ.get("OUT", "books.json")

CSV = os.environ.get("GOODREADS_CSV", "goodreads_library_export.csv")

def text(item, tag):
    el = item.find(tag)
    return (el.text or "").strip() if el is not None and el.text else ""

def plain(s):  # Goodreads reviews are HTML
    s = re.sub(r"<br\s*/?>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\n{3,}", "\n\n", html.unescape(s)).strip()

books, seen = [], set()

def keep(rating):
    return not rating or rating >= MIN_RATING

if os.path.exists(CSV):
    with open(CSV, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if (row.get("Exclusive Shelf") or "").strip() != SHELF:
                continue
            bid = (row.get("Book Id") or "").strip()
            rating = int(row.get("My Rating") or 0)
            if not bid or bid in seen or not keep(rating):
                continue
            seen.add(bid)
            shelves = [s.strip() for s in (row.get("Bookshelves") or "").split(",") if s.strip() and s.strip() not in ("read", "currently-reading", "to-read")]
            pub = (row.get("Publisher") or "").strip()
            book = {"id": f"gr-{bid}", "label": (row.get("Title") or "").strip(), "by": (row.get("Author") or "").strip(),
                    "review": plain(row.get("My Review") or ""), "rating": rating, "read": (row.get("Date Read") or "").strip(),
                    "url": f"https://www.goodreads.com/book/show/{bid}", "facets": shelves + ([pub.lower()] if pub else [])}
            books.append({k: v for k, v in book.items() if v not in ("", 0, [])})
    print(f"Read {len(books)} books from {CSV}")

for page in range(1, 30) if USER else []:
    url = f"https://www.goodreads.com/review/list_rss/{USER}?shelf={SHELF}" + (f"&page={page}" if page > 1 else "")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (simonhorowitz.com book sync)"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            root = ET.fromstring(r.read())
    except urllib.error.HTTPError as e:
        print(f"::warning::Goodreads feed returned HTTP {e.code} for {url}. Set your profile to be visible to anyone, or add goodreads_library_export.csv to the repo.")
        break
    items = root.findall("./channel/item")
    if not items:
        break
    for it in items:
        bid = text(it, "book_id")
        if not bid or bid in seen:
            continue
        seen.add(bid)
        rating = int(text(it, "user_rating") or 0)
        if not keep(rating):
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

if not books and os.path.exists(OUT) and os.path.getsize(OUT) > 4:
    sys.exit("Got no books this run; keeping the existing books.json.")
with open(OUT, "w") as f:
    json.dump(books, f, ensure_ascii=False, indent=1)
print(f"Wrote {len(books)} books to {OUT}")
