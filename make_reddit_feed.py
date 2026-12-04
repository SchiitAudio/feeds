#!/usr/bin/env python3
"""
make_reddit_feed.py: builds reddit-feed.tsv from the Schiit Product Master (built 12/4/2026 for Lisa,
same recipe as make_pinterest_feed.py).

Runs in the nightly .github/workflows/x-feed.yml, right after it downloads the Master's published
"Feed out" tab as master-feed.tsv, so Reddit gets the Master's products and wording every night.
Reddit's catalog (Dynamic Product Ads) reads https://schiitaudio.github.io/feeds/reddit-feed.tsv
The ids match the item_id the Reddit pixel (a2_k45agdj5wynf) sends from schiit.com.

Changes from the Master feed (Reddit's catalog rules):
- availability: the Master's real stock status. Only "in stock" / "out of stock" / "preorder" are
  passed through; anything else (e.g. backorder) becomes "out of stock".
  Lisa 12/4: a product held from ads (custom_label_1 = HOLD, Google's "no ads") stays "in stock"
  if it's really in stock; it's kept out of PAID campaigns by filtering on custom_label_1, not by
  hiding it from the catalog. Only pay for ads on in-stock products; free placement is fine.
- the three additional_image_link columns become one, comma-separated.
Everything else is copied as is.

Safety: refuses to write (exit 1, the workflow run fails and GitHub emails the repo owner, and
yesterday's Reddit file stays) if the header is wrong, there are fewer than 50 products,
the product count differs from the Master feed, an id repeats, or a required field is blank.
"""
import sys

SRC, DST = "master-feed.tsv", "reddit-feed.tsv"
REQUIRED = ["id", "title", "description", "link", "image_link", "price", "availability"]


def fail(msg):
    print("REFUSING TO PUBLISH reddit-feed.tsv: " + msg)
    sys.exit(1)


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
    out_header = [header[i] for i in keep] + (["additional_image_link"] if img_cols else [])
    for name in REQUIRED:
        if name not in out_header:
            fail("missing column " + name)
    av = out_header.index("availability")

    out, seen, counts = [], set(), {"in stock": 0, "out of stock": 0}
    for n, r in enumerate(data, start=2):
        r = r + [""] * (len(header) - len(r))
        rec = [r[i] for i in keep]
        if img_cols:
            rec.append(",".join(r[i] for i in img_cols if r[i]))
        a = rec[av].strip().lower().replace("_", " ")
        rec[av] = a if a in ("in stock", "out of stock", "preorder") else "out of stock"
        counts[rec[av]] = counts.get(rec[av], 0) + 1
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
    holds = sum(1 for r in out if r[out_header.index("custom_label_1")].upper() == "HOLD") \
        if "custom_label_1" in out_header else 0
    print(f"reddit-feed.tsv: {len(out)} products ({counts}); {holds} held from paid ads (HOLD)")


if __name__ == "__main__":
    main()
