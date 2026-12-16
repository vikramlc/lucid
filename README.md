# Lucid: new AI research, explained like a smart friend would

Lucid crawls the AI research world every day, picks the papers and videos people are
actually talking about, and has Claude turn each one into a plain-English article with
analogies, a worked example, an honest verdict, a quiz and, when there's something to
build, a from-scratch implementation guide you can start on straight away. The result
is a fast static website, sorted by date, that you can read daily and share with anyone.

**Live site:** https://vikramlc.github.io/lucid/

```
 Hugging Face Daily Papers ┐
 arXiv (cs.AI, cs.LG, …)   │
 Hacker News               │                        ┌─ full paper text (arXiv HTML)
 Reddit (AI subreddits)    ├─► merge + rank by buzz ─┤   or PDF, or video transcript
 GitHub (repo stars)       │     content/radar.json  └─► Claude ─► content/articles/*.json
 X researchers  (optional) │                                            │
 Bluesky researchers       │                                            │
 YouTube channels          ┘                                            ▼
                                                     static site (dist/) ─► GitHub Pages
```

## What's on the site

- **Discover**: the Lucid Studio home page, with topic filters, search (`/`), reading-level
  filters and sorting by newest, buzz, publication date, reading time or local interests.
- **Evidence lens**: claim, source support and limitation together. Four initial mappings
  cover two articles. Each links a versioned arXiv passage; coverage is explicit and a link
  does not imply human review or independently reproduced results.
- **Mini labs**: browser-only experiments for search ranking and decision thresholds,
  using synthetic examples. No model calls, setup or account. Completion is self-reported.
- **Reading room**: Brief / Understand / Try it modes, original section links, build guides,
  glossary definitions, quizzes, source context and an explicit **Mark as read** action.
- **Saved**, **Weekly digest**, **Radar**, RSS and sitemap retain their existing URLs.
- Light, dark and system appearance; restrained hover, reading-mode and ranking animations.
  Reduced motion follows the device setting and can also be enabled manually.

Articles, evidence entries and baseline lab results are readable without JavaScript.
Interactive controls progressively appear when JavaScript is available. Preferences and
progress stay in the current browser; existing `lucid:saved`, `lucid:read`, `lucid:affinity`
and `lucid:sort` values remain compatible. Previously auto-marked read items stay marked;
new visits only become read when the reader explicitly marks them.

## Work on Studio without an API key

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-site.txt
python -m site_builder.build
python -m http.server 8000 --directory dist
```

Open `http://localhost:8000`. The build only reads checked-in content. To check changes
with Python 3.12+ and Node 24+:

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python -m site_builder.build
npm ci
npm test
```

These checks cover internal links and section anchors, no-JavaScript content, evidence
validation, lab calculations, saved-item compatibility, filtering, reading modes, theme
and reduced-motion settings. Browser layout checks are a separate manual step: inspect
Discover, an article, Evidence and Mini labs at phone and desktop widths in both themes.

### Add an Evidence lens entry

Edit `content/evidence.json` separately from the generated article JSON. Under the exact
article slug, add a claim with `id`, `claim`, `support`, `limitation`, `source_url`,
`source_label` and `checked_at` (ISO date). Source URLs currently must be HTTPS arXiv HTML
links for that article's paper, with an explicit version and passage fragment. Confirm
that the linked passage supports the paraphrase and that the limitation is justified.
Do not imply review or reproduced results from the existence of a source mapping.
Articles without entries display a coverage notice and still link to their source.

Mini lab formulas live in `site_builder/static/labs.js`; the interface is in `labs.html`
and `app.js`. Keep the synthetic-data notice and update calculation tests and static
fallbacks together when changing an exercise. New articles do not automatically get labs.

## Run it locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Give the pipeline access to Claude: either sign in with the Anthropic CLI (`ant auth login`)
or set `ANTHROPIC_API_KEY` from console.anthropic.com. Then:

```bash
python -m pipeline crawl         # find and rank today's papers/videos (free, no API calls)
python -m pipeline distill -n 3  # write articles for the top 3 new items
python -m pipeline serve         # build and open http://localhost:8000
```

Or everything at once: `python -m pipeline run`.

Want a specific paper or video explained right now?

```bash
python -m pipeline add https://arxiv.org/abs/2612.15016 https://www.youtube.com/watch?v=BsfkD3cw1fU
```

## Put it on the internet (free, updates itself daily)

1. Push this folder to a new GitHub repository.
2. In the repo: **Settings → Pages → Source: GitHub Actions**.
3. **Settings → Secrets and variables → Actions**, add `ANTHROPIC_API_KEY`
   (optional: `X_BEARER_TOKEN`, `YT_PROXY_URL`, `REDDIT_CLIENT_ID` + `REDDIT_CLIENT_SECRET`).
4. In `config.yaml`, set `site.base_url` to your Pages URL and `site.repo` to `owner/repo`.
5. Run the **Daily crawl and publish** workflow once by hand (Actions tab), after that it runs
   every morning at 06:15 UTC.

Without `ANTHROPIC_API_KEY` the daily job still crawls, refreshes the Radar page and deploys;
it just skips writing articles and leaves a warning on the run's summary page.

Workflows in `.github/workflows/`:

| Workflow | When | What |
|---|---|---|
| `daily.yml` | every day, or by hand | crawl, write new articles, commit them, deploy |
| `request.yml` | an issue labelled `distill` | write an article for the link in the issue, reply, deploy. Only the owner/collaborators can trigger it. |
| `pages.yml` | push to `main` | rebuild and redeploy (after you edit templates or articles) |
| `checks.yml` | pull request or push | build and interaction regression checks; no model API calls |

The **Suggest on GitHub** buttons on the Radar page open an issue once `site.repo` is set.
Generation remains restricted to the repository owner and collaborators.

## Configuration (`config.yaml`)

- `distill.model` / `distill.effort`: defaults to `claude-opus-5-5` at `high` effort.
- `distill.max_papers_per_run`, `max_videos_per_run`, `min_score`: how much gets written per day.
- `interests.keywords`: topics you care about get a score boost, so a paper with no social buzz
  yet can still reach you.
- `sources.*`: switch sources on/off, change arXiv categories, researcher handles and YouTube channels.

### Cost

Each article is one Claude request with the whole paper as input (typically 20k-60k tokens)
and a long structured article as output. On Claude Opus 5.5 that is roughly **$0.25-0.50 per
article**, so 6 papers a day is about $45-90 a month. To spend less: lower
`max_papers_per_run`, raise `min_score`, set `effort: medium`, or switch `model` to
`claude-sonnet-5-5` (about half the price per token). Crawling and building cost nothing.

### Sources: notes and caveats

- **X (Twitter)** needs a paid API token (`X_BEARER_TOKEN`). Without it the source is skipped;
  Hugging Face Daily Papers, Hacker News and Bluesky still capture most researcher buzz.
- **Reddit** (r/MachineLearning, r/LocalLLaMA, r/mlscaling, r/reinforcementlearning) blocks most
  anonymous requests. For reliable data with upvote counts, make a free "script" app at
  https://www.reddit.com/prefs/apps and add its id and secret as `REDDIT_CLIENT_ID` and
  `REDDIT_CLIENT_SECRET`. Without them Lucid tries the public feeds, which Reddit usually
  refuses from cloud servers, and skips Reddit if so.
- **GitHub** stars measure how much builders care: Lucid finds brand-new repos that link an
  arXiv paper from around the time they were made (almost always that paper's own code), and
  looks up stars for papers whose code link it already knows. Stars on old, general-purpose
  repos are ignored. Works without a token; GitHub Actions supplies one automatically.
- **YouTube** transcripts are often blocked from cloud servers (including GitHub Actions). If
  video articles fail there, set `YT_PROXY_URL` to a residential proxy, or run
  `python -m pipeline add <youtube url>` on your own machine and push.
- **Full text** comes from arXiv's HTML version; when there isn't one, the PDF goes to Claude
  directly; when neither is available, the article is written from the abstract and says so.

## How the writing stays honest

The prompt (`pipeline/distill.py`) tells Claude to take every number from the source, keep
what the authors show apart from what they hope, explain jargon on first use, flag any
implementation detail it had to assume, and give a calibrated verdict. The output is forced
into a JSON schema (`pipeline/schema.py`), and every article records what it was written
from (full text, PDF, transcript, or abstract only). Articles can still contain mistakes,
so each one links straight to the original.

`scripts/manual_distill.py` lets you run the same prompt without the API (for example by
pasting it into Claude) and save the result through the same code path. The first five
articles in `content/articles/` were made that way.

## Project layout

```
config.yaml              sources, interests, model, limits
pipeline/                crawler + distiller (python -m pipeline …)
  sources/               one module per source; add your own with fetch(cfg, since)
  crawl.py               merge sightings, look up arXiv metadata, score, pick
  fulltext.py            paper text / PDF / transcript
  distill.py             the Claude prompt and call
  schema.py              article JSON schema, topic tags, verdict levels
site_builder/            static site generator (Jinja2 templates, CSS, JS)
content/                 articles/*.json, radar.json, state.json (committed)
dist/                    built site (not committed)
```

## Ideas for what's next

- **More categories**: add a `categories:` list with its own sources, tags and prompt focus
  (e.g. robotics, biology, climate); the site gets a category switcher.
- **Email digest**: send the weekly page through Buttondown or Resend.
- **Listen mode**: text-to-speech for each article, as a podcast feed.
- **Ask this paper**: a small serverless endpoint that answers questions about an article.
- **Flashcards**: turn glossaries and quizzes into spaced-repetition decks.
- **Concept map**: link articles through their "learn these first" concepts.
- **Batch API**: write the daily articles through the Message Batches API for half the cost
  when you don't need them within minutes.

## Local full-stack preview

The goal-based local application is documented in [LOCAL_APP.md](LOCAL_APP.md). It runs separately from GitHub Pages and keeps its database on your machine. The first working slice includes goal entry, a small engineering source catalog, a background refresh worker, local model drafts, source previews, saves and a retry safety mini lab.
