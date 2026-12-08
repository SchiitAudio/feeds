#!/usr/bin/env python3
"""
tag_links.py: adds a platform's tracking (UTM) tag to every product link in a built feed file,
in place (added 12/8/2026 for Lisa). Usage:

    python3 tag_links.py <feed.tsv> <utm_source> <utm_campaign>

e.g. python3 tag_links.py pinterest-feed.tsv pinterest pinterest-catalog
Adds: utm_source=<source>&utm_medium=paid_social&utm_campaign=<campaign>

Why: the Product Master keeps ONE clean link per product; each platform's publish step adds its
own tag so Google Analytics credits the platform instead of counting the visit as "Direct".
(X does the same in make_x_feed.py.)

Rules: only the "link" column changes; every other cell and line ending is copied exactly; links
that already carry utm_source are left alone; "&" if the link already has "?", otherwise "?".
Safety: leaves the file untouched and exits 1 (the workflow flags it, GitHub emails the owner) if
the header has no link column or a link isn't an https://www.schiit.com address. Writes to a temp
file first, then swaps it in, so a half-written feed is never published.
"""
import os
import re
import sys


def fail(msg):
    print("NOT TAGGED (file left as built): " + msg)
    sys.exit(1)


def main(path, source, campaign):
    if not re.fullmatch(r"[a-z0-9_-]+", source) or not re.fullmatch(r"[a-z0-9_-]+", campaign):
        fail("source/campaign must be lowercase letters, digits, - or _")
    tag = "utm_source=%s&utm_medium=paid_social&utm_campaign=%s" % (source, campaign)
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines(keepends=True)
    if not lines:
        fail("empty file")
    header = lines[0].rstrip("\r\n").split("\t")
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
            if "utm_source=" not in link:
                link = link + ("&" if "?" in link else "?") + tag
                changed += 1
            cells[li] = link
        out.append("\t".join(cells) + ending)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.writelines(out)
    os.replace(tmp, path)
    print("%s: %d rows, %d links tagged (%s)" % (path, len(lines) - 1, changed, tag))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        fail("usage: tag_links.py <feed.tsv> <utm_source> <utm_campaign>")
    main(*sys.argv[1:4])
