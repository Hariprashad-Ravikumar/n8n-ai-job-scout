# n8n AI Job Scout

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![n8n](https://img.shields.io/badge/n8n-2.36.9-EA4B71?logo=n8n&logoColor=white)
![Gemini](https://img.shields.io/badge/LLM-Gemini-4285F4?logo=googlegemini&logoColor=white)
![Node](https://img.shields.io/badge/Node.js-required-339933?logo=node.js&logoColor=white)

An n8n workflow that scans company job boards every 12 hours, filters out noise and ghost postings, scores each remaining job against your resume with Gemini, and appends the results to a Markdown tracker. A small local dashboard lets you browse it.

**Highlights:** direct ATS API integration (no fragile scraping) · deterministic pre-filtering to bound LLM cost · rate-limit-aware Gemini calls · fail-safe error handling (nothing silently dropped) · fully reproducible workflow generated from versioned Python, not hand-edited JSON.

```
Schedule Trigger ─┐
                   ├─▶ Company List ─▶ Fetch Jobs ─▶ Normalize ─▶ Relevance Filter
Manual Trigger ────┘                                                    │
                                                                         ▼
Append to Tracker ◀─ Parse Gemini Response ◀─ Call Gemini ◀─ Build Gemini Prompt ◀─ Cap Batch ◀─ Filter Unseen ◀─ Ghost Filter
```

## Why this exists

Job searching at scale means checking dozens of company career pages. Most postings aren't relevant, some are stale "ghost" listings, and you have to judge each remaining one against your resume by hand. This pipeline automates that loop. It pulls fresh postings directly from company ATS platforms, narrows them down with cheap deterministic filters before spending any LLM budget, and calls Gemini only on jobs worth reading. You get a sorted tracker instead of 30 open tabs.

## Architecture

| Stage | Node | What it does |
|---|---|---|
| 1 | **Schedule Trigger** / **Manual Trigger** | Fires every 12h, or on demand via the n8n UI / CLI. |
| 2 | **Company List** | A hardcoded, editable array of `{token, ats, company}`: the companies to poll and which ATS each one uses. |
| 3 | **Fetch Jobs** | One HTTP GET per company against that ATS's public job-board JSON API (see [Data sources](#data-sources) below). Errors on one company (e.g. a dead board token) don't stop the run (`onError: continueRegularOutput`). |
| 4 | **Normalize** | Flattens each ATS's differently-shaped response into a common `{url, title, company, snippet}` record. |
| 5 | **Relevance Filter** | Drops postings whose title/snippet don't match any role or keyword in `resume_and_prefs.json`. This guardrail is necessary; see below. |
| 6 | **Ghost Filter** | Drops postings matching `blocklist.json` (known low-quality recruiters/agencies, spam keywords). |
| 7 | **Filter Unseen** | Drops URLs already recorded in `seen_urls.json` from a prior run. |
| 8 | **Cap Batch** | Takes only the first `MAX_PER_RUN` (default 15) survivors, and *only these* get written to `seen_urls.json`. Everything past the cap is left unmarked, so it resurfaces and gets a chance on the next run instead of being silently dropped. |
| 9 | **Build Gemini Prompt** | Reads `resume_and_prefs.json` once per run, merges it with each job, and renders `gemini_prompt.txt`'s template. |
| 10 | **Call Gemini** | POSTs to the Gemini API, throttled to 1 request/4s (see [Guardrails](#guardrails)). |
| 11 | **Parse Gemini Response** | Extracts and `JSON.parse`s the `{fit_score, extracted_salary, remote_status, notes}` object from Gemini's text response. |
| 12 | **Append to Tracker** | Writes one Markdown row per job to `tracker.md`: a normal `New` row on success, or an `Error - Review` row with the failure reason on any Gemini failure. |

## Guardrails

The pipeline is built to fail safely and stay within API and cost budgets:

- **No relevant job is ever silently dropped.** Jobs beyond the per-run cap are deferred to the next run, not discarded, because `seen_urls.json` is only updated for jobs actually attempted.
- **No API failure is ever silent.** A failed or unparsable Gemini response still produces a tracker row (`Status = Error - Review`) with the actual error message in Notes, instead of the job vanishing with no trace.
- **One dead upstream doesn't take down the run.** Each company's job-board fetch fails independently (`continueOnFail`); a renamed or removed ATS board token just yields zero jobs for that company.
- **Rate-limit aware.** Gemini calls are throttled to one request every 4 seconds via the HTTP node's built-in batching, after live testing showed free-tier rate limits (not real errors) were the dominant failure mode without it.
- **Cost-bounded per run.** The relevance filter + per-run cap keep each 12h cycle to a small, predictable number of LLM calls, instead of scoring every open req at every configured company.
- **No secrets in source control.** `GEMINI_API_KEY` is read only via `{{$env.GEMINI_API_KEY}}` at runtime. It is never written to a file, logged, or hardcoded anywhere in this repo.
- **Personal data stays local.** Your real resume/preferences (`resume_and_prefs.json`), your real blocklist (`blocklist.json`), and tracker output (`tracker.md`, `tracker.html`, `seen_urls.json`) are gitignored; only redacted `.example.json` templates are committed. Keep the blocklist local: naming real companies in a public blocklist is a reputational risk with nothing to gain.

## Data sources

Job data comes directly from each company's own public job-board API, with no scraping and no third-party aggregator:

| ATS | Endpoint pattern |
|---|---|
| Greenhouse | `https://api.greenhouse.io/v1/boards/{token}/jobs?content=true` |
| Lever | `https://api.lever.co/v0/postings/{token}?mode=json` |
| Ashby | `https://api.ashbyhq.com/posting-api/job-board/{token}` |

An earlier design searched Google (`site:greenhouse.io OR site:lever.co ...`) and scraped the HTML results. Live testing showed this returns Google's bot-detection interstitial, not usable results, from a plain server-side request, so it was dropped in favor of querying each ATS's own JSON API directly, per company. That is also why the company list in `build_workflow.py` is maintained by hand rather than found by a live search: a little manual upkeep in exchange for no scraping that can break.

## Setup

**Requirements:** Node.js, npm. No Docker.

```bash
git clone <this-repo>
cd n8n-job-pipeline
npm install
cp resume_and_prefs.example.json resume_and_prefs.json   # fill in your real resume/preferences
cp blocklist.example.json blocklist.json                 # fill in your real blocklist entries
cp tracker.template.md tracker.md
echo '[]' > seen_urls.json
```

Edit `resume_and_prefs.json` with your actual roles, keywords, locations, salary floor, and full resume text. Both the Relevance Filter and Gemini scoring run against it. Edit `blocklist.json` with the actual companies/keywords you want filtered, and keep this file local; don't commit real company names into a public blocklist.

Edit the `companies` list in `build_workflow.py` to the companies you actually want tracked (Greenhouse/Lever/Ashby board tokens, usually the slug in that company's careers URL).

### Required environment variables

Set these in whatever shell or environment starts n8n, and **never** in a file that gets committed:

```bash
export GEMINI_API_KEY="your-key-here"
export NODE_FUNCTION_ALLOW_BUILTIN=fs          # Code nodes need fs to read prefs/blocklist/seen_urls
export N8N_BLOCK_ENV_ACCESS_IN_NODE=false      # lets the HTTP node read $env.GEMINI_API_KEY
```

The first is your own API key from [Google AI Studio](https://aistudio.google.com/). The other two are required because this n8n version sandboxes Code nodes and expression `$env` access by default. Without them, every run fails the same way (`Module 'fs' is disallowed` / `access to env vars denied`).

### Build and import the workflow

The workflow is defined as data in `build_workflow.py` rather than hand-edited JSON, so it's diffable and regenerable:

```bash
python3 build_workflow.py        # writes workflow.json
npx n8n import:workflow --input=workflow.json
```

Re-run both any time you change `build_workflow.py`, `ghost_filter.js`, or `markdown_appender.js`.

### Run it

Start n8n normally (with the env vars above set) to let the Schedule Trigger fire every 12h:

```bash
npx n8n start
```

Or trigger a one-off run from the CLI without waiting for the schedule:

```bash
N8N_RUNNERS_BROKER_PORT=5680 npx n8n execute --id qok4dBJhpXLZIxKz
```

(`N8N_RUNNERS_BROKER_PORT` only matters if you already have another n8n instance running; it avoids a port clash on the task-runner broker.)

### View results

`tracker.md` is the source of truth (plain Markdown, works anywhere). For a nicer local view:

```bash
python3 render_tracker.py
open tracker.html   # macOS; use `start` on Windows or `xdg-open` on Linux
```

Re-run `render_tracker.py` after each pipeline run to refresh the dashboard. It's a static snapshot, not a live view.

## Repo layout

```
build_workflow.py              # generates workflow.json — the actual source of truth for the workflow
workflow.json                  # generated n8n workflow definition (import this into n8n)
resume_and_prefs.example.json  # template — copy to resume_and_prefs.json and fill in your own data
blocklist.example.json         # template — copy to blocklist.json and fill in your own data
gemini_prompt.txt              # the fit-scoring prompt template sent to Gemini
ghost_filter.js                # ghost-filter logic, embedded verbatim into the workflow's Ghost Filter node
markdown_appender.js           # tracker-append logic, embedded (with error-row handling) into Append to Tracker
render_tracker.py              # renders tracker.md as a styled local tracker.html dashboard
tracker.template.md            # starting point for tracker.md (header row only)
```

## Known limitations

- Board tokens in `build_workflow.py` are best-effort guesses for some companies (particularly newer Ashby-hosted AI startups) and may 404. That's harmless (that company just yields 0 jobs that run) but worth spot-checking.
- The relevance filter is a simple keyword/title substring match, not semantic. It's a cheap pre-filter to bound Gemini spend, not a replacement for Gemini's own scoring.
- `reposted_threshold_days` in `blocklist.json` is not currently enforced (would need persistent per-title date tracking, which is out of scope for the current JSON-file-based state).
- At 15 jobs/run capped and a 12h schedule, a large backlog of relevant postings drains gradually across multiple runs rather than all at once. That's by design, to keep API cost bounded.

## License

MIT. See [LICENSE](LICENSE).
