#!/usr/bin/env python3
"""
make_tiktok_feed.py: builds tiktok-feed.tsv from the Schiit Product Master (built 12/2/2026 for Lisa;
image check made sturdier 12/2; switched from the X feed to the Product Master's "Feed out" tab 12/4/2026).

Runs in the nightly .github/workflows/x-feed.yml (next to the Pinterest step), right after it
downloads the Master's published "Feed out" tab as master-feed.tsv, so TikTok gets the Master's
products and wording every night, with nothing to maintain. TikTok reads https://schiitaudio.github.io/feeds/tiktok-feed.tsv

Changes from the Master feed (TikTok's catalog rules):
- "id" is renamed "sku_id" (TikTok's product ID). It must equal the content_id the TikTok pixel
  sends (the website's item_id), which is the same id the X and Pinterest feeds use.
- availability: the Master's real stock status ("in stock" / "out of stock"; anything else, e.g.
  backorder, becomes "out of stock"). Lisa 12/4: a product held from ads (custom_label_1 = HOLD,
  Google's "no ads") stays "in stock" if it's really in stock; it's kept out of PAID campaigns by
  filtering on custom_label_1, not by hiding it from the catalog.
- the three additional_image_link columns become one, comma-separated.
- image links: TikTok wants image URLs that end in .jpg/.jpeg/.png. Our CloudFront image URLs
  have no extension, so the script checks each image's real type once a night and adds a harmless
  "?tt=.jpg" or "?tt=.png" to the end (CloudFront ignores it and serves the same image).
  An image that isn't JPEG or PNG is dropped from additional_image_link; if a MAIN image isn't,
  the script refuses to publish.
Everything else is copied as is.

Safety: refuses to write (exit 1, the workflow run fails and GitHub emails the repo owner, and
yesterday's TikTok file stays) if the header is wrong, there are fewer than 50 products,
the product count differs from the Master feed, an id repeats, a required field is blank, or a main
image can't be checked or isn't JPEG/PNG.
"""
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

SRC, DST = "master-feed.tsv", "tiktok-feed.tsv"
REQUIRED = ["sku_id", "title", "description", "availability", "condition", "price",
            "link", "image_link", "brand"]
EXT = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png"}


def fail(msg):
    print("REFUSING TO PUBLISH tiktok-feed.tsv: " + msg)
    sys.exit(1)


def image_type(url):
    """Return the image's content type (e.g. image/jpeg), or '' if it can't be read.
    Tries 3 times (HEAD, then a 1-byte GET, then a plain GET), pausing between tries,
    because the image server sometimes refuses a quick burst of requests."""
    last = ""
    for attempt in range(3):
        for method, extra in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"}), ("GET", {})):
            try:
                headers = {"User-Agent": "Mozilla/5.0 (SchiitFeedBuilder/1.1)"}
                headers.update(extra)
                req = urllib.request.Request(url, method=method, headers=headers)
                with urllib.request.urlopen(req, timeout=30) as resp:
                    ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                    if ctype:
                        return ctype
            except Exception as e:  # noqa: BLE001
                last = f"{method}: {e}"
        time.sleep(2 * (attempt + 1))
    print(f"  could not read image {url} ({last})")
    return ""


def with_ext(url, ctype):
    ext = EXT.get(ctype)
    if not ext:
        return ""
    if url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
        return url
    return url + ("&" if "?" in url else "?") + "tt=" + ext


def main():
    # Plain tab split, no quote handling: Google's published TSV and X read it the same way.
    with open(SRC, encoding="utf-8") as f:
        rows = [[c.strip() for c in line.rstrip("\r\n").split("\t")] for line in f]
    rows = [r for r in rows if any(r)]
    if not rows or rows[0][0] != "id":
        fail(SRC + " header does not start with id")
    header, data = rows[0], rows[1:]
    img_cols = [i for i, h in enumerate(header) if h == "additional_image_link"]
    keep = [i for i, h in enumerate(header) if h != "additional_image_link"]
    out_header = ["sku_id" if header[i] == "id" else header[i] for i in keep]
    out_header += ["additional_image_link"] if img_cols else []
    for name in REQUIRED:
        if name not in out_header:
            fail("missing column " + name)
    av = out_header.index("availability")
    im = out_header.index("image_link")

    # Every image URL in the feed, checked once (in parallel).
    urls = set()
    for r in data:
        r = r + [""] * (len(header) - len(r))
        urls.add(r[header.index("image_link")])
        urls.update(r[i] for i in img_cols if r[i])
    urls.discard("")
    with ThreadPoolExecutor(max_workers=4) as pool:
        types = dict(zip(sorted(urls), pool.map(image_type, sorted(urls))))

    out, seen, counts, dropped = [], set(), {"in stock": 0, "out of stock": 0}, 0
    for n, r in enumerate(data, start=2):
        r = r + [""] * (len(header) - len(r))
        rec = [r[i] for i in keep]
        extra = []
        for i in img_cols:
            if r[i]:
                u = with_ext(r[i], types.get(r[i], ""))
                if u:
                    extra.append(u)
                else:
                    dropped += 1
        if img_cols:
            rec.append(",".join(extra))
        main_img = rec[im]
        rec[im] = with_ext(main_img, types.get(main_img, ""))
        if main_img and not rec[im]:
            fail(f"row {n} ({r[0]}) main image is not JPEG/PNG or can't be read "
                 f"(type '{types.get(main_img, '')}')")
        a = rec[av].strip().lower().replace("_", " ")
        rec[av] = a if a in ("in stock", "out of stock") else "out of stock"
        counts[rec[av]] += 1
        for name in REQUIRED:
            if not rec[out_header.index(name)]:
                fail(f"row {n} ({r[0]}) has a blank {name}")
        if rec[0] in seen:
            fail(f"id {rec[0]} appears twice")
        seen.add(rec[0])
        out.append(rec)

    if len(out) < 50:
        fail(f"only {len(out)} products")
    if len(out) != len(data):
        fail("product count differs from the Master feed")

    with open(DST, "w", encoding="utf-8") as f:
        for rec in [out_header] + out:
            f.write("\t".join(c.replace("\t", " ") for c in rec) + "\n")
    print(f"tiktok-feed.tsv: {len(out)} products ({counts['in stock']} in stock, "
          f"{counts['out of stock']} out of stock); {len(urls)} images checked, "
          f"{dropped} extra images dropped (not JPEG/PNG)")


if __name__ == "__main__":
    main()
