#!/usr/bin/env python3
"""
make_pinterest_feed.py: builds pinterest-feed.tsv from x-feed.tsv (built 12/1/2026 for Lisa).

Runs right after the nightly X feed step in .github/workflows/x-feed.yml, so Pinterest gets
the same products and website wording as X, every night, with nothing to maintain.
Pinterest reads https://schiitaudio.github.io/feeds/pinterest-feed.tsv

Changes from the X feed (Pinterest's rules):
- availability: Pinterest only takes "in stock" / "out of stock" / "preorder".
  custom_label_1 = HOLD (out of stock, same as Google's "no ads") -> "out of stock"; else "in stock".
- the three additional_image_link columns become one, comma-separated.
Everything else is copied as is.

Safety: refuses to write (exit 1, the workflow run fails and GitHub emails the repo owner, and
yesterday's Pinterest file stays) if the header is wrong, there are fewer than 50 products,
the product count differs from the X feed, an id repeats, or a required field is blank.
"""
import sys

SRC, DST = "x-feed.tsv", "pinterest-feed.tsv"
REQUIRED = ["id", "title", "description", "link", "image_link", "price", "availability"]


def fail(msg):
    print("REFUSING TO PUBLISH pinterest-feed.tsv: " + msg)
    sys.exit(1)


def main():
    # Plain tab split, no quote handling: Google's published TSV and X read it the same way.
    with open(SRC, encoding="utf-8") as f:
        rows = [[c.strip() for c in line.rstrip("\r\n").split("\t")] for line in f]
    rows = [r for r in rows if any(r)]
    if not rows or rows[0][0] != "id":
        fail("x-feed.tsv header does not start with id")
    header, data = rows[0], rows[1:]
    img_cols = [i for i, h in enumerate(header) if h == "additional_image_link"]
    keep = [i for i, h in enumerate(header) if h != "additional_image_link"]
    hold_col = header.index("custom_label_1") if "custom_label_1" in header else None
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
        hold = hold_col is not None and r[hold_col].upper() == "HOLD"
        rec[av] = "out of stock" if hold else "in stock"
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
        fail("product count differs from the X feed")

    with open(DST, "w", encoding="utf-8") as f:
        for rec in [out_header] + out:
            f.write("\t".join(c.replace("\t", " ") for c in rec) + "\n")
    print(f"pinterest-feed.tsv: {len(out)} products ({counts['in stock']} in stock, "
          f"{counts['out of stock']} out of stock)")


if __name__ == "__main__":
    main()
