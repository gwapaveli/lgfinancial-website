# LG Financial website (lgfinancial.ca)

This repo is the live website. More than one person edits it by asking Claude, and some of them are not technical. Talk in plain words. Show code only if asked. Before a change that is hard to undo (deleting a page, renaming a page, changing redirects or the form handler), say what you will do and wait for a yes.

## Two repos: the website is public, the notes are private

- This folder is `gwapaveli/lgfinancial-website`. It is a **public** repo: anyone can read every file and every commit in it.
- The `docs/` folder inside it is a separate **private** repo, `gwapaveli/lgfinancial-docs`: blog notes, sources, SEO keywords, newsletter drafts. This repo ignores `docs/`, so changes in there are committed and pushed from inside `docs/`.
- If `docs/` is missing, run `gh repo clone gwapaveli/lgfinancial-docs docs` here.
- Never copy anything from `docs/` into this repo, and never put a password, key, client name or private note in this repo.
- Commits here are public, including the author's email. Before your first commit, check that `git config user.email` ends in `@users.noreply.github.com`.

## How a change goes live

- Plain HTML and CSS, no build step. Each page is `site/<page>/index.html`. Styles are in `site/assets/css/styles.css`.
- Vercel serves the `site/` folder and deploys every push to `main` in about a minute. A GitHub Action then tells Bing which pages changed.
- `vercel.json` holds redirects and headers. `api/form.js` emails form entries to info@lgfinancial.ca. Leave both alone unless asked.

Every time:

1. **Before editing:** `git pull --rebase origin main` and `git -C docs pull --rebase origin main`. Other people, and a blog job on Monday, Wednesday and Friday mornings, push to both.
2. **Edit**, then check the result. For anything visual, look at the page in a browser (`python3 -m http.server 8000 -d site`, then open `http://localhost:8000/<page>/`).
3. **Commit** with a short plain message that says what changed, for example `Change the phone number on the contact page`. Website files are committed here. Files in `docs/` are committed with `git -C docs add ...` and `git -C docs commit ...`.
4. **Push** to `main`, here and in `docs/` if you changed anything there. If a push is rejected, pull with `--rebase` and push again. Never force-push and never rewrite history.
5. **Tell the person** the change will be live at `https://lgfinancial.ca/<page>/` in about a minute.

Good to know:

- The header, footer, address and contact details are copied into every page (about 45 files). A change to any of them must be made on every page. Search for the old text to find them all.
- If a page is renamed or removed, add a 301 redirect in `vercel.json` and update `site/sitemap.xml`.

## How the words must read

The visitors are older business owners. The site exists to get them to call.

- Simple grade 3 language: short sentences, everyday words, explain a term once.
- No em dashes or en dashes anywhere.
- Short pages: a hero, a few short sections, at most 4 FAQs, then the form.
- One call to action: a single "Contact Us" button in the hero and the header, jumping to the page's form (`#enquiry`). A page without a call-back form (Join the Team, Blog, Privacy Policy, 404) sends it to `/contact-us/` instead.
- Forms stay at name, phone, optional email and one "Call Me Back" button.
- No small print, side notes or per-page disclaimers. The one-line footer disclaimer stays. One exception: a graphic that compares tax numbers gets one short "Good to know" line under it (`.fig__note`) with its assumptions.
- Headings and FAQ questions use the searched phrases in `docs/seo/KEYWORDS.md`.

## Claims (a licensed advisor's name is on this site)

- Say "tax-free" only where it is true, with its one-line condition:
  - CI premium refund: "Insurers treat the premium refund as tax-free. The CRA has not made a formal ruling on it."
  - IRP: growth is tax-free inside an exempt policy. Money comes out as a loan from a bank, secured by the policy, which is not income. Do not say a policy loan from the insurer is tax-free.
  - IPP is NOT tax-free: contributions are generally deductible and growth is sheltered, but the pension is taxed when paid. Do not call an IPP "locked in".
- No invented numbers. Every figure must trace to a source (see `docs/content-sources/`). If it can't, show the idea without dollar amounts.
- Goran's title: "Goran Lacic, Financial Advisor and CEO, LG Financial Group". He does not hold the CFP®: never write "CFP®" or "Financial Planner" (Goran, December 1, 2026).
- Never write a client story or a quote in Goran's voice unless he gave those exact words.
- No street address anywhere on the site, not even in the Google data on the home page. Where an address went, write "Burlington, Ontario" (Goran, December 21, 2026). A new office opens in January 2027; add its street address on every page only when Goran gives it. Area line: "Based in Burlington. Serving Oakville, Milton, Mississauga, Hamilton & the GTA." Phone: 289 339-8100.

## How it must look

- Dark navy (#0B1F3A), white and neutral greys only. No red, green or orange. No lighter or mid blues. No navy-filled boxes or backgrounds inside graphics: navy is for text, numbers and buttons.
- One simple graphic per section, understood in half a second: a short title, a big navy number, a few plain words.
- Photos must match the text beside them.
- Look at every visual change in a browser before pushing.

## What the site sells

The lead offer is three plans: the Corporate Insured Retirement Program (`/insured-retirement-program/`), shared-ownership critical illness (`/critical-illness-insurance/`) and the Individual Pension Plan (`/individual-pension-plan/`). Life insurance, group benefits and investments are short secondary pages under "More Services".

## Blog

- A post goes live only after Goran has read it and said yes. `docs/blog/APPROVED.md` explains the steps.
- Drafts live in `site/drafts/` and are hidden from Google. Do not link to them from live pages.
- `docs/blog/WRITING-GUIDE.md` is how posts are written. `python3 scripts/blog.py check <file>` must pass before anything goes live.
