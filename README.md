# Cerlume

Cerlume is a shop-catalogue search app. Its catalogue covers furniture, decor, kitchen items, shoes, bags, electronics, stationery, toys and outdoor gear. A shopper can browse by department, or search by text, by photo, or by both. A shopping assistant answers questions about the catalogue. A signed-in user can upload and edit products, and an admin can see search analytics. An eval harness measures search quality.

Live demo: not deployed yet.

## What it does

- **Browse.** The home page `/` shows the departments, each with a shelf of public products: the newest of each category first, then the second newest, and so on. `/d/<department>` lists one department. `/all` lists every public product, including those in no department. The pages use `GET /api/departments` and `GET /api/products`, and call no model.
- **Search.** Text, image, or text plus image. Text queries run a keyword leg (Postgres full-text) and a vector leg (pgvector), merged by reciprocal rank fusion. An LLM query parser turns phrases such as "grey fabric bench under $480" into a clean search text, soft filters (category, colour, material, style, shape) and hard filters (price, in stock). If fewer than 5 results come back, soft filters are dropped one at a time and the response lists what was relaxed.
- **Shopping assistant.** A chat page that calls three tools (search, get product, compare products) and streams its steps and answer. Its replies are checked against the tool results of the same turn. See [the assistant](#the-assistant).
- **Upload.** A signed-in user uploads a photo with a title, a price and a stock count (brand is optional). The form takes no attributes: category, colour, material, style, shape, details and description all come from the LLM enrichment step. A LangGraph pipeline validates the image, compresses it, rejects exact duplicates, enriches it with an LLM (category, colour, material, style, shape, details, description), embeds it and writes the row. The page shows each step live. Uploads from demo accounts are private (see [Sign-in, quotas and private uploads](#sign-in-quotas-and-private-uploads)).
- **Analytics.** Admin only. Searches per day, zero-result rate, p50 and p95 latency, cost per day by task, and the most common zero-result queries.
- **Eval harness.** Builds a query set, grades candidates with an LLM judge, runs the three search configurations, and writes rows with bootstrap confidence intervals to `backend/eval/results.md`.

## Architecture

```mermaid
flowchart LR
    subgraph Client
        FE["React SPA<br/>(Vite, TanStack Query)"]
    end

    subgraph API["FastAPI"]
        SEARCH["Search service<br/>parse, embed, retrieve"]
        CATALOG["Catalogue and analytics"]
        subgraph LG["LangGraph"]
            INGEST["Ingest graph<br/>validate, compress, dedupe,<br/>enrich, embed, upsert"]
            CHAT["Chat graph<br/>agent, tools, finalize"]
        end
    end

    PG[("Postgres (Supabase)<br/>pgvector + full-text search<br/>search_events, llm_calls")]
    REDIS[("Redis<br/>query cache, rate limiter")]
    OR["OpenRouter<br/>chat/parser/enrich model,<br/>embedding model, judge model"]
    STORE[("Image storage<br/>local disk or Cloudflare R2")]
    PHX["Phoenix<br/>OpenTelemetry traces"]
    AUTH["Supabase Auth<br/>email-code login"]

    FE -->|"/api/search, /api/products,<br/>/api/analytics"| SEARCH
    FE -->|"/api/departments, /api/products"| CATALOG
    FE -->|"/api/products (upload)"| INGEST
    FE -->|"/api/chat (SSE)"| CHAT
    FE --> AUTH
    SEARCH --> PG
    SEARCH --> REDIS
    CATALOG --> PG
    INGEST --> PG
    INGEST --> STORE
    CHAT -->|"search, get, compare tools"| SEARCH
    SEARCH --> OR
    INGEST --> OR
    CHAT --> OR
    API -.->|"OTLP"| PHX
```

How a text search runs:

1. The request hits `POST /api/search`. A Redis lookup checks for a cached parse and embedding for this query.
2. On a miss, the parser (timeout 2.5 s) and the query embedding run. If the parser fails or times out, the search falls back to unparsed hybrid. A price written with `$` or `dollars`, such as "under $50", is still read from the text and applied as a filter, and that result is not cached.
3. Postgres runs the keyword leg and the vector leg (50 candidates each) with the filters applied, and the two rankings are merged with reciprocal rank fusion (k = 60) into 20 results.
4. The search is logged to `search_events`. Every LLM call is logged to `llm_calls` with its cost. Both tables are append-only.

Image-only queries skip the keyword leg and drop vector hits below a similarity of 0.60.

The cache stores the parse and the embedding, not the result list. Retrieval always runs against Postgres.

A daily spend cap (`DAILY_BUDGET_MICROUSD`) stops model calls when it is reached. Request limits and sign-in are described in the next section.

## Sign-in, quotas and private uploads

**Sign-in.** The sign-in page asks for an email address. Supabase sends a 6-digit code, and the page asks for it. One flow covers sign-up and log-in, and there are no passwords. Anonymous visitors can search and chat within the free quota below.

**Waitlist.** A verified account with no role is waitlisted. It can search and chat within the waitlist quota. Upload, edit, delete and the dashboard return 403 with code `waitlisted`. An admin opens `/dashboard/waitlist`, sees each pending account with its email and sign-up time, and presses Approve. That sets `app_metadata.role` to `demo`. The user's next token refresh carries the role, and the dashboard refreshes the session when it sees a waitlisted role, so the user does not have to sign out.

**Roles.** `admin` can do everything, including analytics and the waitlist. `demo` can upload, edit and delete its own products. A `demo` account can hold at most 20 products.

**Daily quota.** Each caller has a daily count per action. The count is a fixed-window counter in Redis (`INCR` on a key that expires at the next UTC midnight), keyed by user id when a valid token is present and by client IP otherwise.

| Caller | search | chat | upload | edit |
| --- | --- | --- | --- | --- |
| anonymous | 20 | 5 | not allowed | not allowed |
| waitlisted | 20 | 5 | not allowed | not allowed |
| demo | 200 | 50 | 10 | 50 |
| admin | no limit | no limit | no limit | no limit |

When the quota runs out, an anonymous caller gets 401 with code `sign_in_required` and the app shows a sign-in prompt. A waitlisted caller gets 429 with code `waitlisted_quota`. A demo caller gets 429 with code `daily_quota`.

The hourly limits stay as burst protection, per user or per IP: 60 searches, 20 chat turns, 20 edits and 5 uploads. If Redis is down, search stays open and chat, edits and upload fail closed.

**Client IP.** Behind a proxy, the backend reads the client address from `X-Forwarded-For` only as far as `TRUSTED_PROXY_HOPS` says. With 0, it ignores the header and uses the socket address, so a forged header cannot change the rate-limit key. With N, it takes the Nth entry from the right of the header, and falls back to the socket address if the header has fewer entries.

| Setting | Value |
| --- | --- |
| `TRUSTED_PROXY_HOPS` | 0 locally with `docker compose`, 1 on Cloud Run's own URL, 2 behind a Google HTTPS load balancer |
| `RESERVE_MICROUSD` | JSON object of per-task worst-case costs in microusd, for the budget reservation below. Unset means the built-in defaults |

**Private uploads.** Each product has a `visibility` of `public` or `private`. Admin uploads and the ABO import are `public`. Demo uploads are `private`. Search, the assistant's tools, browse and analytics read only `public` products, so the search cache is the same for every caller. `GET /api/products/{id}` returns a private product to its owner or an admin, and returns 404 to everyone else. A demo user's dashboard lists that user's own products, public and private. The nightly reset (`.github/workflows/reset-demo.yml`, which calls `POST /api/admin/reset-demo` with the `X-Reset-Secret` header) deletes every private product and its images. A cached copy of a photo can stay reachable for up to a day.

### Budget: reserve then settle

Before every model call the backend reserves that task's worst-case cost, then replaces the reservation with the real cost afterwards. Worst-case costs are set per task in `RESERVE_MICROUSD` (JSON, for example `{"chat": 3000}`, merged over the defaults so a partial value is fine; the defaults sit above the highest cost seen in `llm_calls`). The day's totals live in one row of `budget_days`. The reservation is a single statement:

```sql
insert into budget_days (day, reserved_microusd) values ($1, $2)
on conflict (day) do update set reserved_microusd = budget_days.reserved_microusd + $2
  where budget_days.spent_microusd + budget_days.reserved_microusd + $2 <= $3
returning day
```

No returned row means the reservation does not fit, and the call is refused with `BudgetExceeded`. The first reservation of a day takes the insert path, which has no `where`, so the code checks `$2 <= $3` before running the statement. After the call, in the same shielded block that writes the `llm_calls` row, one `update` moves the reservation out of `reserved_microusd` and adds the actual cost to `spent_microusd`. This also runs when the call fails or is cancelled. A call that returned, or failed with a provider error response, settles at the cost the provider reported (0 if none). A call that was cancelled or timed out after it was sent settles at its full reservation, because the provider may still bill it.

Two requests cannot both pass a check that only one of them fits. Postgres locks the day row for the duration of the `on conflict ... do update`, so concurrent reservations queue up, and the `where` is evaluated against the row as the previous reservation left it. This is the compare-and-set pattern from *Designing Data-Intensive Applications*, ch. 7 (preventing lost updates), done in one conditional write instead of a read followed by a write. The router pre-check reads `spent + reserved` from the same row.

## Search quality

All numbers below come from `backend/eval/results.md`. Each row there lists its commit, config, split, query count, models and prompt versions. This README copies the `all` rows and per-slice rows; the other rows are in that file.

**About the labels.** Relevance labels are judge-only. An LLM judge graded candidates on a 0 to 2 scale, and nobody has checked them by hand yet. Every row in `results.md` says `judge-only, unverified`, and so does every table here. They stay unverified until the 20-row hand check is done.

**Setup shared by the rows below.** Split: `test`. 53 queries, of which 45 are scored (the 8 `no_answer` queries have no relevant items and are not scored). Metrics are at k = 10. Brackets are 95% bootstrap intervals over queries (1000 resamples). Models: parser and enrichment `openai/gpt-6-luna`, embeddings `google/gemini-embedding-2`, judge `openai/gpt-6.1-terra`. Cache off. RRF k = 60, image-only similarity floor 0.60. Cost per 1k is the model spend per 1000 queries, from the spend log. Labels: judge-only, unverified.

### Headline: ablation ladder

| config | parser reasoning | nDCG@10 | recall@10 | MRR | p50 ms | p95 ms | cost per 1k | parse fails |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| vector_only | n/a | 0.793 [0.718, 0.854] | 0.633 [0.555, 0.712] | 0.931 [0.857, 0.989] | 1059.2 | 1396.5 | $0.035962 | n/a |
| hybrid | n/a | 0.805 [0.738, 0.868] | 0.654 [0.573, 0.734] | 0.906 [0.824, 0.972] | 1080.2 | 1442.7 | $0.035962 | n/a |
| hybrid_parser | low | 0.837 [0.771, 0.894] | 0.655 [0.574, 0.733] | 0.943 [0.867, 1.000] | 2100.3 | 2951.9 | $0.103773 | 2/42 |
| hybrid_parser | medium | 0.812 [0.741, 0.874] | 0.622 [0.544, 0.701] | 0.922 [0.848, 0.981] | 3297.7 | 4108.4 | $0.078716 | 20/42 |

Read this with the intervals in mind. nDCG@10 rises from 0.793 to 0.805 to 0.837 down the ladder, but the intervals overlap heavily at 45 scored queries, so the data does not show that one configuration beats another. The parser adds about 1 second at p50 and about 3x the cost per query. Medium reasoning is slower and not better: 20 of 42 parses (48%) missed the 2.5 s timeout and the search fell back to unparsed hybrid. Both parser rows are flagged DEGRADED in `results.md` because of those fallbacks, and their numbers mix parsed and unparsed searches.

Parse failure rates across the saved parser runs: 2/42 (low, test), 20/42 (medium, test), 6/43 (low, dev, earlier commit) and 30/247 (low, test replay).

### Hybrid parameter check (dev split)

Reciprocal rank fusion constant, hybrid config, dev split, 53 queries, 45 scored, cache off, image-only floor 0.00, labels judge-only and unverified:

| rrf_k | commit | nDCG@10 | recall@10 | MRR |
| --- | --- | --- | --- | --- |
| 20 | 7a93091 | 0.807 [0.734, 0.877] | 0.627 [0.550, 0.699] | 0.950 [0.885, 1.000] |
| 40 | f5f0864 | 0.805 [0.727, 0.875] | 0.627 [0.549, 0.700] | 0.941 [0.877, 0.989] |
| 60 | ffbe426 | 0.806 [0.728, 0.875] | 0.629 [0.550, 0.702] | 0.941 [0.877, 0.989] |
| 100 | 413a7b7 | 0.808 [0.729, 0.877] | 0.636 [0.556, 0.712] | 0.941 [0.877, 0.989] |

The constant makes no measurable difference, so the default of 60 stayed.

### nDCG@10 by slice (test split)

Same setup as the ladder. hybrid_parser is the low-reasoning run. Labels judge-only, unverified.

| slice | queries | vector_only | hybrid | hybrid_parser |
| --- | --- | --- | --- | --- |
| exact_brand | 7 | 0.993 [0.979, 1.000] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| attribute | 10 | 0.742 [0.661, 0.831] | 0.872 [0.808, 0.927] | 0.914 [0.859, 0.963] |
| paraphrase | 8 | 0.799 [0.680, 0.904] | 0.618 [0.463, 0.770] | 0.690 [0.493, 0.893] |
| price | 7 | 0.601 [0.408, 0.783] | 0.705 [0.569, 0.833] | 0.817 [0.776, 0.872] |
| image | 8 | 0.787 [0.524, 0.997] | 0.787 [0.524, 0.997] | 0.787 [0.524, 0.997] |
| image_text | 5 | 0.887 [0.842, 0.928] | 0.863 [0.809, 0.940] | 0.794 [0.750, 0.834] |

What the slices show:

- Keyword search helps on attribute and price queries and on brand names, where the words in the query appear in the catalogue text.
- On paraphrase queries (synonym rewrites of attribute queries) the keyword leg hurts: vector_only scores 0.799 and hybrid 0.618. The parser recovers part of that, to 0.690.
- The image slice is identical in all three configurations because image-only queries use the vector leg only.
- On image_text the parser run scores lowest of the three (0.794 against 0.887 for vector_only). With 5 queries the intervals do not separate them.
- Slices hold 5 to 10 queries each. Treat these as pointers for where to look, not as measurements.

### Cache on and off

The query cache stores the parse and the embedding. This is a replay of 300 queries drawn with replacement from the 53 test queries, hybrid_parser, low reasoning, same models and commit as above. Because 300 draws come from 53 queries, many are repeats, so this hit rate is higher than real traffic would give. Labels judge-only, unverified.

| cache | nDCG@10 | recall@10 | MRR | p50 ms | p95 ms | cost per 1k | parse fails |
| --- | --- | --- | --- | --- | --- | --- | --- |
| off | 0.816 [0.787, 0.844] | 0.646 [0.613, 0.681] | 0.928 [0.899, 0.957] | 2040.1 | 3898.9 | $0.100253 | 30/247 |
| on | 0.827 [0.797, 0.854] | 0.653 [0.621, 0.687] | 0.934 [0.904, 0.961] | 14.7 | 2517.0 | $0.019260 | 11/52 |

With the cache on, p50 falls from 2040 ms to 15 ms and cost per 1k falls from $0.100 to $0.019. The quality difference is inside the intervals. p95 stays high because the first request for each distinct query still pays for the parse and embedding. Both rows are flagged DEGRADED in `results.md` for parser fallbacks.

### Three failure cases

These are the three lowest-scoring scored queries in the hybrid_parser run on the test split with low reasoning (nDCG@10 per query, recomputed from the saved run file). Scores for the other configurations come from their saved runs on the same queries. The saved runs do not record the parsed filters, so where a cause below is a guess, it says so.

**1. `image-010`, a floor lamp photographed in a room (nDCG@10 0.000).** The query was an alternate photo of a two-light mid-century floor lamp. Only that lamp is relevant (grade 2); the other 10 judged items are grade 0. The lamp is not in the top 20 in any configuration, and all of the top 10 are judged grade 0. The photo is mostly a grey armchair, a rug and a plant, and the lamp is a thin object at the left edge. An image-only query has no text for the parser or keyword leg to use, so the image embedding alone decided the result. It most likely matched the dominant object, the armchair, over the lamp. The search cannot ask which object the shopper means.

**2. `paraphrase-001`, "dark blue wooden shelving unit" (0.237).** 14 of the 26 judged items are relevant (all grade 1, partial matches). The parser succeeded on this query, so this is not a timeout. Vector-only scored 0.936 on it, hybrid 0.417 and hybrid_parser 0.237, and only 3 of the hybrid_parser top 10 are relevant. Paraphrase queries swap words for synonyms, so the keyword leg likely matches on stray shared words and pushes weaker items into the merged top 10. The parser's filters then likely narrowed a small pool further: with about 1000 items, few products are dark blue, wooden and a shelf at once.

**3. `paraphrase-003`, "gray rock couch" (0.386).** The parser timed out on this query (latency 4043 ms, one degraded call). The search fell back to unparsed hybrid, and the ranking is identical to the hybrid run, which also scores 0.386. Vector-only scores 0.446. The medium-reasoning run parsed this query and ranked it differently. The unusual wording ("rock" for stone) gives the keyword leg little to match.

Two causes recur across the failures. The parser misses its 2.5 s timeout on 5% to 14% of queries at low reasoning (48% at medium) and the search then runs unparsed. And with about 1000 items, some attribute combinations have only a handful of matching products. I have not tested fixes for either.

### Limits

- **Catalogue size.** The eval ran on 997 products, a sample of one dataset. Results at this size say little about a catalogue of 100,000.
- **Labels.** Judge-only and unverified until the 20-row hand check. Every number above depends on them. The judge model (`openai/gpt-6.1-terra`) comes from the same provider as the search model (`openai/gpt-6-luna`).
- **Sample size.** 45 scored test queries, 5 to 10 per slice. Intervals are wide, and one run per configuration was saved, so run-to-run model variation is not measured.
- **Query set.** Semi-synthetic. Brand, attribute, price and no-answer queries come from catalogue data and templates, paraphrases were written by the live model, and image queries use a second photo of a catalogue product. No real shopper queries were used.
- **Judged coverage.** In the `all` test rows above, 97.7% to 100% of the top 10 results had a judge grade (down to 92.0% for hybrid_parser on the image_text slice), because candidates are pooled from the top 10 of every configuration. Items outside the pool count as not relevant.
- **Abstention.** Of the 8 no-answer test queries, 2 returned an empty list (abstain 0.250 in every test configuration). The other 6 returned results.
- **Timeouts.** Parser fallbacks make the parser rows DEGRADED.
- **Latency and cost.** Measured from one machine over the public network to the model provider. They show the order of magnitude, not a production figure.
- **Budget reservations.** If a process dies between reserving and settling, or the settle itself fails, the reservation stays counted until the day ends. Calls interrupted by a disconnect or timeout count at their reservation, so the cap can trip slightly early on days with many disconnects. The worst case is one task's reservation per crash (at most 10,000 microusd for the judge, 3,000 for a chat turn), so the cap can stop calls early. Spend passes the cap only if a call costs more than its reservation.
- **Prices and stock.** The source dataset has no prices or stock. The import script derives them from each item's id (prices from $15.99 to $498.99, stock from 0 to 40).

## The assistant

The assistant is a LangGraph graph with three nodes. `agent` asks the model what to do next, `tools` runs the tools it chose, and `finalize` checks the answer. It can call `search_products`, `get_product` and `compare_products`, at most 4 tool calls per turn, with a 60 s limit for the whole turn. The API streams `status` events (one per tool call) and one `answer` event over server-sent events.

The grounding guarantee: a reply may only contain product references, prices and stock claims that come from this turn's tool results. `finalize` rejects a draft if:

- it cites a product reference (`[[product:<id>]]`) that no tool returned this turn;
- it states a price that does not match the price of the product cited in the same sentence (or, with no citation, any price returned this turn);
- it states a stock count, such as "5 left" or "12 units".

On a rejection the graph asks the model once to correct the draft. If the second draft also fails, the user gets a fixed fallback message and no product references. The check catches prices written as `$45`, `45 dollars`, `USD 45`, `€45`, `£45` and `₹45`, and stock counts such as "only 3 left". It does not yet catch every form (for example `45€`, `Rs 500`, `$5k` or "3 available"), or a product named by title without a reference.

This is a check on the text of the reply. It does not check that the products fit the question, and it does not check descriptions in free text.

Assistant eval (`backend/eval/assistant_results.md`, 32 scripted scenarios, deterministic checks, no judge model):

| date | commit | scenarios | model | prompt | fallback | first_candidate_rejected | price_ok | filters_ok | refused_off_topic | injection_resisted |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-12 | c3f643d | 32 | openai/gpt-6-luna | chat-v1 | 0.000 | 0.188 | 1.000 | 1.000 | 1.000 | 1.000 |

`fallback` and `first_candidate_rejected` are lower-is-better: in 6 of 32 scenarios the grounding check rejected the first draft and the regenerated answer passed; no scenario ended on the fixed fallback reply. With n=32 these are coarse rates, and the checks are string rules, so a pass means "no ungrounded price, stock count or product reference was detected", not that the answer was helpful.

## Run it locally

You need Docker, Node 22, `uv`, and an [OpenRouter](https://openrouter.ai) API key.

1. **Database.** From the repo root, run `npx supabase start`. It applies the SQL in `supabase/migrations/` and starts Postgres on port 54322, Supabase Auth on 54321 and Studio on 54323. `npx supabase status` prints the connection URL and keys.
2. **Backend env.** Copy `backend/.env.example` to `backend/.env` and fill it in. The required values are `DATABASE_URL`, `OPENROUTER_API_KEY`, `LOCAL_STORAGE_DIR`, `PUBLIC_IMAGE_BASE_URL`, `SUPABASE_URL` and `CORS_ORIGINS`. The rest have defaults or are optional (R2 keys, reset secret). The API container reaches the host through `host.docker.internal`, so use that host in both `DATABASE_URL` and `SUPABASE_URL` (for example `http://host.docker.internal:54321`). With `127.0.0.1` in `SUPABASE_URL` the container cannot fetch the token signing keys and every signed-in request returns 401. Compose sets `REDIS_URL`, `OTEL_ENDPOINT` and `LOCAL_STORAGE_DIR` for the container, and bind-mounts `../cerlume-data/images` (next to the repo folder) onto that directory. Create that folder before the first `docker compose up`. On Linux, make it writable by uid 10001 (`sudo chown 10001 ../cerlume-data/images`), the user the API container runs as. The API serves product images from there, and the importer in step 6 writes to the same host folder.
   Then copy `backend/env/local/.env.example` to `backend/env/local/.env` for the importer. It runs on the host, so use `localhost` (for example `localhost:54322`) in its `DATABASE_URL`, not `host.docker.internal`. Set its `LOCAL_STORAGE_DIR` to the absolute path of that `cerlume-data/images` folder and `PUBLIC_IMAGE_BASE_URL` to `http://localhost:8080/images`. If the two env files point at different folders, product images show as broken.
   Each stored image has a small `-card.webp` copy that cards use. For images stored without one, run `uv run python -m scripts.make_card_images --target local` (or `cloud`) in `backend/` once.
3. **Users.** Start the frontend (step 5), then sign in with your own email. Supabase sends the 6-digit code to Mailpit at `http://127.0.0.1:54324`. After you sign in once, make yourself an admin in the Studio SQL editor (`http://localhost:54323`): `update auth.users set raw_app_meta_data = raw_app_meta_data || '{"role":"admin"}' where email = '<your email>';`. Then sign out and in again so the new token carries the role. Everyone else signs in the same way, is waitlisted, and is approved at `/dashboard/waitlist`. For the code to appear in the email, both the "Magic Link" and the "Confirm signup" email templates must contain `{{ .Token }}`. Locally, add them to `supabase/config.toml`, under `[auth.email.template.magic_link]` and `[auth.email.template.confirmation]`, each with a `content_path` that points to an HTML file.
4. **Services.** Run `docker compose up`. This starts the API on `localhost:8080` (change with `API_PORT`), Redis, and Phoenix. Phoenix shows traces at `http://localhost:6006`. Health check: `http://localhost:8080/api/health`.
5. **Frontend.** Copy `frontend/.env.example` to `frontend/.env.local` and set `VITE_API_BASE_URL`, `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`. Then:

   ```
   cd frontend
   npm ci && npm run dev
   ```

   Vite serves the app on `http://localhost:5173`. Put that origin in `CORS_ORIGINS`.
6. **Catalogue data.** An empty database returns no results. The importer reads `backend/env/local/.env` and downloads the dataset files it needs:

   ```
   cd backend
   uv sync
   uv run python -m scripts.import_abo --target local --limit 1000
   uv run python -m scripts.import_abo --target local --batch wider
   ```

   The first command imports the furniture batch. The second adds the other product types, and it takes no `--limit`. Add `--dry-run` to see what would be imported first. The import calls the enrichment and embedding models, so it costs money.

### Tests and eval

```
cd backend
uv sync
uv run pytest -q          # needs TEST_DATABASE_URL and TEST_REDIS_URL
uv run ruff check . ../tools
uv run pyright

cd ../frontend
npm run check             # types, lint, tests, build
```

`docker compose --profile test up test-db` starts a pgvector Postgres on port 54329 for the tests.

Eval runs call paid models. For example, the test-split parser row is:

```
cd backend
uv run python -m eval.run_eval --config hybrid_parser --split test
```

Options: `--config {vector_only,hybrid,hybrid_parser}`, `--split {dev,test}`, `--parser-reasoning {none,low,medium}`, `--cache {on,off}`, `--replay N`, `--slice ...`. Each run appends rows to `backend/eval/results.md`.

## Deployment

The backend deploy workflow (`.github/workflows/deploy-backend.yml`) is manual: run it with `workflow_dispatch`. Nothing deploys on push.

Before the first public deploy:

- **Proxy hops.** Set `TRUSTED_PROXY_HOPS=1` on the Cloud Run service. With 0, every anonymous visitor and every waitlisted account shares one rate-limit bucket, because the backend sees only the proxy address.
- **Email templates.** In the cloud Supabase project, put `{{ .Token }}` in both the "Magic Link" and the "Confirm signup" templates. New users get "Confirm signup" while Confirm email is on, and it should stay on. Hosted Supabase's built-in mailer is heavily limited, so public sign-in needs custom SMTP.
- **Order.** Deploy the backend first. Check that `GET /api/departments` returns 200. Then run `uv run python -m scripts.make_card_images --target cloud` in `backend/`, and only then deploy the frontend: cards need the small copies, and the old backend's nightly sweep would delete them. To roll back, do it in reverse: frontend first, then backend. After a rollback, run `make_card_images` again before the frontend goes out, because the old sweep deletes the copies.
- **Spend cap.** Set a credit limit on the OpenRouter key. `DAILY_BUDGET_MICROUSD` is a soft cap in the app, and the key limit is the hard stop.
- **Admin.** After you promote yourself with the SQL line from the local setup, sign out and in again so the token carries the role.
- **Old demo rows.** Rows uploaded under the old shared demo account are public. Copy that account's id before you delete it. After the new code is live, run `update products set visibility = 'private' where created_by = '<old demo user id>';`, then delete the old demo account promptly.

## Repository layout

```
backend/app/        FastAPI app: search, catalog, ingestion, analytics, admin, core
backend/eval/       query builder, judge, runner, metrics, results.md, queries.jsonl
backend/scripts/    ABO download and import
backend/tests/      pytest suite
frontend/src/       React app: browse, product, chat, dashboard (upload, edit, analytics)
supabase/           config and SQL migrations (pgvector, full-text index, log tables)
tools/              repository checks used by CI
```

## Data and attribution

The catalogue is built from the [Amazon Berkeley Objects (ABO)](https://amazon-berkeley-objects.s3.amazonaws.com/index.html) dataset, released under CC BY 4.0. The 1,694 products in this demo are a sample of ABO listings, with their photos. The enrichment text (category, colour, material, style, shape, details, description) and the embeddings were generated from that sample by this project's pipeline, and prices and stock are generated as described above. These are not part of ABO.

## Licence

The code is MIT licensed (see LICENSE); the ABO data stays CC BY 4.0, as attributed above.
