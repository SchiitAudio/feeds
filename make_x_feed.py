#!/usr/bin/env python3
"""
make_x_feed.py: turns the downloaded XProductFeed sheet (new.tsv) into x-feed.tsv for X's catalog,
adding X's tracking tag to every product link (added 12/8/2026 for Lisa).

Why: the sheet and the Product Master keep ONE clean link per product. Each platform's publish
step adds its own tag, so Google Analytics can tell which platform sent the visitor. Without it,
X catalog-ad clicks showed up in GA4 as "Direct".

Tag added to each link:  utm_source=twitter&utm_medium=paid_social&utm_campaign=x-catalog
("twitter" is a source GA4 already files under Paid Social.)

Rules:
- Only the "link" column changes. Every other cell and every line ending is copied exactly.
- Links that already carry utm_source are left alone (no double tags).
- Uses "&" if the link already has a "?", otherwise "?".
Safety: refuses to write (exit 1, so the workflow keeps yesterday's x-feed.tsv) if the header
doesn't start with id, there is no link column, or a link isn't an https://www.schiit.com address.
"""
import sys

TAG = "utm_source=twitter&utm_medium=paid_social&utm_campaign=x-catalog"


def fail(msg):
    print("REFUSING TO PUBLISH x-feed.tsv: " + msg)
    sys.exit(1)


def tag(link):
    if not link or "utm_source=" in link:
        return link
    return link + ("&" if "?" in link else "?") + TAG


def main(src="new.tsv", dst="x-feed.tsv"):
    with open(src, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines(keepends=True)
    if not lines:
        fail("empty file")
    header = lines[0].rstrip("\r\n").split("\t")
    if header[0].strip() != "id":
        fail("header does not start with id")
    if "link" not in header:
        fail("no link column")
    li = header.index("link")
    out, changed = [lines[0]], 0
    for n, line in enumerate(lines[1:], start=2):
        body = line.rstrip("\r\n")
        ending = line[len(body):]
        cells = body.split("\t")
        if len(cells) > li and cells[li].strip():
            link = cells[li].strip()
            if not link.startswith("https://www.schiit.com/"):
                fail("row %d link is not a schiit.com address: %s" % (n, link))
            new = tag(link)
            if new != link:
                changed += 1
            cells[li] = new
        out.append("\t".join(cells) + ending)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.writelines(out)
    print("x-feed.tsv: %d rows, %d links tagged" % (len(lines) - 1, changed))


if __name__ == "__main__":
    main(*sys.argv[1:3])
