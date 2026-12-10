# Snowflake + dbt + Snowflake Semantic View + Snowflake Cortex AI Agent + Snowflake Business Ontology + Streamlit App

This is an end-to-end analytics project on Snowflake Database, built on the sample **Airbnb (Berlin)** dataset from the *Complete dbt Bootcamp* course. Raw data is modelled and tested with **dbt**, exposed through a **Snowflake Semantic View**, queried in plain English by a **Cortex Agent**, described by a **Business Ontology (OWL)**, and presented in a **Streamlit in Snowflake** app, a **Preset** dashboard and a **Tableau** data source.

| Layer | Object / artifact | Folder |
| --- | --- | --- |
| Transformation | dbt project `airbnb` (dbt-core 1.11.7, dbt-snowflake, dbt_utils 1.3.0) | [`airbnb/`](airbnb) |
| Semantic layer | `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` | [`Snowflake_Airbnb_Semantic_View/`](Snowflake_Airbnb_Semantic_View), [`Airbnb_Semantic_View_Details/`](Airbnb_Semantic_View_Details) |
| AI agent | `AIRBNB.DEV.AIRBNB_AGENT` ("Airbnb Analyst") | [`Snowflake_Airbnb_Agent/`](Snowflake_Airbnb_Agent), [`Snowflake_Airbnb_Agent_Interactions/`](Snowflake_Airbnb_Agent_Interactions) |
| Ontology | OWL/Turtle + HTML business ontology | [`Snowflake_Airbnb_Ontology/`](Snowflake_Airbnb_Ontology) |
| App | Streamlit app `AIRBNB.DEV.AIRBNB_INSIGHTS_APP` ("Airbnb Insights") | [`airbnb-insights-app/`](airbnb-insights-app), [`Snowflake_Streamlit_App_Interactions/`](Snowflake_Streamlit_App_Interactions) |
| BI | Preset dashboard, Tableau `.tds` | [`Preset_Dashboard/`](Preset_Dashboard), [`Snowflake_Airbnb_Semantic_View/`](Snowflake_Airbnb_Semantic_View) |
| Docs | Design guide, operations runbook, course reference | [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md), [`RUNBOOK.md`](RUNBOOK.md), [`Course_Resources.md`](Course_Resources.md) |

---

## Table of contents
1. [Architecture](#1-architecture)
2. [Repository layout](#2-repository-layout)
3. [Snowflake environment](#3-snowflake-environment)
4. [Source data](#4-source-data)
5. [dbt project](#5-dbt-project)
6. [Semantic View](#6-semantic-view)
7. [Cortex Agent](#7-cortex-agent)
8. [Business Ontology](#8-business-ontology)
9. [Streamlit app](#9-streamlit-app-airbnb-insights)
10. [BI: Preset and Tableau](#10-bi-preset-and-tableau)
11. [Key results](#11-key-results)
12. [Quick start](#12-quick-start)
13. [Operations](#13-operations)
14. [Security notes and known issues](#14-security-notes-and-known-issues)
15. [Screenshots index](#15-screenshots-index)
16. [References](#16-references)

---

## 1. Architecture

### 1.1 End-to-end flow

```mermaid
flowchart LR
    S3[("s3://dbt-datasets<br/>listings / hosts / reviews CSV")] -->|COPY INTO| RAW

    subgraph SF["Snowflake account NTFFGXF-DMC00725 · warehouse COMPUTE_WH"]
        subgraph RAW["AIRBNB.RAW"]
            RL[RAW_LISTINGS]
            RH[RAW_HOSTS]
            RR[RAW_REVIEWS]
        end
        subgraph DEV["AIRBNB.DEV (dbt target)"]
            DIMS[DIM_* / FCT_REVIEWS / MART_FULLMOON_REVIEWS]
            SCD[SCD_RAW_LISTINGS / SCD_RAW_HOSTS]
            SEED[SEED_FULL_MOON_DATES]
            SV{{AIRBNB_SEMANTIC_VIEW}}
            AG[[AIRBNB_AGENT<br/>Cortex Agent]]
            APP[/AIRBNB_INSIGHTS_APP<br/>Streamlit/]
        end
        TF[("AIRBNB.DEV__TEST_FAILURES")]
    end

    DBT["dbt (role TRANSFORM, user DBT, key-pair)"] -. builds .-> DEV
    DBT -. failing rows .-> TF
    RAW --> DIMS
    RAW --> SCD
    DIMS --> SV
    SCD --> SV
    SEED --> SV
    SV --> AG
    SV --> APP
    AG --> APP
    SV --> TAB[Tableau .tds]
    SV --> ONT[Business Ontology<br/>TTL / HTML]
    ONT --> APP
    DIMS --> PRE[Preset dashboard<br/>user PRESET_NEW / role REPORTER]
    AG --> SI[Snowflake Intelligence]
```

### 1.2 Layered view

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
     AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW (8 tables, 4 relationships, 11 metrics)
        │              │             │                 │
        ▼              ▼             ▼                 ▼
  AIRBNB_AGENT    Tableau (.tds)  Ontology       AIRBNB_INSIGHTS_APP
  (Snowflake      Desktop 2025.2  (TTL/HTML)     Dashboard · Ask the Agent ·
   Intelligence)                                  Business Ontology
```

### 1.3 Request flow inside the Streamlit app

```mermaid
sequenceDiagram
    actor U as User
    participant A as Streamlit app (AIRBNB_INSIGHTS_APP)
    participant SV as AIRBNB_SEMANTIC_VIEW
    participant AG as AIRBNB_AGENT
    participant CA as Cortex Analyst (text-to-SQL)
    participant WH as COMPUTE_WH

    U->>A: Dashboard, room type filter
    A->>SV: SELECT AGG(metric) ... WHERE (? = 'All' OR ROOM_TYPE = ?)
    SV->>WH: execute
    WH-->>A: KPIs / charts (cached 1 h)

    U->>A: Ask the Agent: question
    A->>AG: SNOWFLAKE.CORTEX.DATA_AGENT_RUN(agent, JSON messages)
    AG->>CA: tool airbnb_analyst
    CA->>SV: generated SQL
    SV->>WH: execute
    WH-->>AG: result set
    AG-->>A: text + SQL + result_set
    A-->>U: answer, table, "SQL generated by the agent"
```

---

## 2. Repository layout

```
.
├── README.md                                # this file
├── PROJECT_GUIDE.md                         # full design reference
├── RUNBOOK.md                               # setup, daily runs, deploys, troubleshooting, recovery
├── Course_Resources.md                      # course reference (setup SQL, lessons, prod topics)
├── .vscode/settings.json                    # DuckDB viewer for csv/parquet/xlsx
│
├── airbnb/                                  # dbt project
│   ├── dbt_project.yml                      # hooks, grants, materializations, test-failure schema
│   ├── profiles.yml                         # Snowflake connection (key-pair) – CONTAINS SECRETS, see §14
│   ├── packages.yml / package-lock.yml      # dbt_utils 1.3.0
│   ├── models/
│   │   ├── sources.yml                      # airbnb.listings / hosts / reviews + freshness
│   │   ├── schema.yml                       # docs, tests, contract
│   │   ├── docs.md · overview.md            # doc blocks for dbt docs
│   │   ├── src/   src_listings · src_hosts · src_reviews        (ephemeral)
│   │   ├── dim/   dim_hosts_cleansed · dim_listings_cleansed · dim_listings_w_hosts
│   │   ├── fct/   fct_reviews                                   (incremental)
│   │   └── mart/  mart_fullmoon_reviews · unit_tests.yml
│   ├── snapshots/  raw_listings_snapshot.yml · raw_hosts_snapshot.yml  (SCD2)
│   ├── seeds/      seed_full_moon_dates.csv (272 dates)
│   ├── tests/      consistent_created_at · dim_listings_minimum_nights · generic/{minimum_row_count, positive_values}
│   ├── macros/     no_empty_strings · select_positive_values
│   ├── analyses/   full_moon_no_sleep.sql
│   └── assets/     input_schema.png
│
├── Snowflake_Airbnb_dbt_Details/            # dbt-dag.png, dbt_tables_data_lineage.PNG, dbt_web_ui_details.PNG
├── Snowflake_Airbnb_Semantic_View/          # semantic view YAML export + Tableau AIRBNB_SEMANTIC_VIEW.tds
├── Airbnb_Semantic_View_Details/            # Semantic_View_Creation.md + Snowsight screenshots
├── Snowflake_Airbnb_Agent/                  # AIRBNB_AGENT.agent.yaml
├── Snowflake_Airbnb_Agent_Interactions/     # agent chats, visualizations, funnel report
├── Snowflake_Airbnb_Ontology/               # build_ontology.py → .ttl + .html, screenshot
├── airbnb-insights-app/                     # Streamlit in Snowflake app
│   ├── snowflake.yml                        # Snowflake CLI project definition (v2)
│   ├── pyproject.toml                       # Python ≥ 3.11, streamlit[snowflake] ≥ 1.54.0
│   ├── streamlit_app.py                     # navigation (3 pages)
│   ├── app_pages/ dashboard.py · agent_chat.py · ontology.py
│   └── data/      ontology.json · airbnb_business_ontology.ttl
├── Snowflake_Streamlit_App_Interactions/    # app screenshots + PDF export
└── Preset_Dashboard/                        # Airbnb_Dashboard.pdf
```

---

## 3. Snowflake environment

| Item | Value |
| --- | --- |
| Account | `NTFFGXF-DMC00725` |
| Warehouse | `COMPUTE_WH` (X-Small, auto-suspend 60 s) |
| Database | `AIRBNB` |
| Schemas | `RAW` (sources), `DEV` (dbt target + AI objects), `DEV__TEST_FAILURES` (stored test failures) |
| Roles | `TRANSFORM` builds and owns the dbt objects; `REPORTER` is read-only and also gets agent and app usage |
| Users | `DBT` (service user, key-pair, role TRANSFORM), `PRESET_NEW` (service user, role REPORTER, used by Preset) |

```mermaid
flowchart LR
    DBTU([User DBT]) --> TR[Role TRANSFORM]
    PRE([User PRESET_NEW]) --> REP[Role REPORTER]
    TR -->|ALL| DB[(AIRBNB)]
    TR -->|SELECT via +grants| MODELS[dbt models]
    REP -->|SELECT via +grants| MODELS
    REP -->|SELECT, REFERENCES| SV{{AIRBNB_SEMANTIC_VIEW}}
    REP -->|USAGE| AG[[AIRBNB_AGENT]]
    REP -->|USAGE| APP[/AIRBNB_INSIGHTS_APP/]
    TR & REP -->|USAGE| WH[COMPUTE_WH]
```

### Objects and row counts (checked 2026-12-06)

| Object | Type | Rows |
| --- | --- | --- |
| RAW.RAW_LISTINGS / RAW_HOSTS / RAW_REVIEWS | tables | 17,499 / 14,111 / 410,285 |
| DEV.DIM_HOSTS_CLEANSED | table (contract) | 14,111 |
| DEV.DIM_LISTINGS_CLEANSED | view | 17,499 |
| DEV.DIM_LISTINGS_W_HOSTS | table | 17,499 |
| DEV.FCT_REVIEWS | incremental | 409,698 (587 NULL-comment reviews dropped) |
| DEV.MART_FULLMOON_REVIEWS | table | 409,698 |
| DEV.SEED_FULL_MOON_DATES | seed | 272 |
| DEV.SCD_RAW_LISTINGS / SCD_RAW_HOSTS | snapshots | 17,500 / 14,112 |
| DEV.AUDIT_LOG | hook table | one row per model per run |
| DEV.AIRBNB_SEMANTIC_VIEW | semantic view | — |
| DEV.AIRBNB_AGENT | Cortex Agent | — |
| DEV.AIRBNB_AGENT_EVAL_DATASET | table | 10 Q/A pairs |
| DEV.AIRBNB_INSIGHTS_APP | Streamlit app | — |

---

## 4. Source data

The data is loaded from the public bucket `s3://dbt-datasets/`. The column layout is in [`airbnb/assets/input_schema.png`](airbnb/assets/input_schema.png).

| dbt source | Table | Columns |
| --- | --- | --- |
| `airbnb.listings` | `RAW.RAW_LISTINGS` | id, listing_url, name, room_type, minimum_nights, host_id, price (string, e.g. `$80.00`), created_at, updated_at |
| `airbnb.hosts` | `RAW.RAW_HOSTS` | id, name, is_superhost (`t`/`f`), created_at, updated_at |
| `airbnb.reviews` | `RAW.RAW_REVIEWS` | listing_id, date, reviewer_name, comments, sentiment |
| seed | `seed_full_moon_dates.csv` | full_moon_date (272 rows) |

**Freshness:** `raw_reviews.date` warns after 1 hour and errors after 24 hours.

---

## 5. dbt project

### 5.1 Lineage (DAG)

```mermaid
flowchart LR
    subgraph sources
        L[(raw_listings)]
        H[(raw_hosts)]
        R[(raw_reviews)]
    end
    L --> SL[src_listings<br/>ephemeral]
    H --> SH[src_hosts<br/>ephemeral]
    R --> SR[src_reviews<br/>ephemeral]
    SL --> DLC[dim_listings_cleansed<br/>view]
    SH --> DHC[dim_hosts_cleansed<br/>table + contract]
    DLC --> DLW[dim_listings_w_hosts<br/>table]
    DHC --> DLW
    SR --> FR[fct_reviews<br/>incremental]
    FR --> MFR[mart_fullmoon_reviews<br/>table]
    SEED[(seed_full_moon_dates)] --> MFR
    L --> SCDL[scd_raw_listings<br/>snapshot]
    H --> SCDH[scd_raw_hosts<br/>snapshot]
    MFR -.-> AN[analysis:<br/>full_moon_no_sleep]
```

The rendered dbt DAG is in [`Snowflake_Airbnb_dbt_Details/dbt-dag.png`](Snowflake_Airbnb_dbt_Details/dbt-dag.png).

### 5.2 Project configuration (`dbt_project.yml`)

| Setting | Effect |
| --- | --- |
| `on-run-start` | `CREATE TABLE IF NOT EXISTS <schema>.audit_log (model_name, run_timestamp)` |
| `+post-hook` (all models) | Inserts `('{{ this }}', CURRENT_TIMESTAMP)` into `audit_log` |
| `+grants: select: [transform, reporter]` | Every model is readable by both roles |
| `+materialized` | `view` by default; `dim/` = `table`; `src/` = `ephemeral` |
| `data_tests: +store_failures: true, +schema: _test_failures` | Failing rows go to `DEV__TEST_FAILURES` |

### 5.3 Models

| Layer | Model | Materialization | Logic |
| --- | --- | --- | --- |
| src | `src_listings` | ephemeral | `id→listing_id`, `name→listing_name`, `price→price_str` |
| src | `src_hosts` | ephemeral | `id→host_id`, `name→host_name` |
| src | `src_reviews` | ephemeral | `date→review_date`, `comments→review_text`, `sentiment→review_sentiment` |
| dim | `dim_hosts_cleansed` | table, **contract enforced** | `NVL(host_name, 'Anonymous')` |
| dim | `dim_listings_cleansed` | **view** (overrides the folder default) | `minimum_nights 0 → 1`; `REPLACE(price_str,'$')::NUMBER(10,2)` |
| dim | `dim_listings_w_hosts` | table | listings LEFT JOIN hosts; `updated_at = GREATEST(l.updated_at, h.updated_at)` |
| fct | `fct_reviews` | **incremental**, `on_schema_change='fail'` | `review_id = dbt_utils.generate_surrogate_key(listing_id, review_date, reviewer_name, review_text)`; drops NULL text; incremental filter `review_date > max(review_date)` |
| mart | `mart_fullmoon_reviews` | table | LEFT JOIN seed on `TO_DATE(review_date) = full_moon_date + 1 day` → `is_full_moon` |

### 5.4 Snapshots (SCD Type 2)
`scd_raw_listings` and `scd_raw_hosts` use `strategy: timestamp`, `updated_at: updated_at`, `unique_key: id` and `hard_deletes: invalidate`. The current version of each row has `dbt_valid_to IS NULL`.

### 5.5 Tests

| Type | Test | Target |
| --- | --- | --- |
| Built-in generic | unique, not_null | `listing_id`, `host_id` |
| Built-in generic | relationships | `dim_listings_cleansed.host_id → dim_hosts_cleansed.host_id` |
| Built-in generic | accepted_values | `room_type` (4 values), `is_superhost` (`t`, `f`) |
| Custom generic | `positive_values` | `minimum_nights` |
| Custom generic | `minimum_row_count(1000)` (severity warn) | `dim_listings_cleansed` |
| Singular | `dim_listings_minimum_nights` | no listing with minimum_nights < 1 |
| Singular | `consistent_created_at` | no review earlier than its listing's `created_at` |
| Contract | `dim_hosts_cleansed` | column types + not_null constraints |
| Unit test | `unittest_fullmoon_matcher` | a review on full_moon_date + 1 → `'full moon'` |

### 5.6 Macros, analyses, docs
- **Macros:** `no_empty_strings(model)` is a predicate requiring every string column to be non-NULL and non-empty. `select_positive_values(model, column)` is a helper.
- **Analysis:** `full_moon_no_sleep.sql` breaks reviews down by full moon × sentiment.
- **Docs:** the `overview.md` and `docs.md` doc blocks feed `dbt docs`. The UI screenshot is in `Snowflake_Airbnb_dbt_Details/`.

---

## 6. Semantic View

`AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` is exported to [`Snowflake_Airbnb_Semantic_View/AIRBNB_SEMANTIC_VIEW 12_6_2026, 9_49 AM.yaml`](Snowflake_Airbnb_Semantic_View). It uses `execute_as: OWNER` and is owned by ACCOUNTADMIN. It has 8 logical tables, 38 dimensions, 19 time dimensions, 2 facts, 11 metrics, 4 relationships and 1 verified query. Full field-level detail is in [`Airbnb_Semantic_View_Details/Semantic_View_Creation.md`](Airbnb_Semantic_View_Details/Semantic_View_Creation.md).

### 6.1 Logical model

```mermaid
erDiagram
    DIM_HOSTS_CLEANSED ||--o{ DIM_LISTINGS_CLEANSED : "LISTINGS_TO_HOSTS (HOST_ID)"
    DIM_LISTINGS_CLEANSED ||--o{ FCT_REVIEWS : "REVIEWS_TO_LISTINGS (LISTING_ID)"
    DIM_LISTINGS_W_HOSTS ||--o{ FCT_REVIEWS : "REVIEWS_TO_LISTINGS_W_HOSTS (LISTING_ID)"
    DIM_LISTINGS_CLEANSED ||--o{ MART_FULLMOON_REVIEWS : "FULLMOON_TO_LISTINGS (LISTING_ID)"

    DIM_HOSTS_CLEANSED {
        number HOST_ID PK
        string HOST_NAME
        string IS_SUPERHOST
    }
    DIM_LISTINGS_CLEANSED {
        number LISTING_ID PK
        number HOST_ID
        string ROOM_TYPE
        number PRICE "fact"
    }
    DIM_LISTINGS_W_HOSTS {
        number LISTING_ID PK
        string HOST_IS_SUPERHOST
    }
    FCT_REVIEWS {
        string REVIEW_ID PK
        number LISTING_ID
        string REVIEW_SENTIMENT
        timestamp REVIEW_DATE
    }
    MART_FULLMOON_REVIEWS {
        string REVIEW_ID PK
        number LISTING_ID
        string IS_FULL_MOON
    }
    SCD_RAW_LISTINGS {
        string DBT_SCD_ID PK
    }
    SCD_RAW_HOSTS {
        string DBT_SCD_ID PK
    }
    SEED_FULL_MOON_DATES {
        date FULL_MOON_DATE
    }
```

All relationships are `many_to_one` with a `left_outer` join. `SCD_RAW_*` and `SEED_FULL_MOON_DATES` are not joined to any other table, so they can only be queried on their own.

### 6.2 Metrics

| Table | Metric | Expression |
| --- | --- | --- |
| DIM_HOSTS_CLEANSED | `HOST_COUNT` | `COUNT(DISTINCT HOST_ID)` |
| DIM_HOSTS_CLEANSED | `SUPERHOST_COUNT` | `COUNT(DISTINCT CASE WHEN IS_SUPERHOST='t' THEN HOST_ID END)` |
| DIM_LISTINGS_CLEANSED | `AVG_PRICE` / `TOTAL_PRICE` / `LISTING_COUNT` | `AVG(PRICE)` / `SUM(PRICE)` / `COUNT(DISTINCT LISTING_ID)` |
| FCT_REVIEWS | `TOTAL_REVIEWS` | `COUNT(REVIEW_ID)` |
| FCT_REVIEWS | `POSITIVE_` / `NEUTRAL_` / `NEGATIVE_REVIEWS` | `COUNT_IF(REVIEW_SENTIMENT = ...)` |
| MART_FULLMOON_REVIEWS | `FULLMOON_TABLE_REVIEWS` / `FULL_MOON_REVIEWS` | `COUNT(REVIEW_ID)` / `COUNT_IF(IS_FULL_MOON='full moon')` |

**Verified query:** `REVIEWS_BY_SENTIMENT_AND_FULL_MOON`, which counts reviews by full moon × sentiment.

**Query example:**
```sql
SELECT * FROM SEMANTIC_VIEW(AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW
  DIMENSIONS DIM_LISTINGS_CLEANSED.ROOM_TYPE
  METRICS DIM_LISTINGS_CLEANSED.AVG_PRICE, DIM_LISTINGS_CLEANSED.LISTING_COUNT);
```

---

## 7. Cortex Agent

`AIRBNB.DEV.AIRBNB_AGENT` ("Airbnb Analyst") is defined in [`Snowflake_Airbnb_Agent/AIRBNB_AGENT.agent.yaml`](Snowflake_Airbnb_Agent/AIRBNB_AGENT.agent.yaml).

```mermaid
flowchart LR
    Q[User question] --> AG[[AIRBNB_AGENT<br/>orchestration: auto]]
    AG -->|tool: airbnb_analyst<br/>cortex_analyst_text_to_sql| CA[Cortex Analyst]
    CA --> SV{{AIRBNB_SEMANTIC_VIEW}}
    SV --> WH[COMPUTE_WH]
    WH --> AG
    AG --> ANS[Answer: $ prices, tables,<br/>superhost t/f shown as Yes/No]
```

| Aspect | Value |
| --- | --- |
| Orchestration model | `auto` |
| Response instructions | Concise and data-driven; prices formatted as dollars; tables for multi-row results; superhost `t`/`f` shown as Yes/No |
| Tool | `airbnb_analyst` (`cortex_analyst_text_to_sql`) on `AIRBNB_SEMANTIC_VIEW`, warehouse `COMPUTE_WH` |
| Sample questions | Sentiment × full moon · average price by room type · how many superhosts · room types with the most positive reviews |
| Access | `USAGE` granted to `TRANSFORM` and `REPORTER`; visible in Snowflake Intelligence |
| Evaluation | `AIRBNB.DEV.AIRBNB_AGENT_EVAL_DATASET` (10 Q/A pairs), config on `@AIRBNB.DEV.EVAL_CONFIG_STAGE/cortex_project/airbnb_agent_eval.resolved.yaml` |

Screenshots of chats, charts and a funnel report are in [`Snowflake_Airbnb_Agent_Interactions/`](Snowflake_Airbnb_Agent_Interactions).

---

## 8. Business Ontology

[`Snowflake_Airbnb_Ontology/build_ontology.py`](Snowflake_Airbnb_Ontology/build_ontology.py) uses `rdflib` to generate:
- **`airbnb_business_ontology.ttl`**: OWL 2 / Turtle with classes, enumerations, relationships, a metric catalog and business rules.
- **`airbnb_business_ontology.html`**: a standalone page with KPIs, an ER diagram, entity cards, a glossary and the business rules.

```mermaid
flowchart LR
    LWH["Listing with Host<br/>(denormalised view)"] -. is a .-> L
    LH["Listing History<br/>(SCD2)"] -- isVersionOfListing --> L["Listing<br/>(master)"]
    HH["Host History<br/>(SCD2)"] -- isVersionOfHost --> H["Host<br/>(master)"]
    L == isHostedBy ==> H
    R["Review<br/>(fact / event)"] == isReviewOf ==> L
    FMR["Full Moon Review<br/>(enriched fact)"] -. is a .-> R
    FMR -- occursAfterFullMoon --> FMD["Full Moon Date<br/>(reference)"]
```
Thick lines are joins in the semantic view, normal lines are logical-only links, and dotted lines are specialisation.

**Enumerations:** Sentiment {positive, neutral, negative} · RoomType {Entire home/apt, Private room, Shared room, Hotel room} · MoonPhase {full moon, not full moon}.

**Business rules:**
- Price is a nightly rate in USD, and some listings have a price of 0.
- The superhost flag `t`/`f` is shown as Yes/No.
- The current SCD row has `DBT_VALID_TO IS NULL`.
- Never join SCD tables to reviews when counting.
- A full-moon review is one written the day after a full moon.
- There are no orphan reviews or listings.

> Counts are hard-coded in the script. Re-check them against Snowflake before regenerating.

---

## 9. Streamlit app ("Airbnb Insights")

`AIRBNB.DEV.AIRBNB_INSIGHTS_APP` is a Streamlit in Snowflake app with three pages, deployed from [`airbnb-insights-app/`](airbnb-insights-app).

| Deployment (`snowflake.yml`) | Value |
| --- | --- |
| Query warehouse | `COMPUTE_WH` |
| Compute pool | `SYSTEM_COMPUTE_POOL_CPU` |
| Runtime | `SYSTEM$ST_CONTAINER_RUNTIME_PY3_11` |
| Main file | `streamlit_app.py` |
| Dependencies | `streamlit[snowflake]>=1.54.0` (falls back to the pre-installed version without an External Access Integration) |

```mermaid
flowchart TB
    NAV[streamlit_app.py<br/>st.navigation top] --> D[Dashboard<br/>app_pages/dashboard.py]
    NAV --> C[Ask the Agent<br/>app_pages/agent_chat.py]
    NAV --> O[Business Ontology<br/>app_pages/ontology.py]
    D -->|AGG metric SQL, bound params,<br/>cache 1 h| SV{{AIRBNB_SEMANTIC_VIEW}}
    C -->|SNOWFLAKE.CORTEX.DATA_AGENT_RUN| AG[[AIRBNB_AGENT]]
    O -->|reads| J[(data/ontology.json<br/>data/airbnb_business_ontology.ttl)]
```

| Page | Features |
| --- | --- |
| **Dashboard** | Room type filter (bound as a parameter, never formatted into the SQL); 5 KPI cards (reviews, listings, hosts, superhosts, average price); sentiment share for full moon vs not; average price by room type; reviews per year; top 10 hosts by reviews; **Refresh data** button |
| **Ask the Agent** | Chat with full history; example questions; shows the answer text, the result table and a "SQL generated by the agent" expander; **New conversation** button; errors are shown in the chat |
| **Business Ontology** | Graphviz ER diagram; tabs for Entities, Relationships (join vs logical), Metrics and a searchable Glossary & rules; **Download OWL (.ttl)** button |

**Observed dashboard values:**

| Room type | Reviews | Listings | Hosts | Superhosts | Avg price |
| --- | --- | --- | --- | --- | --- |
| All | 409,698 | 17,499 | 14,111 | 1,920 | $74.91 |
| Entire home/apt | 261,075 | 9,890 | 7,964 | 1,178 | $93.76 |
| Hotel room | 4,378 | 165 | 50 | 9 | $188.18 |

**Deploy** (Snowflake CLI, run from `airbnb-insights-app/`):
```powershell
snow streamlit deploy --replace
```

---

## 10. BI: Preset and Tableau

**Preset** ([`Preset_Dashboard/Airbnb_Dashboard.pdf`](Preset_Dashboard/Airbnb_Dashboard.pdf)) connects as user `PRESET_NEW`, role `REPORTER`, to the dataset `AIRBNB.DEV.MART_FULLMOON_REVIEWS`. The chart "Airbnb_Preset_Report" is a grouped bar chart with X = `is_full_moon`, series = `review_sentiment` and metric = `COUNT(*)`.

**Tableau** ([`AIRBNB_SEMANTIC_VIEW.tds`](Snowflake_Airbnb_Semantic_View/AIRBNB_SEMANTIC_VIEW.tds)) uses TDS schema 18.1 and is validated against Tableau Desktop 2025.2. It connects to `[AIRBNB].[DEV].[AIRBNB_SEMANTIC_VIEW]`.
- **Metrics:** each one is exposed as `RAWSQLAGG_*("AGG(%1)", [METRIC])`, so Tableau pushes the aggregation down to the semantic view.
- **Missing fields:** fields that share a name across tables, such as `ROOM_TYPE` and `REVIEW_SENTIMENT`, are excluded from the TDS.

---

## 11. Key results

| Metric | Value |
| --- | --- |
| Reviews | 409,698 (positive 232,555 · neutral 147,255 · negative 29,888) |
| Listings / Hosts / Superhosts | 17,499 / 14,111 / 1,920 (13.6%) |
| Average nightly price | $74.91 overall; Hotel room $188.18 · Entire home/apt $93.76 · Private room $47.41 · Shared room $45.53 |

**Does a full moon affect reviews?**

| is_full_moon | positive | neutral | negative | total | % negative |
| --- | --- | --- | --- | --- | --- |
| full moon | 7,877 | 4,903 | 1,070 | 13,850 | 7.7% |
| not full moon | 224,678 | 142,352 | 28,818 | 395,848 | 7.3% |

The sentiment mix is almost identical in both groups (about 57% positive), so there is **no meaningful full-moon effect**. The dbt analysis, the semantic view's verified query, the agent, Preset and the Streamlit app all give the same figures.

---

## 12. Quick start

> Detailed steps are in [`RUNBOOK.md`](RUNBOOK.md) §1–§2.

1. **Snowflake setup** (as ACCOUNTADMIN): create `COMPUTE_WH`, the `TRANSFORM` and `REPORTER` roles, the `AIRBNB` database with `RAW` and `DEV` schemas, and the `DBT` service user with a key-pair. Then load the RAW tables with `COPY INTO` from `s3://dbt-datasets/`. Alternatively, use the course's automated setup at https://dbtsetup.nordquant.com/.
2. **Python / dbt:**
   ```powershell
   python -m venv .venv; .\.venv\Scripts\Activate.ps1
   pip install dbt-core==1.11.7 dbt-snowflake
   cd airbnb
   dbt deps
   dbt debug            # "All checks passed!"
   ```
3. **Build everything:**
   ```powershell
   dbt source freshness
   dbt build            # seeds, snapshots, models, data + unit tests in DAG order
   dbt docs generate; dbt docs serve
   ```
4. **Semantic view:** upload the YAML in Snowsight (*AI & ML → Cortex Analyst → Semantic views → Upload YAML*), or run `CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('AIRBNB.DEV', $$<yaml>$$);`.
5. **Agent:** `CREATE OR REPLACE AGENT AIRBNB.DEV.AIRBNB_AGENT FROM SPECIFICATION $$<AIRBNB_AGENT.agent.yaml>$$;` then grant `USAGE` to `REPORTER`.
6. **Ontology:** `cd Snowflake_Airbnb_Ontology; pip install rdflib; python build_ontology.py`.
7. **Streamlit app:** `cd airbnb-insights-app; snow streamlit deploy --replace`, then grant `USAGE ON STREAMLIT` to `REPORTER`.
8. **BI:** connect Preset as `PRESET_NEW` / `REPORTER`; open the `.tds` in Tableau.

---

## 13. Operations

```mermaid
flowchart LR
    A[dbt source freshness] --> B[dbt snapshot] --> C[dbt build] --> D{0 errors?}
    D -- yes --> E[Smoke test:<br/>semantic view query]
    E --> F[Agent sample questions<br/>/ weekly eval]
    F --> G[Streamlit: Refresh data<br/>Preset: Force refresh]
    D -- no --> H[RUNBOOK §4 Troubleshooting<br/>DEV__TEST_FAILURES, dbt.log]
```

| Change | Also redeploy |
| --- | --- |
| Model column renamed | Semantic view YAML, and the Streamlit `dashboard.py` SQL |
| Semantic view changed | Re-run the agent eval |
| Data refreshed | Agent eval ground truth, the ontology counts, and the app's `data/ontology.json` |

The [`RUNBOOK.md`](RUNBOOK.md) covers selective runs, course lesson procedures (incremental and snapshot tests), production/state/Slim CI, troubleshooting, recovery (Time Travel, `UNDROP`), housekeeping and a health checklist.

---

## 14. Security notes and known issues

- **Secrets:** `airbnb/profiles.yml` contains the Snowflake private key and passphrase and is **not** git-ignored. Do not commit it. Add `profiles.yml` to `.gitignore` and use `env_var('DBT_PRIVATE_KEY_PATH')` / `env_var('DBT_PRIVATE_KEY_PASSPHRASE')` instead (RUNBOOK §1.5). If it was ever pushed, rotate the key.
- **Least privilege:**
  - The Tableau `.tds` and the old `PRESET` user use ACCOUNTADMIN. Switch them to `REPORTER`.
  - The semantic view and agent are owned by ACCOUNTADMIN. Consider transferring ownership to `TRANSFORM`.
- **Housekeeping:** `DEV.ZZZ_MART_FULL_MOON_REVIEWS` (orphan table) and a stale `MINIMUM_ROW_COUNT_..._100000000` failure table can be dropped.
- **Design notes:**
  - The incremental filter `review_date > max(review_date)` misses late-arriving reviews.
  - The `warn_after: 1 hour` freshness check warns on almost every run.
  - `threads: 1` should be raised to 4.
  - The app's `data/` folder holds a copy of the ontology files and must be kept in sync.

See [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md) §10–§11 for the full list and the course gap analysis.

---

## 15. Screenshots index

| Folder | File | Shows |
| --- | --- | --- |
| `Snowflake_Airbnb_dbt_Details` | `dbt-dag.png` | dbt lineage graph |
| | `dbt_tables_data_lineage.PNG` | table-level lineage in Snowflake |
| | `dbt_web_ui_details.PNG` | dbt docs site |
| `Airbnb_Semantic_View_Details` | `Snowflake_Airbnb_Semantic_View_Details.PNG` | semantic view overview in Snowsight |
| | `Snowflake_Airbnb_Semantic_Lineage_Details.PNG` | semantic view lineage (8 upstream tables) |
| `Snowflake_Airbnb_Agent_Interactions` | `Snowflake_Airbnb_Agent.PNG` | agent configuration |
| | `Snowflake_Airbnb_Agent_Interactions*.PNG` | agent conversations |
| | `Snowflake_Airbnb_Agent_Visualizations.PNG` | agent-generated charts |
| | `Snowflake_Airbnb_Agent_Funnel_Report.PNG` | funnel report |
| `Snowflake_Airbnb_Ontology` | `Snowflake_Airbnb_Ontology_Details.PNG` | ontology HTML page |
| `Snowflake_Streamlit_App_Interactions` | `Snowflake_Airbnb_Streamlit_App_Interactions.PNG` / `2.PNG` | Dashboard (Hotel room / Entire home/apt) |
| | `Snowflake_Airbnb_Streamlit_App_Interactions3.PNG` | Ask the Agent (full moon × sentiment) |
| | `Snowflake_Airbnb_Streamlit_App_Ontology_Data_Lineage.PNG` | Business Ontology ER diagram |
| | `SnowflakeAIRBNB_INSIGHTS_APP.pdf` | Dashboard export (All room types + top 10 hosts) |
| `Preset_Dashboard` | `Airbnb_Dashboard.pdf` | Preset full moon × sentiment chart |

---

## 16. References

- Course: *Complete dbt Bootcamp*. Repo: https://github.com/zoltanctoth/complete-dbt-bootcamp-zero-to-hero (details in [`Course_Resources.md`](Course_Resources.md))
- dbt docs: https://docs.getdbt.com/
- Snowflake key-pair authentication: https://docs.snowflake.com/en/user-guide/key-pair-auth
- Snowflake Semantic Views, Cortex Analyst, Cortex Agents and Streamlit in Snowflake: https://docs.snowflake.com/
