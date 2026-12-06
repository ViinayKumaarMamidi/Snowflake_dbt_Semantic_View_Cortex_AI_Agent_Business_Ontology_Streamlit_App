# Airbnb Analytics on Snowflake: End-to-End Project Guide

> Raw Airbnb data (Berlin) → **dbt** (cleansing, modelling, testing, SCD history) → **Snowflake Semantic View** → **Cortex Agent ("Airbnb Analyst")** in Snowflake Intelligence, plus a **Preset BI dashboard**, a **Business Ontology**, a **Tableau data source** and a **Streamlit in Snowflake app ("Airbnb Insights")** that brings the dashboard, agent chat and ontology together.

The snapshot below was checked against the live Snowflake account `NTFFGXF-DMC00725` on 2026-12-06. Use [RUNBOOK.md](RUNBOOK.md) for day-to-day operations.

---

## 1. Repository layout

```
Final/
├── airbnb/                                  # dbt project (dbt-core 1.11.7, dbt-snowflake)
│   ├── dbt_project.yml                      # project config, hooks, grants, materializations
│   ├── profiles.yml                         # Snowflake connection (key-pair auth) — contains secrets
│   ├── packages.yml / package-lock.yml      # dbt_utils 1.3.0
│   ├── models/
│   │   ├── sources.yml                      # source definitions + freshness
│   │   ├── schema.yml                       # model docs, tests, contract
│   │   ├── docs.md / overview.md            # doc blocks (dbt docs site)
│   │   ├── src/   src_hosts, src_listings, src_reviews        (ephemeral)
│   │   ├── dim/   dim_hosts_cleansed, dim_listings_cleansed, dim_listings_w_hosts
│   │   ├── fct/   fct_reviews                                 (incremental)
│   │   └── mart/  mart_fullmoon_reviews + unit_tests.yml
│   ├── snapshots/  raw_hosts_snapshot.yml, raw_listings_snapshot.yml  (SCD2)
│   ├── seeds/      seed_full_moon_dates.csv  (272 dates)
│   ├── tests/      singular tests + generic/ (minimum_row_count, positive_values)
│   ├── macros/     no_empty_strings, select_positive_values
│   ├── analyses/   full_moon_no_sleep.sql
│   └── assets/     input_schema.png
├── Snowflake_Airbnb_dbt_Details/            # screenshots: DAG, lineage, dbt docs UI
├── Snowflake_Airbnb_Semantic_View/          # AIRBNB_SEMANTIC_VIEW YAML export + Tableau .tds
├── Airbnb_Semantic_View_Details/            # screenshots: semantic view + lineage
├── Snowflake_Airbnb_Agent/                  # AIRBNB_AGENT.agent.yaml (Cortex Agent spec)
├── Snowflake_Airbnb_Agent_Interactions/     # screenshots of agent chats, charts, funnel report
├── Snowflake_Airbnb_Ontology/               # build_ontology.py → .ttl (OWL) + .html
├── Preset_Dashboard/                        # Airbnb_Dashboard.pdf (Preset BI export)
├── airbnb-insights-app/                     # Streamlit in Snowflake app AIRBNB.DEV.AIRBNB_INSIGHTS_APP (§8b)
│   ├── snowflake.yml                        # Snowflake CLI project definition (v2): entity, warehouse, compute pool, artifacts
│   ├── pyproject.toml                       # Python ≥ 3.11, streamlit[snowflake] ≥ 1.54.0
│   ├── streamlit_app.py                     # entry point; st.navigation with 3 pages
│   ├── .streamlit/config.toml               # theme placeholder (empty)
│   ├── app_pages/                           # dashboard.py, agent_chat.py, ontology.py
│   ├── data/                                # ontology.json + airbnb_business_ontology.ttl (copied from Snowflake_Airbnb_Ontology)
│   └── output/bundle/                       # generated deploy bundle (build artifact, do not edit)
├── Snowflake_Streamlit_App_Interactions/    # screenshots + PDF export of the running app
├── Course_Resources.md                      # course reference: setup SQL, lesson code, advanced/prod topics
└── .vscode/settings.json                    # DuckDB viewer for csv/parquet/xlsx
```

---

## 2. Architecture

```
 ┌──────────── AIRBNB.RAW ────────────┐
 │ RAW_LISTINGS  RAW_HOSTS  RAW_REVIEWS│   (source data, loaded upfront)
 └───────┬───────────┬──────────┬──────┘
         │           │          │
   snapshots (SCD2)  │   src_* (ephemeral CTEs)
   SCD_RAW_LISTINGS  │          │
   SCD_RAW_HOSTS     ▼          ▼
 ┌──────────────── AIRBNB.DEV (dbt target) ───────────────────────┐
 │ DIM_HOSTS_CLEANSED (table, contract)                           │
 │ DIM_LISTINGS_CLEANSED (view) ──► DIM_LISTINGS_W_HOSTS (table)  │
 │ FCT_REVIEWS (incremental) + SEED_FULL_MOON_DATES               │
 │        └──► MART_FULLMOON_REVIEWS (table)                      │
 │ AUDIT_LOG (on-run-start + post-hook)                           │
 └──────────────┬─────────────────────────────────────────────────┘
                │   AIRBNB.DEV__TEST_FAILURES (store_failures)
                ▼
     AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW (8 tables, 4 relationships, metrics)
        │                    │                       │
        ▼                    ▼                       ▼
 AIRBNB.DEV.AIRBNB_AGENT   Tableau (.tds)      Business ontology (TTL/HTML)
 "Airbnb Analyst" in
 Snowflake Intelligence  ← evaluated with AIRBNB_AGENT_EVAL_DATASET

 AIRBNB.DEV.MART_FULLMOON_REVIEWS ──► Preset (user PRESET_NEW, role REPORTER)
                                      "Airbnb_Preset_Report" dashboard

 AIRBNB.DEV.AIRBNB_INSIGHTS_APP (Streamlit in Snowflake, "Airbnb Insights")
   ├─ Dashboard ........ SQL on AIRBNB_SEMANTIC_VIEW (AGG(metric) queries)
   ├─ Ask the Agent .... SNOWFLAKE.CORTEX.DATA_AGENT_RUN → AIRBNB_AGENT
   └─ Business Ontology  bundled ontology.json + .ttl (from Snowflake_Airbnb_Ontology)
```

The DAG is shown in `Snowflake_Airbnb_dbt_Details/dbt-dag.png`.

---

## 3. Snowflake environment

| Item | Value |
| --- | --- |
| Account | `NTFFGXF-DMC00725` (`ntffgxf-dmc00725.snowflakecomputing.com`) |
| Warehouse | `COMPUTE_WH` |
| Database | `AIRBNB` |
| Schemas | `RAW` (sources), `DEV` (dbt target + AI objects), `DEV__TEST_FAILURES` (stored test failures), `PUBLIC` |
| Roles | `TRANSFORM` (builds everything; owns dbt objects), `REPORTER` (read-only consumption + agent usage) |
| Users | `DBT` (SERVICE, key-pair, default role `TRANSFORM`, default namespace `AIRBNB.RAW`), `PRESET` / `PRESET_NEW` (SERVICE, BI users), admin user (ACCOUNTADMIN) |
| Stage | `AIRBNB.DEV.EVAL_CONFIG_STAGE` (holds `cortex_project/airbnb_agent_eval.resolved.yaml`) |

### Objects and row counts (live)

| Schema.Object | Type | Rows | Built by |
| --- | --- | --- | --- |
| RAW.RAW_LISTINGS | table | 17,499 | source |
| RAW.RAW_HOSTS | table | 14,111 | source |
| RAW.RAW_REVIEWS | table | 410,285 | source (dates 2009-06-20 → 2026-12-05) |
| DEV.DIM_HOSTS_CLEANSED | table | 14,111 | dbt |
| DEV.DIM_LISTINGS_CLEANSED | view | — (17,499) | dbt |
| DEV.DIM_LISTINGS_W_HOSTS | table | 17,499 | dbt |
| DEV.FCT_REVIEWS | incremental table | 409,698 | dbt (= 410,285 − 587 reviews with NULL comments) |
| DEV.MART_FULLMOON_REVIEWS | table | 409,698 | dbt |
| DEV.SEED_FULL_MOON_DATES | table | 272 | dbt seed |
| DEV.SCD_RAW_LISTINGS | table | 17,500 | dbt snapshot (1 historical version) |
| DEV.SCD_RAW_HOSTS | table | 14,112 | dbt snapshot (1 historical version) |
| DEV.AUDIT_LOG | table | 10 | dbt hooks |
| DEV.AIRBNB_SEMANTIC_VIEW | semantic view | — | manual / Snowsight |
| DEV.AIRBNB_AGENT | Cortex Agent | — | manual / Snowsight |
| DEV.AIRBNB_AGENT_EVAL_DATASET | table | 10 | agent evaluation questions + ground truth |
| DEV.ZZZ_MART_FULL_MOON_REVIEWS | table | 409,698 | **orphan**: no model in the project creates it (see §10) |
| DEV.AIRBNB_INSIGHTS_APP | Streamlit app | — | Snowflake CLI / Workspaces from `airbnb-insights-app/` (§8b) |

---

## 4. Source data

See `airbnb/assets/input_schema.png`.

| Source (`sources.yml`) | Table | Key columns |
| --- | --- | --- |
| `airbnb.listings` | `RAW.RAW_LISTINGS` | id, listing_url, name, room_type, minimum_nights, host_id, price (string, e.g. `$80.00`), created_at, updated_at |
| `airbnb.hosts` | `RAW.RAW_HOSTS` | id, name, is_superhost (`t`/`f`), created_at, updated_at |
| `airbnb.reviews` | `RAW.RAW_REVIEWS` | listing_id, date, reviewer_name, comments, sentiment |
| seed | `seed_full_moon_dates.csv` | full_moon_date (272 rows, 2009 onwards) |

**Freshness:** `raw_reviews` uses `loaded_at_field: date`. It warns after 1 hour and errors after 24 hours.

---

## 5. dbt project in detail

### 5.1 Connection (`profiles.yml`)
Profile `airbnb` → target `dev`: `type: snowflake`, account `NTFFGXF-DMC00725`, user `dbt`, role `TRANSFORM`, **key-pair auth** (`private_key` + `private_key_passphrase`), database `AIRBNB`, schema `DEV`, warehouse `COMPUTE_WH`, `threads: 1`.

### 5.2 Project config (`dbt_project.yml`)
| Setting | Effect |
| --- | --- |
| `on-run-start` | `CREATE TABLE IF NOT EXISTS {{target.schema}}.audit_log (model_name STRING, run_timestamp TIMESTAMP)` |
| `+post-hook` (all models) | `INSERT INTO audit_log VALUES ('{{ this }}', CURRENT_TIMESTAMP)` |
| `+grants: select: [transform, reporter]` | Every model is granted SELECT to both roles |
| `+materialized: view` | default |
| `dim: table`, `src: ephemeral` | folder overrides |
| `data_tests: +store_failures: true, +schema: _test_failures` | failing rows go to `DEV__TEST_FAILURES` (dbt prefixes the custom schema with the target schema) |

### 5.3 Models

| Layer | Model | Materialization | Logic |
| --- | --- | --- | --- |
| src | `src_listings` | ephemeral | Renames `id→listing_id`, `name→listing_name`, `price→price_str` |
| src | `src_hosts` | ephemeral | `id→host_id`, `name→host_name` |
| src | `src_reviews` | ephemeral | `date→review_date`, `comments→review_text`, `sentiment→review_sentiment` |
| dim | `dim_hosts_cleansed` | table, **contract enforced** | `NVL(host_name,'Anonymous')` |
| dim | `dim_listings_cleansed` | **view** (model config overrides the folder's `table`) | `minimum_nights 0 → 1`; `REPLACE(price_str,'$')::NUMBER(10,2)` |
| dim | `dim_listings_w_hosts` | table | Listings LEFT JOIN hosts; `updated_at = GREATEST(l.updated_at, h.updated_at)` |
| fct | `fct_reviews` | **incremental**, `on_schema_change='fail'` | `review_id = dbt_utils.generate_surrogate_key(listing_id, review_date, reviewer_name, review_text)`; drops NULL review_text; incremental filter is `review_date > max(review_date)` |
| mart | `mart_fullmoon_reviews` | table | LEFT JOIN seed on `TO_DATE(review_date) = full_moon_date + 1 day` → `is_full_moon` = `'full moon'` / `'not full moon'` |

### 5.4 Snapshots (SCD Type 2)
`scd_raw_listings` and `scd_raw_hosts` read directly from the sources. Both use `strategy: timestamp`, `updated_at: updated_at`, `unique_key: id` and `hard_deletes: invalidate`. The current row has `DBT_VALID_TO IS NULL`.

### 5.5 Tests
| Type | Test | Target |
| --- | --- | --- |
| Generic (built-in) | unique, not_null | `dim_listings_cleansed.listing_id`, `dim_hosts_cleansed.host_id` |
| Generic | not_null + relationships → `dim_hosts_cleansed.host_id` | `dim_listings_cleansed.host_id` |
| Generic | accepted_values | `room_type` (4 values), `is_superhost` (`t`,`f`) |
| Custom generic | `positive_values` | `dim_listings_cleansed.minimum_nights` |
| Custom generic | `minimum_row_count(min_row_count=1000)` (severity warn) | `dim_listings_cleansed` |
| Singular | `dim_listings_minimum_nights` | no listing with minimum_nights < 1 |
| Singular | `consistent_created_at` | no review earlier than its listing's `created_at` |
| Contract | `dim_hosts_cleansed` | column types + `not_null` constraints on host_id, host_name |
| Unit test | `unittest_fullmoon_matcher` | review on full_moon_date + 1 → `'full moon'` |

### 5.6 Macros and analyses
- `no_empty_strings(model)` builds a predicate that every string column is NOT NULL and not `''`.
- `select_positive_values(model, column)` is a helper that returns `SELECT * ... WHERE col > 0`.
- `analyses/full_moon_no_sleep.sql` counts reviews by `is_full_moon` × `review_sentiment`. It is compiled only, never materialized.

### 5.7 Documentation
The `overview.md` (`__overview__`) and `docs.md` doc blocks, plus the descriptions in `schema.yml`, feed `dbt docs`. Screenshots are in `Snowflake_Airbnb_dbt_Details/`.

---

## 6. Semantic View: `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW`

The definition is exported to `Snowflake_Airbnb_Semantic_View/AIRBNB_SEMANTIC_VIEW 12_6_2026, 9_49 AM.yaml`. It uses `execute_as: OWNER` and extensions `CA` and `AI`.

**Logical tables (8):** DIM_HOSTS_CLEANSED, DIM_LISTINGS_CLEANSED, DIM_LISTINGS_W_HOSTS, FCT_REVIEWS, MART_FULLMOON_REVIEWS, SCD_RAW_HOSTS, SCD_RAW_LISTINGS, SEED_FULL_MOON_DATES.

**Relationships (all many_to_one, left_outer):**
- LISTINGS_TO_HOSTS: DIM_LISTINGS_CLEANSED.HOST_ID → DIM_HOSTS_CLEANSED
- REVIEWS_TO_LISTINGS: FCT_REVIEWS.LISTING_ID → DIM_LISTINGS_CLEANSED
- REVIEWS_TO_LISTINGS_W_HOSTS: FCT_REVIEWS.LISTING_ID → DIM_LISTINGS_W_HOSTS
- FULLMOON_TO_LISTINGS: MART_FULLMOON_REVIEWS.LISTING_ID → DIM_LISTINGS_CLEANSED

**Metrics:**
| Table | Metric | Expression |
| --- | --- | --- |
| Hosts | HOST_COUNT / SUPERHOST_COUNT | `COUNT(DISTINCT HOST_ID)` / distinct where `IS_SUPERHOST='t'` |
| Listings | AVG_PRICE, TOTAL_PRICE, LISTING_COUNT | `AVG(PRICE)`, `SUM(PRICE)`, `COUNT(DISTINCT LISTING_ID)` |
| Reviews | TOTAL / POSITIVE / NEUTRAL / NEGATIVE_REVIEWS | `COUNT(REVIEW_ID)`, `COUNT_IF(sentiment=...)` |
| Full moon | FULLMOON_TABLE_REVIEWS, FULL_MOON_REVIEWS | `COUNT(REVIEW_ID)`, `COUNT_IF(IS_FULL_MOON='full moon')` |

**Verified query:** `REVIEWS_BY_SENTIMENT_AND_FULL_MOON` (sentiment × full moon counts).

**Tableau:** `AIRBNB_SEMANTIC_VIEW.tds` is a Tableau data source (schema 18.1, Tableau Desktop 2025.2) that connects to `AIRBNB.DEV` on `COMPUTE_WH`. Columns that share a name across tables are excluded from the TDS.

**Grants:** `REPORTER` has `SELECT` and `REFERENCES` on the semantic view.

---

## 7. Cortex Agent: `AIRBNB.DEV.AIRBNB_AGENT` ("Airbnb Analyst")

The spec is in `Snowflake_Airbnb_Agent/AIRBNB_AGENT.agent.yaml`.
- **Model orchestration:** `auto`.
- **Response instructions:** be concise; show prices in dollars; use tables for multi-row results; show superhost `t`/`f` as Yes/No.
- **Tool:** `airbnb_analyst` (`cortex_analyst_text_to_sql`) runs against `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` on warehouse `COMPUTE_WH`.
- **Sample questions:** sentiment × full moon, average price by room type, superhost count, room types with the most positive reviews.
- **Access:** `USAGE` granted to `TRANSFORM` and `REPORTER`. `REPORTER` also has `USAGE` on `SNOWFLAKE_INTELLIGENCE_OBJECT_DEFAULT`, so the agent appears in Snowflake Intelligence/CoWork.
- **Evaluation:** `AIRBNB.DEV.AIRBNB_AGENT_EVAL_DATASET` holds 10 rows of `INPUT_QUERY` with `EXPECTED_OUTPUT.ground_truth_output`, for example "How many reviews in total?" → 409,698. The eval config is on `@AIRBNB.DEV.EVAL_CONFIG_STAGE/cortex_project/airbnb_agent_eval.resolved.yaml`.
- **Example answer** (screenshot): Hotel room $188.18 (165 listings), Entire home/apt $93.76 (9,890), Private room $47.41 (7,233), Shared room $45.53 (211).

---

## 8. Business Ontology (`Snowflake_Airbnb_Ontology/`)

`build_ontology.py` uses `rdflib` to produce:
- `airbnb_business_ontology.ttl`: OWL 2 / Turtle with classes for each entity (Review, FullMoonReview ⊂ Review, Listing, ListingWithHost ⊂ Listing, Host, ListingVersion, HostVersion, FullMoonDate), enumerations (Sentiment, RoomType, MoonPhase), relationships (isReviewOf, isHostedBy, isVersionOf*, occursAfterFullMoon), a Metric catalog and seven Business Rules.
- `airbnb_business_ontology.html`: a standalone page with KPIs, an SVG ER diagram, entity cards, a glossary and the business rules.

> Row counts and metric values are **hard-coded** in the script (409,698 reviews, 17,499 listings, 14,111 hosts, 1,920 superhosts, 272 moon dates). Re-check them against Snowflake before regenerating.

**Business rules captured:** price is a nightly rate in USD and 0-priced listings exist; the superhost flag `t`/`f` is shown as Yes/No; the current SCD row has `DBT_VALID_TO IS NULL`; never join SCD tables to reviews for counts; a full-moon review is one written the day after a full moon; there are 0 orphan reviews or listings; sentiment ∈ {positive, neutral, negative}.

---

## 8a. Preset Dashboard (`Preset_Dashboard/`)

`Airbnb_Dashboard.pdf` is a one-page export of the Preset dashboard containing a single chart, **Airbnb_Preset_Report**.

| Property | Value |
| --- | --- |
| BI tool | Preset (managed Apache Superset) |
| Snowflake login | `PRESET_NEW` (SERVICE user, default role `REPORTER`, warehouse `COMPUTE_WH`, has a PAT). The older `PRESET` user defaults to ACCOUNTADMIN and has never logged in. |
| Dataset | `AIRBNB.DEV.MART_FULLMOON_REVIEWS` (inferred from the chart's dimensions, and it matches the `full_moon_no_sleep` analysis) |
| Chart | Grouped bar chart: X = `is_full_moon`, series = `review_sentiment`, metric = `COUNT(*)` |
| Question answered | "Do people sleep worse, and so review more negatively, after a full moon?" |

The equivalent SQL (identical to `analyses/full_moon_no_sleep.sql`) and the live values:
```sql
SELECT is_full_moon, review_sentiment, COUNT(*) AS reviews
FROM AIRBNB.DEV.MART_FULLMOON_REVIEWS GROUP BY 1, 2 ORDER BY 1, 2;
```
| is_full_moon | positive | neutral | negative | total | % negative |
| --- | --- | --- | --- | --- | --- |
| full moon | 7,877 | 4,903 | 1,070 | 13,850 | 7.7% |
| not full moon | 224,678 | 142,352 | 28,818 | 395,848 | 7.3% |

**Insight:** the sentiment mix is almost identical (positive about 57% in both groups). Negative reviews are only about 0.4 percentage points higher after a full moon, which is no meaningful full-moon effect. The same breakdown is available through the agent's first sample question and the semantic view's verified query.

**dbt exposure (from the course, not yet in the project).** Add `models/dashboard.yml` so the dashboard appears in dbt lineage:
```yaml
exposures:
  - name: executive_dashboard
    label: Executive Dashboard
    type: dashboard
    maturity: low
    url: <your Preset dashboard URL>
    description: Executive Dashboard about Airbnb listings and hosts
    depends_on:
      - ref('dim_listings_w_hosts')
      - ref('mart_fullmoon_reviews')
    owner:
      name: Vinay Kumar
      email: viinaykumaar1@gmail.com
```

---

## 8b. Streamlit app: `AIRBNB.DEV.AIRBNB_INSIGHTS_APP` ("Airbnb Insights")

This Streamlit in Snowflake app combines the semantic view, the Cortex Agent and the business ontology in one UI. The source is in `airbnb-insights-app/`, and screenshots plus a PDF export are in `Snowflake_Streamlit_App_Interactions/`. The `snowflake.yml` header says it was created with *streamlit-in-workspaces* (skill version 1.0.0).

### 8b.1 Deployment definition (`snowflake.yml`, `definition_version: 2`)
| Property | Value |
| --- | --- |
| Entity / type | `streamlit_app` / `streamlit` |
| Identifier | `AIRBNB.DEV.AIRBNB_INSIGHTS_APP` |
| Title | Airbnb Insights |
| Query warehouse | `COMPUTE_WH` |
| Compute pool | `SYSTEM_COMPUTE_POOL_CPU` |
| Runtime | `SYSTEM$ST_CONTAINER_RUNTIME_PY3_11` (container runtime, Python 3.11) |
| Main file | `streamlit_app.py` |
| Artifacts | `pyproject.toml`, `.streamlit/config.toml`, `streamlit_app.py`, `app_pages/{dashboard,agent_chat,ontology}.py`, `data/ontology.json`, `data/airbnb_business_ontology.ttl` |
| Dependencies (`pyproject.toml`) | `streamlit[snowflake]>=1.54.0`, uv constraint `numba>=0.56.0`. If PyPI is unreachable (no External Access Integration), the app falls back to the pre-installed Streamlit. |
| URL (from the PDF export) | `https://app.snowflake.com/us-east-1/wfc57449/#/streamlit-apps/AIRBNB.DEV.AIRBNB_INSIGHTS_APP` |

`output/bundle/streamlit/streamlit_app/` contains a copy of the artifacts made by the deploy step. It is generated, so edit the files at the top level instead.

### 8b.2 Navigation (`streamlit_app.py`)
`st.navigation(position="top")` defines three pages, uses a wide layout, and has the page icon `:material/home_work:`.

| Page | File | Purpose |
| --- | --- | --- |
| Dashboard (default) | `app_pages/dashboard.py` | KPIs, sentiment, prices, reviews per year and top hosts, filterable by room type |
| Ask the Agent | `app_pages/agent_chat.py` | Chat with the Cortex Agent; shows the answer, a result table and the generated SQL |
| Business Ontology | `app_pages/ontology.py` | ER diagram, entities, relationships, metrics, glossary, business rules and the OWL download |

### 8b.3 Dashboard page
- **Data source:** every query runs against `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` using the `SELECT AGG(<metric>) ... FROM <semantic view>` syntax.
- **Filter:** a room type select box (`All`, `Entire home/apt`, `Private room`, `Shared room`, `Hotel room`). It is applied as `WHERE (? = 'All' OR DIM_LISTINGS_CLEANSED.ROOM_TYPE = ?)`, and the value is always **bound as a parameter**, never formatted into the SQL string.
- **Caching:** `@st.cache_data(ttl=3600)`. The **Refresh data** button clears the cache.

| Widget | Query (simplified) |
| --- | --- |
| 5 KPI cards | `AGG(TOTAL_REVIEWS), AGG(LISTING_COUNT), AGG(HOST_COUNT), AGG(SUPERHOST_COUNT), AGG(AVG_PRICE)` |
| Sentiment: full moon vs not (100% stacked bar, Altair) | `MART_FULLMOON_REVIEWS.IS_FULL_MOON`, `REVIEW_SENTIMENT`, `COUNT(REVIEW_ID)`; share computed in pandas |
| Average price by room type (bar) | `DIM_LISTINGS_CLEANSED.ROOM_TYPE`, `AGG(AVG_PRICE)`, `AGG(LISTING_COUNT)` |
| Reviews per year (area) | `YEAR(FCT_REVIEWS.REVIEW_DATE)`, `AGG(TOTAL_REVIEWS)` |
| Top 10 hosts by reviews (table) | `DIM_HOSTS_CLEANSED.HOST_ID / HOST_NAME / IS_SUPERHOST`, `AGG(TOTAL_REVIEWS)`, `AGG(LISTING_COUNT)`; `t/f` shown as Yes/No |

**Observed values** (from the screenshots and PDF, 2026-12-06):

| Room type | Reviews | Listings | Hosts | Superhosts | Avg nightly price |
| --- | --- | --- | --- | --- | --- |
| All | 409,698 | 17,499 | 14,111 | 1,920 | $74.91 |
| Entire home/apt | 261,075 | 9,890 | 7,964 | 1,178 | $93.76 |
| Hotel room | 4,378 | 165 | 50 | 9 | $188.18 |

The top 10 hosts by reviews (All) are Singer Hostel Berlin (8250486), Simon, Martin, Kristina, Stella, Alan & Kasia StayBearlin, Berlin Style Apartments, Martina & Charlotte (MaCha), Stéphanie and Katarina.

### 8b.4 Ask the Agent page
- **Call:** `SELECT SNOWFLAKE.CORTEX.DATA_AGENT_RUN(?, ?)` with the agent name `AIRBNB.DEV.AIRBNB_AGENT` and a JSON body (`messages` with the full chat history, `stream: false`). Both arguments are bound as parameters.
- **Parsing:** `text` items become the answer. From `tool_result` items it extracts `sql` and the `result_set` (turned into a DataFrame).
- **UI:** example questions ("How many reviews are there by sentiment, split by full moon vs not?", "Do superhosts charge more than regular hosts?", "Which 5 hosts have the most reviews?"), a **New conversation** reset button, and a "SQL generated by the agent" expander. If the call fails, the error is shown in the chat instead of crashing the app.
- **Example answer** (screenshot): of 409,698 reviews, 13,850 were written after a full moon. The full-moon group is 56.9% positive / 35.4% neutral / 7.7% negative, versus 56.8% / 36.0% / 7.3% for the rest, so there is no real full-moon effect. This matches §8a.

### 8b.5 Business Ontology page
- **Data:** loads `data/ontology.json` (entities, relationships, value_sets, metrics, rules) and `data/airbnb_business_ontology.ttl`.
- **Download:** the **Download OWL ontology (.ttl)** button (`text/turtle`).
- **ER diagram:** a Graphviz chart. Solid lines are joins in the semantic view, dashed lines are logical-only links (e.g. `isVersionOfListing`, `isVersionOfHost`, `occursAfterFullMoon`), and dotted lines are specialisation ("is a"). The colours are: facts blue, master entities green, reference data yellow.
- **Tabs:**
  - **Entities:** definition, rows, key, source table, synonyms and attribute table.
  - **Relationships:** shows "Join" vs "Logical only", plus value sets.
  - **Metrics.**
  - **Glossary & rules:** searchable glossary plus the business rules.

> `data/` is a **copy** of the ontology output, and `ontology.json` is not produced by `build_ontology.py`. When the ontology is regenerated (RUNBOOK §3.5), update both data files in the app and redeploy.

---

## 9. Key business numbers (current)

| Metric | Value |
| --- | --- |
| Reviews | 409,698 (positive 232,555 · neutral 147,255 · negative 29,888) |
| Full-moon reviews | 13,850 |
| Listings | 17,499 |
| Hosts / Superhosts | 14,111 / 1,920 (13.6%) |
| Reviews with NULL comments dropped | 587 |

---

## 10. Observations and recommendations

1. **Secrets in the project folder.** `airbnb/profiles.yml` holds the private key and passphrase, and `.gitignore` does **not** exclude it. Move it to `~/.dbt/profiles.yml` or use `env_var('DBT_PRIVATE_KEY')`, and add `profiles.yml` to `.gitignore`.
2. **Orphan table** `DEV.ZZZ_MART_FULL_MOON_REVIEWS` is not produced by any model. It is probably left over from an earlier model name. Drop it after confirming nothing depends on it.
3. **Stale failure table** `DEV__TEST_FAILURES.MINIMUM_ROW_COUNT_DIM_LISTINGS_CLEANSED_100000000` is from an earlier experiment with a threshold of 100,000,000. It is safe to drop.
4. **Over-privileged accounts.** The unused `PRESET` user defaults to `ACCOUNTADMIN`, although `Course_Resources.md` creates it with `DEFAULT_ROLE=REPORTER`, so it has drifted from the course setup. Preset actually connects as `PRESET_NEW`/`REPORTER`; disable or drop `PRESET`. The Tableau `.tds` also uses `ACCOUNTADMIN`; switch it to `REPORTER`. The semantic view and agent are owned by `ACCOUNTADMIN`; consider transferring ownership to `TRANSFORM`.
5. **Freshness threshold.** `warn_after: 1 hour` on reviews will warn on almost every run unless loads happen hourly. Set it to match the real load cadence.
6. **Incremental key.** `review_date > max(review_date)` will miss late-arriving reviews that have the same or an older timestamp. If that matters, use a lookback window plus `unique_key='review_id'` with a merge strategy.
7. **Folder vs model config.** `dim_listings_cleansed` is a view even though `dim/` defaults to table. This is intentional in the model file, but worth documenting so nobody "fixes" it.
8. **README.md** is still the dbt starter text. Point it to this guide.
9. **`threads: 1`.** Raise it to 4–8 for faster builds; the DAG has parallel branches. The course also requires `threads: 4` for microbatch, which hangs with 1 thread.
10. **Streamlit ontology data is duplicated.** `airbnb-insights-app/data/` holds copies of the ontology files, and its KPI counts are hard-coded. Copy them from `Snowflake_Airbnb_Ontology/` (or generate `ontology.json` from `build_ontology.py`) so the two stay in sync.
11. **Streamlit app cache.** Dashboard queries are cached for 1 hour, so after a dbt run, users must click **Refresh data** to see new numbers.
12. **`output/bundle/`** is a deploy artifact inside the source folder. Consider git-ignoring it.

---

## 11. Course alignment (`Course_Resources.md`)

`Course_Resources.md` is the reference for the "Complete dbt Bootcamp" course this project follows. Course repo: https://github.com/zoltanctoth/complete-dbt-bootcamp-zero-to-hero

### 11.1 Setup provenance
| Topic | Course instruction | This project |
| --- | --- | --- |
| Snowflake setup | Automated (https://dbtsetup.nordquant.com/) or manual SQL | Done; roles, users and RAW tables match the course script |
| Source data | `s3://dbt-datasets/{listings,reviews,hosts}.csv` via `COPY INTO` | RAW tables loaded (17,499 / 410,285 / 14,111) |
| Seed | `https://dbt-datasets.s3.us-east-2.amazonaws.com/seed_full_moon_dates.csv` | `seeds/seed_full_moon_dates.csv` (272 rows) |
| Users | `dbt` (TRANSFORM) and `preset` (REPORTER), both key-pair SERVICE users | `DBT` ✔; `PRESET` exists but its default role was changed to ACCOUNTADMIN; Preset now uses `PRESET_NEW` |
| REPORTER grants | SELECT on all and future tables in `AIRBNB.DEV`, ALL on the warehouse | Granted per object by the dbt `+grants` config; warehouse grants are USAGE/OPERATE/MONITOR/MODIFY |
| Python env | `uv sync` from the student repo | dbt-core 1.11.7 (per `run_results.json`) |
| Project init | `dbt init --skip-profile-setup airbnb` + downloaded `profiles.yml` | ✔ |
| Overview image | Course points to the S3 URL | Project uses the local `assets/input_schema.png` (better: it works offline) |

### 11.2 Course chapters implemented in `Final/airbnb`
Models (src/dim/fct/mart), ephemeral src, incremental `fct_reviews` with surrogate key, sources and freshness, seeds, snapshots (`hard_deletes: invalidate`), generic, singular and custom generic tests, store_failures, unit tests, contracts and constraints, the `dbt_utils` package, macros (`no_empty_strings`, `select_positive_values`), test parameters and severity, documentation (doc blocks, overview, assets), analyses, hooks (audit_log), and grants.

### 11.3 Course chapters NOT yet implemented (gap list)
| Course topic | What to add | Benefit |
| --- | --- | --- |
| Exposures | `models/dashboard.yml` (see §8a) | Preset dashboard visible in lineage |
| dbt-expectations | Add `metaplane/dbt-expectations` to `packages.yml`, plus tests in schema/sources | Richer data-quality checks |
| Logging and variables macros | `macros/logging.sql` (`learn_logging`), `macros/variables.sql` (`learn_variables`), `vars: user_name:` in `dbt_project.yml` | Training/debugging aids |
| `event_time` and `--sample` | `event_time='created_at'` on `dim_listings_cleansed`; `event_time='review_date'` on `fct_reviews` | Sampled dev builds, needed for microbatch |
| Tags and selectors | `fct: +tags: ['fact']`; `selectors.yml` with `dim_except_listings_w_hosts` | Targeted runs |
| Python models | `dim_long_term_listings.py` (minimum_nights ≥ 30), `dim_fullmoon.py` (German holidays via the `holidays` package) | Snowpark-based models |
| Orchestrator-friendly incremental | `start_date`/`end_date` var branch in `fct_reviews` | Backfills by window (Dagster/Airflow) |
| Dagster | `dagster-dbt project scaffold ... --dbt-project-dir=airbnb` + schedules | Scheduling and asset UI |
| Microbatch | `mart_fullmoon_reviews` → `incremental`, `microbatch`, `batch_size='year'`, `begin='2009-06-20'`, `full_refresh=false` | Scalable incremental mart |
| Model versions | `dim_hosts_cleansed_v2` (`'N/A'` instead of `'Anonymous'`), `versions:` block with `deprecation_date: 2030-01-01`, `latest_version: 2`; pin `ref('dim_hosts_cleansed', v=2)` | Safe breaking changes |
| Targets and env vars | `prod` output; `_prod_profiles/profiles.yml` with `env_var(...)`; `set-env.ps1` | Separate DEV/PROD and no secrets in files (also fixes §10.1) |
| Custom schemas | `schema='mart'` + `macros/generate_schema_name.sql` | Organized PROD schemas |
| Schema cleanup | `macros/drop_dev_schemas.sql` (`dbt run-operation drop_dev_schemas`) | Tidy dev environments |
| State, retry, defer, Slim CI | `dbt retry`, `--state target-prod -s state:modified --defer`; reference repo `zoltanctoth/dbt-reference-production-repo` | Fast CI builds |
| dbt Power User / AI-built models | `models/intermediate/*` and `int_host_performance` (per-host listing counts, price stats, room type mix, portfolio_size, host_status, host_tenure, dominant_room_type) | Host-level analytics; could extend the semantic view |

Notes:
- `dim_hosts_cleansed` in the project is a **table** with a contract. The course's early lesson version is a view; it switches to a table when contracts are introduced. The project follows the later version.
- Adding microbatch or versioned models changes the base table names and structure, so redeploy the semantic view and re-run the agent eval afterwards (RUNBOOK §3).
