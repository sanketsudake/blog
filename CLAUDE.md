# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Hugo static site for `ssudake.com` — Sanket's personal blog (technical posts on Kubernetes, distributed systems, AI infra) and a talks index.
The Congo theme is consumed as a Hugo Module via `go.mod` (`github.com/jpanther/congo/v2`), so there is no `themes/` directory and Go is required to build.

Both builds use Hugo `0.172.4` (`scripts/cloudflare-build.sh`) and Go `1.27.5` (`go.mod`).
Update the Linux archive checksum with each Hugo upgrade.
Match those locally if a build behaves oddly.

### Theme overrides to re-diff on Congo upgrade

Most of `layouts/` is upgrade-safe (custom talks layouts, shortcodes, robots.txt, llms.txt templates, and an `rss.xml` that overrides Hugo's *embedded* template, not a Congo one).
But these files copy a **Congo module partial/layout** and patch it — after any `hugo mod get -u`, re-diff each against the new module version (`~/Library/Caches/hugo_cache/modules/.../jpanther/congo/v2@<ver>/layouts/`) and re-apply the change:

- `layouts/_partials/head.html` and `layouts/_partials/vendor.html` use `.RelPermalink` for fingerprinted styles and scripts.
  This keeps each Cloudflare branch and commit preview on its own hostname.
- `layouts/_partials/schema.html` links the homepage and articles to the author’s `ProfilePage` at `/about/`.
  Keep the article images, `BlogPosting` type, publisher, and URL-form `mainEntityOfPage`.
- `layouts/_partials/sharing-links.html` — replaces the removed `site.Data` with `hugo.Data`.
  It also escapes share parameters and separates the Bluesky title from its URL.
  Check both changes and the English Bluesky label in `i18n/en.yaml` on upgrade.
- `layouts/single.html` — identical to upstream except one added line in the footer: `{{ partial "related.html" . }}` (related posts, driven by the `[related]` config in `hugo.toml` and `layouts/_partials/related.html`).
- `layouts/index.json` — upstream's search index with one added filter: the `books` section is excluded (a ~43k-word book would multiply the Fuse.js index the homepage ships).
  Re-diff against upstream `index.json`.
- Compare `layouts/shortcodes/mermaid.html` with Congo's `layouts/_shortcodes/mermaid.html` and check `assets/js/mermaid.js` against the theme bundle.
  The shortcode adapts the book palette and state diagram spacing.
  The site disables automatic rendering so `assets/js/diagram-zoom.js` can call `mermaid.run` with a callback for each SVG.

## Build, serve, deploy

```bash
hugo server -D            # local preview at http://localhost:1313 (drafts on)
hugo                       # production build into public/
hugo mod get -u            # refresh the Congo theme module
hugo mod tidy
```

Cloudflare Workers builds `master` for production and other branches for preview.
Both use `bash scripts/cloudflare-build.sh`.
The GitHub Pages workflow is a manual fallback.
Both builds run `scripts/check-book-links.py` on the output to verify internal links, heading IDs, and fingerprinted assets.
Run `python3 scripts/test_book_links.py` to test the importer and link checker.

## Content layout — the conventions that matter

**Posts live as page bundles** under `content/posts/<slug>/index.md`, with images committed next to `index.md` and referenced by relative path.
Don't put post assets under `static/` or `assets/images/` — those are reserved for site-wide assets (favicons, the author photo, event images used outside posts).

Posts use **TOML frontmatter** (`+++ ... +++`); talks use **YAML frontmatter** (`--- ... ---`).
This split is intentional, not a mistake — preserve it when editing.

Required post frontmatter fields, in this order:

```toml
+++
title = "…"
date = 2026-04-25T10:00:00+05:30
tags = ["kubernetes", "…"]
categories = []
summary = "…"
canonicalURL = "https://www.improving.com/thoughts/<slug>/"   # only for a verified external copy
showTableOfContents = true
xml = false   # only when the canonical URL is on another site
+++
```

`showTableOfContents = true` is set on every post — keep it.
`categories` is intentionally empty across the site; tags do the categorisation work.

For cross-posts, verify the article title, byline, and canonical URL at the final destination.
Set `canonicalURL` and `xml = false` so Congo excludes the local copy from the sitemap.
Open the body with the attribution blockquote used elsewhere.

```markdown
> *This post first appeared on InfraCloud’s blog.
> [Read it on Improving](<canonical URL>).*
```

If the publisher retires the article or redirects it to a homepage, keep the original credit and remove the dead link.
Omit `canonicalURL` and `xml` so Hugo uses the local URL and includes it in the sitemap.
Set `rssSummaryOnly = true` on those archived cross-posts to preserve the feed excerpt.

Posts originally published here (e.g. the leader-election post) omit both `canonicalURL` and the attribution blockquote.

## Talks section

Talks live under `content/talks/` either as a single `<slug>.md` (slideshare-only) or a page bundle `content/talks/<slug>/index.md` with event photos alongside.
Required talk frontmatter: `title`, `date`, `slug`, `event`, `summary`; optional `gallery` is a list of image filenames in the same directory.

Talks have **custom layouts** (not Congo's defaults):

- `layouts/talks/list.html` — groups talks by year, shows event icon + summary, renders a thumbnail when `gallery[0]` resolves.
- `layouts/talks/single.html` — renders the body, then a `gallery` grid with a click-to-zoom lightbox.

If you change talk frontmatter shape, update both files.
Gallery filenames must match exactly; missing matches silently render no thumbnail.

The slideshare embed uses the custom shortcode `{{< slideshare key="…" >}}` defined in `layouts/shortcodes/slideshare.html`.
The `key` is the trailing path segment of the SlideShare embed URL.

`presentations/` holds the source `.pptx` decks for talks but is **not** part of the rendered site — don't link to it from content.

## Books section

Two books live under `content/books/`, each **generated — never hand-edit them**: `k8s-worksheet/` (source: sibling repo `../k8s-worksheet`) and `agentic-engineering/` (source: `../agentic-engineering`).
Make changes to chapter text, diagrams, and exercises in the source repository first.
Keep website descriptions, navigation labels, and presentation changes in the importer or theme.
If the website has a manuscript correction, move it to the source before you regenerate the book.

After a book release, fetch the tags in its repository and update its `release` in `BOOKS` in `scripts/import-book.py`.
Run the import for that book with Python 3.12 or later.
The importer reads the Git tag even when the checkout contains a draft.

```bash
python3 scripts/import-book.py --book k8s-worksheet          # add --source <path> if not a sibling checkout
python3 scripts/import-book.py --book agentic-engineering
```

Use `--check` to compare the committed release with the website without writing files.
The Check book imports workflow runs both checks on pull requests that change the books or their import tools.

```bash
python3 scripts/import-book.py --book k8s-worksheet --check
python3 scripts/import-book.py --book agentic-engineering --check
```

Per-book config (title, parts, shelf `weight`, OG card, repo/PDF URLs) is the `BOOKS` dict at the top of the script; adding a third book means a new entry there plus a card under `static/og/`.
The importer builds the section in a temporary directory before replacing the generated files.
It takes the date and commit hash from the release, uses the chapter H1 for the title, and extracts the summary from the opening.
It adds chapter weights and converts Mermaid fences to Congo shortcodes.
It converts chapter links to Hugo `relref` links, preserves fragments, and links other repository files to the same release on GitHub.
It then runs the one-sentence-per-line formatter.
Book front matter is **TOML** (the posts convention).
Plain-text cross-references inside chapters ("Flow 8", "Chapter 10") intentionally stay plain — do not linkify them here; only links the source already carries are rewritten.
The book `_index.md` carries `repo` and `pdf` params that drive the chapter call-to-action in `layouts/books/single.html`.

`content/books/_index.md`, `layouts/books/list.html`, `layouts/books/single.html`, and `layouts/_partials/book-sidebar.html` are hand-maintained.
Chapter pages use the books single layout: an O'Reilly-style sticky chapter rail (grouped by each chapter's `part` front-matter param, which the import script emits) left of the article, keeping Congo's heading-TOC right rail and prev/next, and dropping post furniture (author, sharing, related).
All pages of a book share its branded OG card (`static/og/<book>-book.png`, emitted as `images` by the import script; the same PNG doubles as `.github/book-card.png` in the source repo's README), and chapters end with a quiet PDF/GitHub call-to-action block above prev/next. Both rails carry round collapse toggles ("zen mode"; state persists across chapters via localStorage), the spread breaks out of Congo's max-w-7xl container to ~88rem centered, and the rails hide below 1024px in favor of the landing TOC and prev/next.
Rail styles live in `assets/css/custom.css` under `.book-*` (plain CSS on Congo's color variables — Congo ships precompiled Tailwind, so novel utility classes would not resolve).
The book section `_index.md` cascades `invertPagination = true` — without it, Congo's chapter prev/next arrows read backwards for weight-ordered sections.

Book chapters are deliberately excluded from the homepage search index (`layouts/index.json`, a patched copy of Congo's — **re-diff on Congo upgrades**) and from the site-wide RSS feed (`layouts/_default/rss.xml`); they are included in the sitemap, `llms.txt`, and `llms-full.txt`.

## Diagrams and code in posts

Mermaid renders natively under Congo via the `{{< mermaid >}}` shortcode — see `content/posts/leader-election-strategies-for-kubernetes-operators/index.md` for examples.
Prefer Mermaid over committed image assets when a diagram is structural (flow, sequence, ER) so it stays editable in source.

Every mermaid diagram site-wide (posts, books, talks) is click-to-zoom: a dependency-free lightbox in `assets/js/diagram-zoom.js`, shipped by `layouts/_partials/extend-footer.html` only on pages that use the mermaid shortcode (the same `HasShortcode` guard Congo's `vendor.html` uses), styled under `.diagram-zoom` in `assets/css/custom.css`.
Wheel and pinch zoom, drag pans, +/−/× controls sit top-right, Escape/backdrop close, double-click refits.
The Expand diagram button opens the same dialog from the keyboard.
Use the arrow keys to pan, plus and minus to zoom, and 0 to fit the diagram.
Wide diagrams scroll inside the article to keep 16 px labels at about 14 px or larger.
On phones, expanded book diagrams open at natural size with the first step visible.
Use Fit to see the full diagram.

### Mermaid theme — color nodes by semantic role

Use the semantic `classDef` palette in the `author-mermaid-diagram` skill for flowcharts.
Keep the book role colors in the shortcode in sync with the skill.
For sequences, use the theme settings in `assets/js/mermaid.js`.
Class every node once you class one.

Keep code snippets in posts minimal — the existing pattern is "one canonical snippet to anchor the idea, then link to the repo for the full implementation."
Don't paste large Go files inline.

## Markdown style

The user enforces **one sentence per line** in all markdown (rendered HTML is unchanged because CommonMark collapses single newlines into spaces, but `git diff` becomes per-sentence).
Run `python3 scripts/md-one-sentence-per-line.py <file>` after substantial prose edits — it preserves frontmatter, fenced code, Hugo shortcodes, tables, blockquotes, and HTML comments.
Use `--check` in scripts and `--diff` to preview.

When drafting, the user writes inline review notes as `<!-- REVIEW: … -->` HTML comments — the formatter preserves them, and they are stripped by Hugo at render time.
Don't remove them unless the user has resolved them.

## Writing voice (for new post drafts)

These are derived from existing posts; mirror them when ghost-drafting.

- Open with a concrete scenario or incident, not an abstract definition (`coredns-kubernetes` opens with a 5xx incident; the leader-election post opens with `kubectl scale --replicas=3` going wrong).
- Second person, conversational ("you", "we"), but technically dense — no filler.
- Section headings are full sentences or claims, not single nouns ("Why one operator replica isn't enough", not "Background").
- Italic blockquote callouts for the one or two non-obvious insights per post.
- Standard sign-off at the bottom: `We'd love to hear your thoughts on this post — start a conversation on [LinkedIn](https://www.linkedin.com/in/sanketsudake/).`
- Length target for comprehensive guides: ~2500–3000 words, comparable to the NVIDIA GPU Operator post.

## Planning before drafting

The user uses `superpowers:brainstorming` and `superpowers:writing-plans` before any non-trivial post.
Drafts are spec'd in `docs/superpowers/specs/<YYYY-MM-DD>-<slug>-design.md` first — see `docs/superpowers/specs/2026-04-25-leader-election-blog-post-design.md` for the format (goal, decisions table, section-by-section outline, length target, out-of-scope list).
For a new post, create the spec in that directory before touching `content/posts/`.

## Config gotchas

- Site config is split across `config/_default/{hugo.toml,languages.en.toml,menus.en.toml,module.toml,params.toml}` — there is **no** root `config.toml` (the `config.toml.bkp` at the repo root is a stale backup, not loaded).
- `params.toml` selects the compact header and the reading homepage in `layouts/_partials/`.
  Edit the greeting and introduction in `content/_index.md`.
  The homepage uses the author image and social links from `languages.en.toml`.
- Menu weights in `menus.en.toml` set the order of Blog, Talks, Books, and About.
- Custom CSS lives in `assets/css/custom.css` (Tailwind-friendly classes referenced from the talks layouts).

## Social images & reachability tooling

Python tooling runs from the gitignored `.venv/`; secrets in a gitignored `.env` (template `.env.example`) — never commit it.

- **Social cards:** generate with the `generate-og-images` skill (`--brand ssudake.com --author "Sanket Sudake"`).
  Posts/talk-bundles ship a `feature.png`; flat talks set `images = ["og/talks/<slug>.png"]`; `static/og/default.png` is the site default.
  `content/posts/_index.md` sets `[cascade] feature = "no-onpage-feature"` so the card is social-only, not an on-page hero.
  Regenerate when a title or tags change.
- **LLM-friendliness:** `/llms.txt`, `/llms-full.txt`, and per-page markdown twins are generated via Hugo output formats — see the `add-llms-txt` skill.
  `robots.txt` allows search crawlers and points to the sitemap.
  Cloudflare prepends its managed rules for training crawlers on the live domain.
  Keep the template free of conflicting exceptions for those crawlers.
  Don't hand-edit `public/`.
- **Audit & loop:** run the `audit-static-site` skill against `public/` (must report 0 errors); the on-demand `reachability-loop` skill ties audit + `report-site-analytics` into a measure→fix→log cycle (`docs/reachability/`).

## AGENTS.md

`AGENTS.md` at the repo root is a symlink to this file so other agentic tools (Codex, Cursor, Copilot) read the same guidance.
Edit `CLAUDE.md` only; do not duplicate content into `AGENTS.md`.
