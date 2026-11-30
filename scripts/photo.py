#!/usr/bin/env python3
"""Blog photos for lgfinancial.ca. Standard library only.

  photo.py preview <unsplash-id> [<unsplash-id> ...] --out DIR
      Saves a 600x400 preview of each free Unsplash photo to DIR, so a person or the
      planner can look at it before adding it. Unsplash+ photos are refused.
  photo.py add <slug> <unsplash-id> --stem STEM --alt ALT [--crop entropy|faces|center]
      Downloads the photo in the three sizes the blog uses (1200x800 .jpg, 1600x1067 and
      900x600 .webp) into site/assets/images/ and assigns it to <slug> in docs/blog/photos.json.

<unsplash-id> is the id at the end of an unsplash.com/photos/... address, for example
cdDDWLezAJ0 from https://unsplash.com/photos/2h-media-cdDDWLezAJ0. Only free photos under
the Unsplash License can be used: the public download link must lead to images.unsplash.com.
A photo already used anywhere on the site, or already in photos.json, is refused.

Since November 2026 Unsplash sends both the download link and the photo page to a bot check
(unsplash.com/.within.website), so this script refuses every photo. images.unsplash.com still
serves files, but only the blocked pages say which file belongs to a photo and whether it is
free. Until that changes, blog posts use docs/blog/photo-pool.json (blog.py new --photo).
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
IMAGES = SITE / "assets" / "images"
PHOTOS = ROOT / "docs" / "blog" / "photos.json"
CREDITS = ROOT / "docs" / "content-sources" / "photo-credits.md"
SIZES = (  # suffix, width, height, format, quality
    (".jpg", 1200, 800, "jpg", 80),
    ("-1600.webp", 1600, 1067, "webp", 75),
    ("-900.webp", 900, 600, "webp", 70),
)
CDN = re.compile(r"^https://images\.unsplash\.com/(photo-[0-9a-f]+-[0-9a-f]+)")


def fail(message):
    sys.exit(f"photo.py: {message}")


def photo_id(value):
    value = value.strip().rstrip("/")
    found = re.search(r"([A-Za-z0-9_-]{11})$", value)
    if not found:
        fail(f"not an Unsplash photo id or address: {value}")
    return found.group(1)


def cdn_base(unsplash_id):
    """The images.unsplash.com address behind a free photo's public download link (read with curl)."""
    url = f"https://unsplash.com/photos/{unsplash_id}/download?force=true"
    result = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{redirect_url}", url],
        capture_output=True, text=True, timeout=30,
    )
    code, _, location = result.stdout.partition(" ")
    found = CDN.match(location)
    if code.startswith("30") and found:
        return f"https://images.unsplash.com/{found.group(1)}"
    fail(f"{unsplash_id} is not a free Unsplash photo (download link gave {code} {location[:80]})")


def fetch(url, target):
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if len(data) < 5000:
        fail(f"download too small, something went wrong: {url}")
    target.write_bytes(data)


def sized(base, width, height, fmt, quality, crop):
    query = urllib.parse.urlencode(
        {"w": width, "h": height, "fit": "crop", "crop": crop, "fm": fmt, "q": quality, "auto": ""}
    ).replace("&auto=", "")
    return f"{base}?{query}"


def used_ids():
    text = PHOTOS.read_text(encoding="utf-8") + (CREDITS.read_text(encoding="utf-8") if CREDITS.exists() else "")
    return text


def cmd_preview(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for raw in args.ids:
        unsplash_id = photo_id(raw)
        try:
            base = cdn_base(unsplash_id)
        except SystemExit as error:
            print(error)
            continue
        target = out / f"{unsplash_id}.jpg"
        fetch(sized(base, 600, 400, "jpg", 70, args.crop), target)
        print(f"{unsplash_id} -> {target}  ({base})")


def cmd_add(args):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*-lg-financial", args.stem):
        fail("stem must be lowercase words joined by hyphens and end in -lg-financial")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.slug):
        fail("slug must be lowercase words joined by hyphens")
    photos = json.loads(PHOTOS.read_text(encoding="utf-8"))
    if args.slug in photos:
        fail(f"{args.slug} already has a photo in photos.json")
    unsplash_id = photo_id(args.id)
    base = cdn_base(unsplash_id)
    known = used_ids()
    if unsplash_id in known or base.split("/")[-1] in known:
        fail(f"{unsplash_id} is already used on the site")
    if any(IMAGES.glob(f"{args.stem}*")):
        fail(f"site/assets/images/{args.stem}* already exists")
    for other in SITE.rglob("*.html"):
        if base.split("/")[-1] in other.read_text(encoding="utf-8"):
            fail(f"{unsplash_id} is already used on {other.relative_to(SITE)}")
    for suffix, width, height, fmt, quality in SIZES:
        fetch(sized(base, width, height, fmt, quality, args.crop), IMAGES / f"{args.stem}{suffix}")
    photos[args.slug] = {
        "stem": args.stem,
        "alt": args.alt,
        "source": f"https://unsplash.com/photos/{unsplash_id}",
        "file": base,
    }
    PHOTOS.write_text(json.dumps(photos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"added {args.stem} for {args.slug}")


def parse():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    preview = commands.add_parser("preview")
    preview.add_argument("ids", nargs="+")
    preview.add_argument("--out", required=True)
    preview.add_argument("--crop", default="entropy", choices=["entropy", "faces", "center"])
    preview.set_defaults(run=cmd_preview)
    add = commands.add_parser("add")
    add.add_argument("slug")
    add.add_argument("id")
    add.add_argument("--stem", required=True)
    add.add_argument("--alt", required=True)
    add.add_argument("--crop", default="entropy", choices=["entropy", "faces", "center"])
    add.set_defaults(run=cmd_add)
    return parser.parse_args()


if __name__ == "__main__":
    options = parse()
    options.run(options)
