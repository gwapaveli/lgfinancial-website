#!/usr/bin/env python3
"""Tell Bing (and Yandex, Seznam, Naver) about changed pages through IndexNow. Standard library only.

Bing feeds ChatGPT search and Copilot, so a page sent here can show up there within days
instead of waiting for the next crawl. Google does not use IndexNow; use Search Console for it.

  indexnow.py URL [URL ...]          Send these URLs.
  indexnow.py --changed BASE HEAD    Send the pages whose files changed between two commits
                                     (added, edited or deleted). The GitHub Action uses this.
  indexnow.py --sitemap              Send every URL in site/sitemap.xml.
  --dry-run                          Print the URLs, send nothing.

The key below must match site/<KEY>.txt, which proves to the search engines that we own the site.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
HOST = "lgfinancial.ca"
BASE_URL = f"https://{HOST}"
KEY = "0b1950f69dd170259f8966621cabaa11"
ENDPOINT = "https://api.indexnow.org/indexnow"


def page_url(path):
    """site/foo/index.html -> https://lgfinancial.ca/foo/. Anything that is not a public page -> None."""
    p = Path(path)
    if p.parts[:1] != ("site",) or p.name != "index.html" or "drafts" in p.parts:
        return None
    file = ROOT / p
    # A page that still exists but asks not to be indexed (drafts, the ads page) is left out.
    if file.exists() and re.search(r'<meta name="robots" content="[^"]*noindex', file.read_text(encoding="utf-8")):
        return None
    rel = "/".join(p.parts[1:-1])
    return f"{BASE_URL}/{rel}/" if rel else f"{BASE_URL}/"


def changed_urls(base, head):
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", base, head, "--", "site"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [u for u in (page_url(line) for line in out.splitlines()) if u]


def sitemap_urls():
    return re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text(encoding="utf-8"))


def submit(urls):
    body = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"{BASE_URL}/{KEY}.txt",
        "urlList": urls,
    }).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--changed", nargs=2, metavar=("BASE", "HEAD"))
    ap.add_argument("--sitemap", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if not (SITE / f"{KEY}.txt").exists():
        sys.exit(f"site/{KEY}.txt is missing, so the search engines would reject the key.")

    urls = list(a.urls)
    if a.changed:
        urls += changed_urls(*a.changed)
    if a.sitemap:
        urls += sitemap_urls()
    urls = list(dict.fromkeys(urls))  # drop repeats, keep order
    bad = [u for u in urls if not u.startswith(BASE_URL + "/")]
    if bad:
        sys.exit(f"Only {BASE_URL} URLs can be sent: {bad}")
    if not urls:
        print("No public pages changed. Nothing to send.")
        return

    print("\n".join(urls))
    if a.dry_run:
        print(f"Dry run: {len(urls)} URLs not sent.")
        return
    status, text = submit(urls)
    # 200 = accepted. 202 = accepted, key still being checked (normal the first time).
    print(f"IndexNow answered {status} for {len(urls)} URLs. {text}".strip())
    if status not in (200, 202):
        sys.exit(1)


if __name__ == "__main__":
    main()
