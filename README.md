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

- **Latest**: a front page with the top story, a date-grouped feed ("Today", "Yesterday"…),
  topic chips, level and type filters, "has a build guide", "unread only", search (press `/`)
  and sorting by newest, most buzz, paper date, quickest read or **For you** (learns from
  what you read and save, stored only in your browser).
- **Articles** with: TL;DR · Simply put (explain-like-I'm-12) · the problem and why it matters ·
  key ideas with everyday analogies · a worked example · how it works, step by step · results
  in normal words · **Build it from scratch** (runnable code steps, time and hardware
  estimates, pitfalls, how to check it works) or **Use it in your work** · limits ·
  glossary (terms get hover definitions in the text) · a 3-question quiz · "Our take"
  verdict · who's talking about it on X, Bluesky, Reddit, Hacker News, GitHub and Hugging Face. Video
  articles also get clickable key moments.
- **Weekly**: each week's articles, most-discussed first.
- **Radar**: everything the crawler found, ranked, with status (written / queued / request).
- **Saved**: your reading list (localStorage), plus read-tracking that dims what you've seen.
- **RSS feed** and sitemap.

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

The **Request** buttons on the Radar page open such an issue for you once `site.repo` is set.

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
