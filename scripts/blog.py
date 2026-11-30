#!/usr/bin/env python3
"""Blog queue for lgfinancial.ca. Standard library only.

  blog.py new <slug> --title T --seo-title S --description D --category C --summary X [--photo STEM]
      Creates site/drafts/<slug>/index.html with the current site header, footer,
      schema and enquiry form. The writer then replaces every TODO. Refuses while
      3 or more drafts are waiting for Goran. --photo picks a photo from
      docs/blog/photo-pool.json when the topic has none in docs/blog/photos.json.
  blog.py check <file>
      Fails on anything that must not reach Goran or the public.
  blog.py status
      Lists drafts waiting for Goran, approved drafts waiting to publish, the newest
      live posts and how often each pool photo is used.
  blog.py publish <slug> [--date YYYY-MM-DD]
      Publishes one draft that is listed in docs/blog/APPROVED.md: moves it to
      site/insights/, puts Goran's example in the "From Goran" box (or removes the box
      if he gave none), removes noindex, stamps the date, and updates the article list,
      the sitemap and APPROVED.md. Refuses a post that fails check.
  blog.py publish-next [--date YYYY-MM-DD]
      Publishes the first approved draft in APPROVED.md, if there is one.

How a post goes live: the routine writes a draft, pushes it to main and sends Goran the
preview link (https://lgfinancial.ca/drafts/<slug>/, noindex). Goran reads it. Once he
says yes, a person adds the slug to docs/blog/APPROVED.md. Only then can publish move it
to /insights/. Check is still the gate for what Goran is asked to read.
"""
import argparse
import datetime as dt
import html as html_lib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DRAFTS = SITE / "drafts"
INSIGHTS = SITE / "insights"
SITEMAP = SITE / "sitemap.xml"
BASE_POST = INSIGHTS / "retained-earnings-options" / "index.html"
BASE_URL = "https://lgfinancial.ca"

# Category -> (form name, page the enquiry form is copied from).
# The site covers only extra money in a corporation and the 3 plans for it, so every category
# uses the same form. There is no group benefits, investing or general planning category.
TAX = ("tax-planning-lead", "insured-retirement-program")
CATEGORIES = {
    "Corporate Tax": TAX,
    "Business Owner Planning": TAX,
    "Retirement": TAX,
    "Critical Illness": TAX,
}
# Each topic's photo, chosen by a person. Check fails a post whose photo appears on any other page,
# unless the photo is in the pool: a short list of photos already on the site that suit any post.
# The pool exists because Unsplash now sends scripts to a bot check, so new photos cannot be fetched.
PHOTOS = ROOT / "docs" / "blog" / "photos.json"
POOL = ROOT / "docs" / "blog" / "photo-pool.json"
IMAGES = SITE / "assets" / "images"
# A draft goes live only after its slug is listed under "## Waiting to publish" here.
APPROVED = ROOT / "docs" / "blog" / "APPROVED.md"
MAX_WAITING = 3  # no new draft while this many wait for Goran
# The box for Goran's own example. A draft holds one question for him; publish swaps in his words or drops the box.
GORAN_BOX = re.compile(r'\s*<div class="callout from-goran">.*?</div>', re.S)
GORAN_ASK = re.compile(r'<p class="from-goran__ask">(.*?)</p>', re.S)
# A client story may only come from Goran, inside the From Goran box.
CLIENT_STORY = re.compile(
    r"\b(?:one of (?:my|our) clients|a client of (?:mine|ours)|(?:my|our) clients? (?:named|called)|"
    r"I (?:once )?(?:had|helped|worked with|met) a client|we (?:once )?(?:had|helped|worked with) a client)\b",
    re.I,
)
PHOTO_FILES = (".jpg", "-1600.webp", "-900.webp")
DISCLAIMER = (
    "This information is general in nature and is not tax, legal, accounting, insurance or "
    "investment advice. It is based on current Canadian tax legislation, which can change. "
    "Any strategy should be designed and reviewed with your accountant and legal advisors "
    "based on your circumstances. Tax rates are approximate and reflect current Ontario and "
    "federal rules."
)
PRIMARY_SOURCES = (
    "canada.ca", "ontario.ca", "justice.gc.ca", "fsrao.ca", "fin.gc.ca", "budget.gc.ca",
    "clhia.ca", "olhi.ca", "canlii.org",
)
# Who wrote the post. Only facts with a source: the years come from Goran's LinkedIn experience
# (in the insurance business since August 2004, LG Financial Group since August 2008). The user confirmed on
# 2026-11-27 that Goran holds the CFP certification (FP Canada), so "Financial Advisor" and "Financial Planner"
# are both allowed. Write the mark as "CFP®" after his name; do not use "CFP" as a noun ("a CFP® professional").
LINKEDIN = "https://www.linkedin.com/in/goranlacic/"
AUTHOR = {
    "@type": "Person",
    "@id": f"{BASE_URL}/about-us/#goran",
    "name": "Goran Lacic",
    "url": f"{BASE_URL}/about-us/",
    "honorificSuffix": "CFP",
    "jobTitle": "Financial Advisor and CEO",
    "hasCredential": {
        "@type": "EducationalOccupationalCredential",
        "credentialCategory": "certification",
        "name": "CFP certification (CERTIFIED FINANCIAL PLANNER)",
        "recognizedBy": {"@type": "Organization", "name": "FP Canada", "url": "https://www.fpcanada.ca/"},
    },
    "worksFor": {"@id": f"{BASE_URL}/#insuranceagency"},
    "sameAs": [LINKEDIN],
}
BYLINE = ('<span>By <a href="/about-us/#goran">Goran Lacic</a>, CFP&reg;, Financial Advisor and CEO, LG Financial Group</span>'
          "<span>In the insurance business since 2004</span>")
MIN_WORDS, MAX_WORDS = 900, 1600
MAX_TITLE, MAX_DESCRIPTION = 62, 155
MAX_PARAGRAPH_WORDS = 70

# Each entry: (pattern, why it fails). Matched against the visible article text.
BANNED = [
    (r"[–—]", "em or en dash: the site does not use them"),
    (r"\brisk[- ]free\b|\bno risk\b", "promises no risk"),
    (r"\bguaranteed (?:return|savings?|growth|income for|result)", "promises an outcome"),
    (r"#1\b|\bnumber one\b|\bthe best\b(?! (?:way|time|option|mix|fit))", "superlative claim"),
    (r"\b(?:lowest|cheapest)\b", "superlative price claim"),
    (r"\b(?:beat|outperform)\w* the market\b", "investment performance claim"),
    (r"\bwill (?:save|reduce your tax|cut your tax)\b", "states a saving as certain"),
    (r"\byou should (?:buy|sell|invest|switch|cancel|replace|cash)\b", "personal advice"),
    (r"\b(?:infinite banking|be your own bank)\b", "sells insurance as an investment"),
    (r"\bas an AI\b|\bin conclusion\b|\bin today's\b|\bdelve\b", "generated-sounding wording"),
]
# Phrases that a main page owns. A post with one of these in its title or h1 would compete
# with that page in search, so the post must answer a narrower question and link to it instead.
OWNED_PHRASES = [
    (r"\bcorporate tax (?:planning|savings?|strateg\w*)\b", "the homepage"),
    (r"\btax (?:planning|savings?) (?:strateg\w*|for (?:corporations?|companies|firms|business(?:es| owners)?))\b",
     "the homepage"),
    (r"\b(?:reduce|lower|minimi[sz]e|cut) (?:your )?corporat\w* tax", "the homepage"),
    (r"\b(?:burlington|oakville|mississauga|milton|hamilton)\b", "the homepage"),
    (r"\b(?:ontario )?corporate (?:income )?tax rates?\b", "the homepage"),
    (r"\bis critical illness insurance worth it\b|\bwhat does critical illness insurance cover\b", "the critical illness insurance page"),
    (r"\bwhat is an? (?:individual pension plan|ipp)\b", "the Individual Pension Plan page"),
    (r"\binsured retirement (?:program|plan)\b|\bIRP\b", "the Corporate Insured Retirement Program page"),
    (r"\bsplit[- ]dollar\b|\bshared[- ](?:ownership|interest)\b", "the critical illness insurance page"),
    (r"\bcritical illness(?: insurance)? for (?:business owners|businesses|corporations)\b|\bcorporate(?:ly)?[- ](?:owned|funded) critical illness\b",
     "the critical illness insurance page"),
    (r"\bindividual pension plans? (?:for|in) \w+", "the Individual Pension Plan page"),
    (r"\bcritical illness (?:insurance |cover(?:age)? )?for (?:doctors|physicians)\b",
     "the critical illness insurance for doctors page"),
]
# The firm sells segregated funds and annuities only.
SELLS_SECURITIES = re.compile(
    r"\b(?:we|our team|LG Financial(?: Group)?)\b[^.]{0,60}\b(?:sell|offer|recommend|manage|provide)s?\b"
    r"[^.]{0,50}\b(?:stocks?|ETFs?|mutual funds?|bonds?|GICs?|managed portfolios?)\b",
    re.I,
)


def fail(message):
    sys.exit(f"blog.py: {message}")


def long_date(day):
    return f"{day:%B} {day.day}, {day.year}"


def read_meta(text):
    found = re.search(r"<!-- post (\{.*?\}) -->", text, re.S)
    return json.loads(found.group(1)) if found else None


def section(text, pattern):
    found = re.search(pattern, text, re.S)
    return found.group(0) if found else ""


def visible_text(fragment):
    fragment = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<!--.*?-->", " ", fragment, flags=re.S)
    return html_lib.unescape(re.sub(r"<[^>]+>", " ", fragment))


def enquiry_form(category, interest):
    form_name, source = CATEGORIES[category]
    page = (SITE / source / "index.html").read_text(encoding="utf-8")
    form = section(page, r'<section class="cta-band enquiry" id="enquiry">.*?</section>')
    if not form:
        fail(f"no enquiry form found on /{source}/")
    form = re.sub(r'(name="interest" value=")[^"]*', lambda m: m.group(1) + interest, form)
    form = re.sub(r"<h2>.*?</h2>", "<h2>TODO closing question for this post</h2>", form, count=1, flags=re.S)
    form = re.sub(
        r"(</h2>\s*<p>).*?(</p>)", r"\1TODO one sentence on what a short call covers\2", form, count=1, flags=re.S
    )
    if f'value="{form_name}"' not in form:
        fail(f"/{source}/ does not use the {form_name} form")
    return form


def schema(args, url, image, today):
    graph = [
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{BASE_URL}/insights/"},
                {"@type": "ListItem", "position": 3, "name": args.title, "item": url},
            ],
        },
        {
            "@type": "Article",
            "@id": f"{url}#article",
            "headline": args.title,
            "description": args.description,
            "image": image,
            "datePublished": today,
            "dateModified": today,
            "author": AUTHOR,
            "publisher": {"@id": f"{BASE_URL}/#insuranceagency"},
            "mainEntityOfPage": url,
            "inLanguage": "en-CA",
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)


def pool():
    return json.loads(POOL.read_text(encoding="utf-8")) if POOL.exists() else {}


def pages_using(stem, skip=None):
    used = re.compile(rf"/assets/images/{re.escape(stem)}(?:-\d+)?\.(?:jpg|webp)")
    return [other for other in sorted(SITE.rglob("*.html"))
            if (skip is None or other.resolve() != skip.resolve()) and used.search(other.read_text(encoding="utf-8"))]


def photo_for(slug, stem=None):
    if stem:
        if stem not in pool():
            fail(f"{stem} is not in docs/blog/photo-pool.json")
        photo = {"stem": stem, "alt": pool()[stem]}
    else:
        photo = json.loads(PHOTOS.read_text(encoding="utf-8")).get(slug)
        if not photo:
            fail(f"no photo is assigned to {slug} in docs/blog/photos.json: pick one from docs/blog/photo-pool.json with --photo STEM")
        others = pages_using(photo["stem"])
        if others and photo["stem"] not in pool():
            fail(f"the photo assigned to {slug} is already used on {others[0].relative_to(SITE)}: "
                 "pick one from docs/blog/photo-pool.json with --photo STEM")
    for suffix in PHOTO_FILES:
        if not (IMAGES / f"{photo['stem']}{suffix}").is_file():
            fail(f"photo file missing: site/assets/images/{photo['stem']}{suffix}")
    return photo


def photo_html(photo):
    stem, alt = photo["stem"], html_lib.escape(photo["alt"], quote=True)
    return (
        '<figure class="post-photo">\n'
        f'            <img src="/assets/images/{stem}-1600.webp" srcset="/assets/images/{stem}-900.webp 900w, '
        f'/assets/images/{stem}-1600.webp 1600w" sizes="(min-width: 800px) 720px, 100vw" alt="{alt}" '
        'width="1600" height="1067" fetchpriority="high" decoding="async">\n'
        "          </figure>"
    )


def photo_errors(path, text, prose):
    found = re.search(r'<figure class="post-photo">\s*<img src="/assets/images/([a-z0-9-]+)-1600\.webp"', prose)
    if not found:
        return ['the post photo is missing: keep the <figure class="post-photo"> that blog.py new added, above Key points']
    stem = found.group(1)
    errors = [f"photo file missing: site/assets/images/{stem}{suffix}"
              for suffix in PHOTO_FILES if not (IMAGES / f"{stem}{suffix}").is_file()]
    if f'<meta property="og:image" content="{BASE_URL}/assets/images/{stem}.jpg"' not in text:
        errors.append("og:image must be the post photo's .jpg")
    if stem not in pool():
        for other in pages_using(stem, skip=path):
            errors.append(f"the photo {stem} is already used on {other.relative_to(SITE)}: "
                          "use a photo of its own or one from docs/blog/photo-pool.json")
    return errors


def main_html(args, today_long, form, photo):
    title = html_lib.escape(args.title, quote=False)
    card = """          <a class="card" href="/TODO-existing-page/">
            <h3 class="card__title">TODO page name</h3>
            <p class="card__body">TODO one line on why it relates.</p>
            <span class="card__link">Read the guide</span>
          </a>"""
    return f"""<main id="main">
<section class="page-intro">
      <div class="container">
        <nav class="breadcrumbs" aria-label="Breadcrumb">
            <a href="/">Home</a><span class="sep">/</span><a href="/insights/">Blog</a><span class="sep">/</span><span aria-current="page">{title}</span>
          </nav>
        <span class="eyebrow">Blog &middot; {html_lib.escape(args.category)}</span>
        <h1>{title}</h1>
        <p class="lead">TODO one or two sentences that answer the reader's question directly.</p>
        <p class="byline">{BYLINE}<span>Updated {today_long}</span></p>
      </div>
    </section>

    <section class="section">
      <div class="container container--narrow">
        <div class="prose">
          {photo_html(photo)}

          <div class="callout key-points">
            <span class="callout__title">Key points</span>
            <ul>
              <li>TODO one short sentence with the key figure or rule.</li>
              <li>TODO second point.</li>
              <li>TODO third point.</li>
            </ul>
          </div>

          <p>TODO article body. Use h2 for each question the reader asks.</p>

          <div class="callout from-goran">
            <span class="callout__title">From Goran</span>
            <p class="from-goran__ask">TODO one short question asking Goran for a real example from his own clients on this topic, that he can answer in 2 or 3 sentences.</p>
          </div>

          <h2>Sources</h2>
          <ul>
            <li><a href="https://TODO">TODO source name</a></li>
          </ul>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section-head">
          <span class="eyebrow">Related Guides</span>
          <h2>TODO heading for the related guides</h2>
        </div>
        <div class="cards cards--3">
{card}
{card}
{card}
        </div>
      </div>
    </section>

    <section class="disclaimer">
      <div class="container">
        <p>{DISCLAIMER}</p>
      </div>
    </section>

    {form}
  </main>"""


def cmd_new(args):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.slug):
        fail("slug must be lowercase words joined by hyphens")
    if args.category not in CATEGORIES:
        fail(f"category must be one of: {', '.join(CATEGORIES)}")
    target = DRAFTS / args.slug / "index.html"
    if target.exists() or (INSIGHTS / args.slug).exists():
        fail(f"{args.slug} already exists")
    waiting = waiting_for_goran()
    if len(waiting) >= MAX_WAITING:
        fail(f"{len(waiting)} drafts are already waiting for Goran ({', '.join(slug for _d, slug, _p in waiting)}), "
             f"so no new draft until he has read them")

    today = dt.date.today()
    url = f"{BASE_URL}/insights/{args.slug}/"
    photo = photo_for(args.slug, args.photo)
    image = f"{BASE_URL}/assets/images/{photo['stem']}.jpg"
    seo_title = args.seo_title.removesuffix(" | LG Financial Group")
    title_tag = html_lib.escape(f"{seo_title} | LG Financial Group", quote=True)
    description = html_lib.escape(args.description, quote=True)
    page = BASE_POST.read_text(encoding="utf-8")

    page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{title_tag}</title>", page, flags=re.S)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        page = re.sub(rf'(<meta {attr} content=")[^"]*', lambda m: m.group(1) + description, page)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        page = re.sub(rf'(<meta {attr} content=")[^"]*', lambda m: m.group(1) + title_tag, page)
    for attr in ('property="og:image"', 'name="twitter:image"'):
        page = re.sub(rf'(<meta {attr} content=")[^"]*', lambda m: m.group(1) + image, page)
    page = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + url, page)
    page = re.sub(r'(<meta property="og:url" content=")[^"]*', lambda m: m.group(1) + url, page)
    page = re.sub(
        r'<script type="application/ld\+json">.*?</script>',
        lambda m: '<script type="application/ld+json">\n' + schema(args, url, image, today.isoformat()) + "\n  </script>",
        page, count=1, flags=re.S,
    )
    form = enquiry_form(args.category, html_lib.escape(args.category, quote=True))
    page = re.sub(r"<main id=\"main\">.*?</main>", lambda m: main_html(args, long_date(today), form, photo), page, count=1, flags=re.S)

    meta = {"category": args.category, "summary": args.summary, "drafted": today.isoformat()}
    head_note = f'  <!-- post {json.dumps(meta, ensure_ascii=False)} -->\n  <meta name="robots" content="noindex">\n'
    page = page.replace("</head>", head_note + "</head>", 1)

    target.parent.mkdir(parents=True)
    target.write_text(page, encoding="utf-8")
    print(target.relative_to(ROOT))


def post_errors(path, text=None, is_draft=None):
    """Problems with the post at path. publish passes the text it is about to make live, with is_draft False."""
    errors = []
    text = path.read_text(encoding="utf-8") if text is None else text
    is_draft = DRAFTS in path.parents if is_draft is None else is_draft
    main = section(text, r"<main\b.*?</main>")
    # Up to the end of the section, because tables sit in their own div inside the article.
    prose = section(main, r'<div class="prose">.*?</section>')
    # The question for Goran is not part of the article, so it does not count toward its length.
    words = visible_text(GORAN_ASK.sub(" ", prose))
    all_text = visible_text(main)
    slug = path.parent.name

    box = GORAN_BOX.search(prose)
    ask = GORAN_ASK.search(box.group(0)) if box else None
    if is_draft:
        if not box or not ask:
            errors.append('keep the "From Goran" box from the template, with its question for Goran')
        elif not visible_text(ask.group(1)).strip().endswith("?"):
            errors.append("the From Goran box needs one short question for Goran, ending in a question mark")
    elif ask:
        errors.append("the From Goran box still holds the question: publish fills it with Goran's words or removes it")
    story = CLIENT_STORY.search(visible_text(GORAN_BOX.sub(" ", main)))
    if story:
        errors.append(f"client stories come only from Goran, in the From Goran box: '{story.group(0)}'")
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        if "reviewedBy" in block:
            errors.append("no reviewedBy in the schema: the byline names Goran as the author")

    if "TODO" in text:
        errors.append("TODO text is left in the page")
    if len(re.findall(r"<h1\b", main)) != 1:
        errors.append("needs exactly one h1")

    title = html_lib.unescape(section(text, r"<title>.*?</title>")[7:-8])
    description = re.search(r'<meta name="description" content="([^"]*)"', text)
    if len(title) > MAX_TITLE or not title.endswith("| LG Financial Group"):
        errors.append(f"title must end in '| LG Financial Group' and be {MAX_TITLE} characters or less (now {len(title)})")
    if not description or len(html_lib.unescape(description.group(1))) > MAX_DESCRIPTION:
        errors.append(f"description must be {MAX_DESCRIPTION} characters or less")
    h1 = " ".join(visible_text(section(main, r"<h1\b.*?</h1>")).split())
    for pattern, owner in OWNED_PHRASES:
        for label, value in (("title", title), ("h1", h1)):
            hit = re.search(pattern, value, re.I)
            if hit:
                errors.append(f"the {label} uses '{hit.group(0)}', which belongs to {owner}: "
                              "answer a narrower question and link to that page instead")
    if f'href="{BASE_URL}/insights/{slug}/"' not in text:
        errors.append("canonical must point at the final /insights/ address")

    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try:
            json.loads(block)
        except ValueError as error:
            errors.append(f"schema does not parse: {error}")

    count = len(words.split())
    if not MIN_WORDS <= count <= MAX_WORDS:
        errors.append(f"article is {count} words, needs {MIN_WORDS} to {MAX_WORDS}")
    if DISCLAIMER not in html_lib.unescape(main):
        errors.append("the standard disclaimer is missing or changed")
    if 'class="byline"' not in main:
        errors.append("the byline is missing")
    if "data-lead-form" not in main:
        errors.append("the enquiry form is missing")
    errors.extend(photo_errors(path, text, prose))
    if 'class="callout key-points"' not in prose:
        errors.append('open the article with the Key points box (<div class="callout key-points">) from the template')
    else:
        points = re.findall(r"<li\b", section(prose, r'<div class="callout key-points">.*?</div>'))
        if not 3 <= len(points) <= 5:
            errors.append(f"the Key points box needs 3 to 5 bullets (now {len(points)})")
    body = prose[:prose.rfind(">Sources<")] if ">Sources<" in prose else prose
    for paragraph in re.findall(r"<p\b[^>]*>(.*?)</p>", body, re.S):
        length = len(visible_text(paragraph).split())
        if length > MAX_PARAGRAPH_WORDS:
            errors.append(f"a paragraph has {length} words; keep each under {MAX_PARAGRAPH_WORDS} by splitting it or using a list: "
                          f"'{' '.join(visible_text(paragraph).split()[:8])}...'")
    if "<table" in prose and prose.count("<table") != prose.count('<div class="matrix-wrap">'):
        errors.append('wrap each table in <div class="matrix-wrap"> so it scrolls on phones')

    sources = re.findall(r'href="(https://[^"]+)"', prose[prose.rfind(">Sources<"):] if ">Sources<" in prose else "")
    primary = [url for url in sources if any(domain in url.split("/")[2] for domain in PRIMARY_SOURCES)]
    if len(primary) < 2:
        errors.append("the Sources list needs at least 2 government or regulator links")

    # A redirect wins over a real page on Vercel, so a clashing slug would never be reachable.
    redirects = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8")).get("redirects", [])
    if any(rule["source"].rstrip("/") == f"/insights/{slug}" for rule in redirects):
        errors.append("a redirect in vercel.json would hide this post")

    internal = set(re.findall(r'href="(/[^"#?]*)', main))
    service_links = [link for link in re.findall(r'href="(/[^"#?]*)', prose) if not link.startswith("/insights/")]
    if len(service_links) < 2:
        errors.append("link to at least 2 service pages in the article text")
    for link in sorted(internal):
        if link.startswith("/api/"):
            continue
        if link.startswith("/drafts/"):
            errors.append(f"links to an unpublished draft: {link}")
            continue
        target = SITE / link.lstrip("/")
        if not (target / "index.html").exists() and not target.is_file():
            errors.append(f"broken internal link: {link}")

    for pattern, why in BANNED:
        hit = re.search(pattern, all_text, re.I)
        if hit:
            errors.append(f"{why}: '{hit.group(0)}'")
    for hit in SELLS_SECURITIES.finditer(all_text):
        if not re.search(r"\bnot\b|n't\b", hit.group(0), re.I):
            errors.append(f"implies the firm sells securities: '{hit.group(0)}'")

    if is_draft:
        if 'name="robots" content="noindex"' not in text:
            errors.append("a draft must keep its noindex tag")
        if not read_meta(text):
            errors.append("the post note in the head is missing")
    return errors


def cmd_check(args):
    path = Path(args.file).resolve()
    if not path.is_file():
        fail(f"no such file: {args.file}")
    errors = post_errors(path)
    if errors:
        print(f"{path.parent.name}: {len(errors)} problem(s)")
        for error in errors:
            print(f"  - {error}")
        sys.exit(1)
    print(f"{path.parent.name}: passed")


def queued():
    posts = []
    for path in DRAFTS.glob("*/index.html"):
        meta = read_meta(path.read_text(encoding="utf-8")) or {}
        posts.append((meta.get("drafted", "9999"), path.parent.name, path))
    return sorted(posts)


WAITING_HEAD, PUBLISHED_HEAD = "## Waiting to publish", "## Published"


def approved_text():
    if not APPROVED.is_file():
        fail("docs/blog/APPROVED.md is missing")
    return APPROVED.read_text(encoding="utf-8")


def approved():
    """Approved drafts not yet published, in file order: (slug, Goran's paragraphs, the raw block)."""
    text = approved_text()
    start = text.find(WAITING_HEAD)
    if start < 0:
        fail(f"docs/blog/APPROVED.md has no '{WAITING_HEAD}' heading")
    start += len(WAITING_HEAD)
    end = text.find("\n## ", start)
    entries = []
    for block in re.split(r"(?m)^(?=### )", text[start:] if end < 0 else text[start:end]):
        if not block.startswith("### "):
            continue
        heading, _, rest = block.partition("\n")
        found = re.search(r"[a-z0-9]+(?:-[a-z0-9]+)*", heading[4:])
        if not found:
            continue
        quote = "\n".join(line[1:].strip() for line in rest.splitlines() if line.startswith(">"))
        paragraphs = [" ".join(part.split()) for part in quote.split("\n\n") if part.strip()]
        entries.append((found.group(0), paragraphs, block))
    return entries


def waiting_for_goran():
    done = {slug for slug, _paragraphs, _block in approved()}
    return [draft for draft in queued() if draft[1] not in done]


def mark_published(slug, block, day):
    text = approved_text().replace(block, "", 1)
    heading, _, rest = block.partition("\n")
    record = f"{heading}\nPublished {day.isoformat()}: {BASE_URL}/insights/{slug}/\n"
    if rest.strip():
        record += rest.strip() + "\n"
    if PUBLISHED_HEAD not in text:
        text = text.rstrip() + f"\n\n{PUBLISHED_HEAD}\n"
    # Newest first, straight under the Published heading.
    head = text.index(PUBLISHED_HEAD) + len(PUBLISHED_HEAD)
    after = text[head:].strip("\n")
    text = text[:head] + "\n\n" + record + ("\n" + after + "\n" if after else "")
    APPROVED.write_text(re.sub(r"\n{3,}", "\n\n", text).rstrip() + "\n", encoding="utf-8")


DASH = re.compile(r"\s*[–—]\s*")


def fill_goran_box(text, paragraphs):
    """Put Goran's own words in the From Goran box, or remove the box when he gave none.
    The site uses no dashes, so a dash in his words becomes a comma; nothing else changes."""
    if not paragraphs:
        return GORAN_BOX.sub("", text, count=1)
    body = "\n            ".join(
        "<p>" + html_lib.escape(DASH.sub(", ", words), quote=False) + "</p>" for words in paragraphs
    )
    return GORAN_ASK.sub(lambda _m: body, text, count=1)


def cmd_status(_args):
    waiting = waiting_for_goran()
    print(f"drafts waiting for Goran: {len(waiting)} (no new draft at {MAX_WAITING} or more)")
    for drafted, slug, _path in waiting:
        print(f"  {drafted}  {slug}  {BASE_URL}/drafts/{slug}/")
    entries = approved()
    print(f"approved, waiting to publish: {len(entries)}")
    for slug, paragraphs, _block in entries:
        state = "draft ready" if (DRAFTS / slug / "index.html").is_file() else "no draft found"
        print(f"  {slug}  ({state}, {'with' if paragraphs else 'no'} example from Goran)")
    live = sorted(
        (re.search(r'"datePublished": "([\d-]+)"', p.read_text(encoding="utf-8")).group(1), p.parent.name)
        for p in INSIGHTS.glob("*/index.html")
    )
    print(f"live posts: {len(live)}, newest {live[-1][0]} {live[-1][1]}" if live else "live posts: 0")
    print("photo pool (pages using each photo):")
    for stem in pool():
        print(f"  {len(pages_using(stem))}  {stem}")


def add_card(title, slug, category, summary, day):
    listing = INSIGHTS / "index.html"
    text = listing.read_text(encoding="utf-8")
    card = f"""
          <a class="card" href="/insights/{slug}/">
            <span class="card__meta">{html_lib.escape(category)} &middot; {day:%B %Y}</span>
            <h3 class="card__title">{html_lib.escape(title, quote=False)}</h3>
            <p class="card__body">{html_lib.escape(summary, quote=False)}</p>
            <span class="card__link">Read the article</span>
          </a>"""
    marker = '<div class="article-list">'
    if marker not in text:
        fail("article list not found on /insights/")
    listing.write_text(text.replace(marker, marker + card, 1), encoding="utf-8")


def add_to_sitemap(slug, iso_day):
    text = SITEMAP.read_text(encoding="utf-8")
    entry = (
        f"  <url>\n    <loc>{BASE_URL}/insights/{slug}/</loc>\n    <lastmod>{iso_day}</lastmod>\n"
        "    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>\n"
    )
    hub = re.search(rf"  <url>\n    <loc>{re.escape(BASE_URL)}/insights/</loc>.*?</url>\n", text, re.S)
    if not hub:
        fail("/insights/ not found in the sitemap")
    updated = re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{iso_day}</lastmod>", hub.group(0))
    SITEMAP.write_text(text[: hub.start()] + updated + entry + text[hub.end() :], encoding="utf-8")


def publish(slug, day):
    entries = {name: (paragraphs, block) for name, paragraphs, block in approved()}
    if slug not in entries:
        fail(f"{slug} is not listed under '{WAITING_HEAD}' in docs/blog/APPROVED.md, so it cannot go live")
    source = DRAFTS / slug / "index.html"
    if not source.is_file():
        fail(f"no draft at site/drafts/{slug}/")
    paragraphs, block = entries[slug]

    text = source.read_text(encoding="utf-8")
    meta = read_meta(text)
    title = re.search(r'"headline": "(.*?)",\n', text).group(1)
    text = fill_goran_box(text, paragraphs)
    text = re.sub(r"\s*<!-- post \{.*?\} -->", "", text, flags=re.S)
    text = re.sub(r'\s*<meta name="robots" content="noindex">', "", text)
    text = re.sub(r'("datePublished": ")[\d-]+', rf"\g<1>{day.isoformat()}", text)
    text = re.sub(r'("dateModified": ")[\d-]+', rf"\g<1>{day.isoformat()}", text)
    text = re.sub(r"<span>Updated [^<]+</span>", f"<span>Updated {long_date(day)}</span>", text)
    errors = post_errors(source, text, is_draft=False)
    if errors:
        print(f"{slug} was not published:")
        for error in errors:
            print(f"  - {error}")
        sys.exit(1)

    target = INSIGHTS / slug
    target.mkdir()
    (target / "index.html").write_text(text, encoding="utf-8")
    shutil.rmtree(source.parent)
    if not any(DRAFTS.iterdir()):
        DRAFTS.rmdir()
    add_card(title, slug, meta["category"], meta["summary"], day)
    add_to_sitemap(slug, day.isoformat())
    mark_published(slug, block, day)
    print(f"published {slug}: {title} ({'with' if paragraphs else 'without'} an example from Goran)")


def cmd_publish(args):
    publish(args.slug, dt.date.fromisoformat(args.date) if args.date else dt.date.today())


def cmd_publish_next(args):
    for slug, _paragraphs, _block in approved():
        if (DRAFTS / slug / "index.html").is_file():
            publish(slug, dt.date.fromisoformat(args.date) if args.date else dt.date.today())
            return
        print(f"{slug} is approved but has no draft in site/drafts/: skipped")
    print("nothing approved to publish")


def parse():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new")
    new.add_argument("slug")
    new.add_argument("--title", required=True, help="the h1")
    new.add_argument("--seo-title", required=True, help="the title tag, without the firm name")
    new.add_argument("--description", required=True)
    new.add_argument("--category", required=True)
    new.add_argument("--summary", required=True, help="one line for the article list")
    new.add_argument("--photo", help="a photo stem from docs/blog/photo-pool.json, for a topic with no photo of its own")
    new.set_defaults(run=cmd_new)
    check = commands.add_parser("check")
    check.add_argument("file")
    check.set_defaults(run=cmd_check)
    commands.add_parser("status").set_defaults(run=cmd_status)
    publish = commands.add_parser("publish")
    publish.add_argument("slug")
    publish.add_argument("--date")
    publish.set_defaults(run=cmd_publish)
    publish_next = commands.add_parser("publish-next")
    publish_next.add_argument("--date")
    publish_next.set_defaults(run=cmd_publish_next)
    return parser.parse_args()


if __name__ == "__main__":
    options = parse()
    options.run(options)
