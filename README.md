# OptiBot Mini-Clone (Gemini + File Search)

Small pipeline that scrapes OptiSigns Help Center articles, converts them to clean Markdown, uploads only changed articles to a Gemini File Search store, and runs daily via GitHub Actions.

## Setup

1. Python 3.12+.
2. Install deps:
   ```bash
   pip install -r requirements.txt
   ```
3. Create env file:
   ```bash
   cp .env.sample .env
   ```
4. Set `GEMINI_API_KEY` in `.env` (or export it in your shell). Do not commit secrets.

> Windows: if `python` is not on PATH, use `py -3` instead (e.g. `py -3 -m pip install -r requirements.txt`, `py -3 main.py`). On macOS/Linux use `python3`.

## Run locally

Scrape + convert + delta-detect + upload (real Gemini API):
```bash
python main.py
```

Safe local verification (no Gemini upload, still scrapes real Help Center articles):
```bash
python main.py --skip-upload
```

The job exits with code `0` on success and non-zero on failure.

## Docker

Build:
```bash
docker build -t optibot-kb-sync:local .
```

Run once (as required):
```bash
docker run --rm -e GEMINI_API_KEY=your_key optibot-kb-sync:local
```

`API_KEY` is also accepted as an alias for `GEMINI_API_KEY`.

## What it does

- Scrapes published articles from Zendesk Help Center API (`support.optisigns.com`, >= 30 articles).
- Converts each article HTML to Markdown (`data/articles/<slug>.md`), keeping headings/code blocks/relative links and removing nav/ads noise.
- Tracks state in `data/state/manifest.json` (`baseline_timestamp`, tracked article IDs, content hashes, last upload info).
- Uploads only new/changed articles to Gemini File Search store via API (no UI upload).
- Logs counts: scanned/added/updated/skipped/uploaded/failed.

## Daily job (GitHub Actions)

- Workflow: `.github/workflows/daily-sync.yml` (daily cron + manual dispatch).
- State persistence: manifest is restored/persisted on the `state/manifest` git branch (stable source of truth, not runner temp filesystem). Workflow uses concurrency to avoid overlapping runs.
- Workflow link: `https://github.com/Aquarius2301/moss-signal-23/actions/workflows/daily-sync.yml`
- Verified run / logs: `https://github.com/Aquarius2301/moss-signal-23/actions/runs/50649291691`
  - Result: success, all steps passed (scrape, delta upload, state persist, artifact upload).
  - Artifact: `sync-artifacts` (manifest + generated Markdown files).

Required GitHub secret: `GEMINI_API_KEY`. Optional repo variables: `GEMINI_FILE_SEARCH_STORE_NAME`, `GEMINI_MODEL`, `ASSISTANT_DISPLAY_NAME`.

## Assistant (manual, per assignment)

Create an assistant in Google AI Studio and use this system prompt (verbatim):

```text
You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply.
```

Sanity check question: `How do I add a YouTube video?`  
Screenshot: `docs/screenshots/ai-studio-youtube-answer.png`

## Chunking strategy

Chunking is delegated to Gemini File Search automatic chunking during `upload_to_file_search_store`. This keeps the pipeline simple and reliable for Markdown docs; the README/code can be extended to explicit chunking config if needed.

## Tests

```bash
python -m pytest -q
```
