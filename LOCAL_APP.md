# Lucid Local: first working slice

This is the new local application. The existing GitHub Pages site remains the public archive. The first journeys cover goals such as **“Build reliable APIs with retries and idempotency”** and **“Learn about Redis”**. The source catalog contains three approved engineering articles and five Redis documentation pages. The database also imports the five existing Lucid research articles as source previews.

## Start

Install Docker Desktop and Ollama. The checked-in default uses the local `qwen3:4b` model, which is downloaded once with `ollama pull qwen3:4b`. Start with:

```sh
docker compose up --build -d
```

Open **http://localhost:3005**. The API is available at **http://localhost:8015/docs**. Both ports bind to loopback; PostgreSQL and the worker have no host port. The browser talks to the API through the local Next.js server. Source discovery is limited to the catalog in `data/sources.json`.

Create a goal with any role and optional domain, stack, or challenge. The desk displays catalog matches immediately. A refresh runs in the worker, retrieves approved public pages, keeps bounded passages, and prepares a source preview. Opening a brief queues a full lesson when one is not already available. The reader first shows a source guide, then fills in a concept explanation, mechanism, worked example, implementation steps, source code excerpts where available, verification steps, evidence, limitations, and a recall check. The Redis Spring cache guide is a source-mapped editorial exemplar in `data/lessons/`; other generated lessons are labeled AI drafts. Passage links are provenance, not independent review. If local inference fails, the source guide remains usable and the reader offers a retry. Recent goals appear in the sidebar and on the start screen.

The Evidence archive lives inside the local app. It shows source-linked claims from current-goal lessons, labeling the editorial exemplar and AI drafts separately from manually checked claims imported from the earlier Lucid archive. The retry safety mini lab also lives inside the local app, and attempts are stored in PostgreSQL for the current workspace. Other existing mini labs and the full article archive remain linked from the public site.

## Stop and retain data

```sh
docker compose down
```

The `lucid_pg` Docker volume keeps workspaces, source passages, briefs, saves and lab attempts. To reset **all** local Lucid data deliberately, run `docker compose down -v`. Do not use `-v` when you want to keep data.

## Model and sources

The model runs on the host; Docker reaches it through `host.docker.internal`. Set `LUCID_OLLAMA_MODEL=off` to use source-only mode, or choose another installed model with `LUCID_OLLAMA_MODEL=<name>`. Each full-lesson model attempt has a four-minute timeout, and a draft that fails validation gets one corrective attempt. A refresh attempts it for the highest ranked document; opening any other brief queues its lesson on demand. The previously installed 27B model exceeded the shorter first-slice timeout on the development Mac, so the default is the smaller 4B model. Source guides remain available if inference fails.

Articles are fetched only from approved HTTPS hosts and canonical URLs. The catalog includes Stripe Engineering, Amazon Builders' Library, GitHub Engineering, and official Redis documentation covering data types, Spring caching, streaming, Java clients, and persistence. Add a source after confirming public access and an acceptable feed or page policy; the current code does not offer unrestricted web search. Source fetches have time and size limits. The existing archive is imported from `content/articles` during API startup. A future release should add source-specific policies, scheduled feed discovery and data migrations before public hosting.

## Checks

```sh
npm ci --prefix apps/web
npm run build --prefix apps/web
docker compose exec -T api python -m unittest discover -s /app/tests -p 'test_*.py' -v
```

For an end-to-end check, create a goal in the browser, wait for its refresh to finish, open a source preview, save it, then try the retry safety lab. An enabled local model may take a few minutes, depending on hardware. If the model produces invalid output, the source preview remains available and the job reports the failure. When a goal has no strong match, the desk explains the catalog gap and offers a way to adjust the goal.

## Current limitations

This is a local owner pilot, with no account system. Do not expose these ports to a public network. The model output is an AI draft checked for structure and source passage identity, not checked for factual entailment. There is no automated execution of generated code. The next milestone is versioned database migrations, additional source connectors and a small human-reviewed evaluation set for relevance and citations.
