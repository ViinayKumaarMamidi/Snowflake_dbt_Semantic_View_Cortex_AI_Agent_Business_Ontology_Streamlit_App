# RUNBOOK: Airbnb dbt + Snowflake + Cortex Agent

Operational procedures for the `Final/` project. Read [PROJECT_GUIDE.md](PROJECT_GUIDE.md) for the design.

| | |
| --- | --- |
| Account | `NTFFGXF-DMC00725` |
| Warehouse | `COMPUTE_WH` |
| Database / schemas | `AIRBNB` · `RAW` · `DEV` · `DEV__TEST_FAILURES` |
| Build role / user | `TRANSFORM` / `DBT` (key-pair) |
| Consumer role / users | `REPORTER` / `PRESET_NEW` (Preset BI) |
| dbt | dbt-core 1.11.7 + dbt-snowflake, project dir `Final/airbnb` |

All shell commands are PowerShell, run from `Final\airbnb` unless stated otherwise.

---

## 1. One-time setup (new machine or new account)

### 1.1 Snowflake objects (run as ACCOUNTADMIN)
```sql
USE ROLE ACCOUNTADMIN;
CREATE WAREHOUSE IF NOT EXISTS COMPUTE_WH WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE;
CREATE ROLE IF NOT EXISTS TRANSFORM;
CREATE ROLE IF NOT EXISTS REPORTER;
GRANT ROLE TRANSFORM TO ROLE ACCOUNTADMIN;
GRANT ROLE REPORTER  TO ROLE ACCOUNTADMIN;

CREATE DATABASE IF NOT EXISTS AIRBNB;
CREATE SCHEMA  IF NOT EXISTS AIRBNB.RAW;
CREATE SCHEMA  IF NOT EXISTS AIRBNB.DEV;

GRANT ALL ON WAREHOUSE COMPUTE_WH TO ROLE TRANSFORM;
GRANT ALL ON DATABASE AIRBNB TO ROLE TRANSFORM;
GRANT ALL ON ALL SCHEMAS IN DATABASE AIRBNB TO ROLE TRANSFORM;
GRANT ALL ON FUTURE SCHEMAS IN DATABASE AIRBNB TO ROLE TRANSFORM;
GRANT ALL ON ALL TABLES IN SCHEMA AIRBNB.RAW TO ROLE TRANSFORM;
GRANT ALL ON FUTURE TABLES IN SCHEMA AIRBNB.RAW TO ROLE TRANSFORM;

GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE REPORTER;
GRANT USAGE ON DATABASE AIRBNB TO ROLE REPORTER;
GRANT USAGE ON ALL SCHEMAS IN DATABASE AIRBNB TO ROLE REPORTER;
-- Course defaults (Course_Resources.md) also include:
GRANT USAGE ON FUTURE SCHEMAS IN DATABASE AIRBNB TO ROLE REPORTER;
GRANT SELECT ON ALL TABLES IN SCHEMA AIRBNB.DEV TO ROLE REPORTER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA AIRBNB.DEV TO ROLE REPORTER;
-- (the course grants ALL on COMPUTE_WH to REPORTER; USAGE + OPERATE is enough)

-- Service user for dbt (key-pair, no password)
CREATE USER IF NOT EXISTS DBT TYPE = SERVICE DEFAULT_ROLE = TRANSFORM
  DEFAULT_WAREHOUSE = COMPUTE_WH DEFAULT_NAMESPACE = AIRBNB.RAW
  COMMENT = 'DBT user used for data transformation';
GRANT ROLE TRANSFORM TO USER DBT;
```

### 1.2 Key-pair for the `DBT` user
```powershell
openssl genrsa 2048 | openssl pkcs8 -topk8 -v2 des3 -inform PEM -out rsa_key.p8   # prompts for passphrase
openssl rsa -in rsa_key.p8 -pubout -out rsa_key.pub
```
```sql
ALTER USER DBT SET RSA_PUBLIC_KEY = '<contents of rsa_key.pub without header/footer>';
DESC USER DBT;  -- RSA_PUBLIC_KEY_FP should be populated
```
Keep `rsa_key.p8` **outside** the repository.

### 1.3 Load raw data
**Option A (recommended by the course): Automated setup.** Use https://dbtsetup.nordquant.com/ (backup: https://dbt-bootcamp-setup.streamlit.app/). It creates the database, loads the data and sets the roles and users in one click.

**Option B: Manual import** (from `Course_Resources.md`). The data is on the public bucket `s3://dbt-datasets/`. Note that `DROP DATABASE` wipes everything, including DEV.
```sql
USE WAREHOUSE COMPUTE_WH;
-- DROP DATABASE IF EXISTS AIRBNB CASCADE;   -- only on a brand-new setup!
CREATE DATABASE IF NOT EXISTS AIRBNB;
CREATE SCHEMA IF NOT EXISTS AIRBNB.RAW;
CREATE SCHEMA IF NOT EXISTS AIRBNB.DEV;
USE SCHEMA AIRBNB.RAW;

CREATE OR REPLACE TABLE raw_listings (id integer, listing_url string, name string, room_type string,
  minimum_nights integer, host_id integer, price string, created_at datetime, updated_at datetime);
COPY INTO raw_listings (id, listing_url, name, room_type, minimum_nights, host_id, price, created_at, updated_at)
  FROM 's3://dbt-datasets/listings.csv'
  FILE_FORMAT = (type = 'CSV' skip_header = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"');

CREATE OR REPLACE TABLE raw_reviews (listing_id integer, date datetime, reviewer_name string,
  comments string, sentiment string);
COPY INTO raw_reviews (listing_id, date, reviewer_name, comments, sentiment)
  FROM 's3://dbt-datasets/reviews.csv'
  FILE_FORMAT = (type = 'CSV' skip_header = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"');

CREATE OR REPLACE TABLE raw_hosts (id integer, name string, is_superhost string,
  created_at datetime, updated_at datetime);
COPY INTO raw_hosts (id, name, is_superhost, created_at, updated_at)
  FROM 's3://dbt-datasets/hosts.csv'
  FILE_FORMAT = (type = 'CSV' skip_header = 1 FIELD_OPTIONALLY_ENCLOSED_BY = '"');
```
Expected counts: listings 17,499 · hosts 14,111 · reviews ≥ 410,285. The current total includes test rows inserted during the course lessons.

Seed file: if `seeds/seed_full_moon_dates.csv` is missing, download it:
```powershell
curl.exe https://dbt-datasets.s3.us-east-2.amazonaws.com/seed_full_moon_dates.csv -o seeds\seed_full_moon_dates.csv
```

**Capstone (Airstats) tables** are optional and follow https://github.com/zoltanctoth/dbtlearn-snowflake-importer/blob/main/capstone-resources.md. They are not present in this account.

**Account identifier:** the string before `.snowflakecomputing.com` in the registration email (here `NTFFGXF-DMC00725`). Some accounts include a region suffix such as `.aws`.

### 1.4 Python / dbt
The course uses **uv** with the student repo (https://github.com/zoltanctoth/dbt-student-repo). Check that your Python version is supported: https://docs.getdbt.com/faqs/Core/install-python-compatibility
```powershell
# Option 1: uv (course method)
uv sync
venv\Scripts\activate          # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# Option 2: plain pip
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install dbt-core==1.11.7 dbt-snowflake

cd Final\airbnb                # ALWAYS run dbt commands from the airbnb folder
dbt deps                       # installs dbt_utils 1.3.0
dbt debug                      # must end with "All checks passed!"
```
`dbt` is not on PATH in the current shell, so activate the venv first. The project was originally created with `dbt init --skip-profile-setup airbnb`, and the downloaded `profiles.yml` was dropped into `airbnb/`.

OpenSSL on Windows: if `openssl` / `ssh-keygen` isn't available, use Git Bash (it ships OpenSSL) or install OpenSSL. Key-pair docs: https://docs.snowflake.com/en/user-guide/key-pair-auth

### 1.5 Profile (recommended hardening)
Move the credentials out of `airbnb/profiles.yml`:
```yaml
airbnb:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: NTFFGXF-DMC00725
      user: dbt
      role: TRANSFORM
      private_key_path: "{{ env_var('DBT_PRIVATE_KEY_PATH') }}"
      private_key_passphrase: "{{ env_var('DBT_PRIVATE_KEY_PASSPHRASE') }}"
      database: AIRBNB
      schema: DEV
      warehouse: COMPUTE_WH
      threads: 4
```
```powershell
$env:DBT_PRIVATE_KEY_PATH = 'C:\secure\rsa_key.p8'
$env:DBT_PRIVATE_KEY_PASSPHRASE = '<passphrase>'
```
Then add `profiles.yml` to `.gitignore`.

---

## 2. Standard run (daily / on demand)

Run the steps in order and stop at the first failure.

| # | Command | Purpose | Success criteria |
| --- | --- | --- | --- |
| 1 | `dbt debug` | Connection check | All checks passed |
| 2 | `dbt deps` | Packages | dbt_utils installed |
| 3 | `dbt source freshness` | Raw reviews recency | PASS (WARN means data older than 1 h) |
| 4 | `dbt seed` | Full-moon dates | 272 rows in `DEV.SEED_FULL_MOON_DATES` |
| 5 | `dbt snapshot` | SCD2 history | `SCD_RAW_*` updated, no errors |
| 6 | `dbt build --exclude resource_type:snapshot` | Models + data tests + unit tests in DAG order | 0 ERROR; WARNs reviewed |
| 7 | `dbt docs generate` (optional `dbt docs serve`) | Refresh docs | Site opens, DAG renders |

Single command, all in DAG order: `dbt build` (includes seeds, snapshots, models, tests).

### Post-run validation (SQL)
```sql
USE WAREHOUSE COMPUTE_WH;
SELECT 'raw_reviews' t, COUNT(*) FROM AIRBNB.RAW.RAW_REVIEWS
UNION ALL SELECT 'fct_reviews', COUNT(*) FROM AIRBNB.DEV.FCT_REVIEWS
UNION ALL SELECT 'mart_fullmoon', COUNT(*) FROM AIRBNB.DEV.MART_FULLMOON_REVIEWS
UNION ALL SELECT 'dim_listings', COUNT(*) FROM AIRBNB.DEV.DIM_LISTINGS_CLEANSED
UNION ALL SELECT 'dim_listings_w_hosts', COUNT(*) FROM AIRBNB.DEV.DIM_LISTINGS_W_HOSTS
UNION ALL SELECT 'dim_hosts', COUNT(*) FROM AIRBNB.DEV.DIM_HOSTS_CLEANSED;
-- Expect: fct = mart = raw_reviews minus rows with NULL comments
--         dim_listings = dim_listings_w_hosts

SELECT * FROM AIRBNB.DEV.AUDIT_LOG ORDER BY run_timestamp DESC LIMIT 10;   -- one row per model per run
SELECT COUNT(*) FROM AIRBNB.DEV.SCD_RAW_LISTINGS WHERE dbt_valid_to IS NULL; -- = current listings
```

Check the exit code after any dbt command (useful in scripts and schedulers): `$LASTEXITCODE` in PowerShell, `echo %ERRORLEVEL%` in cmd, `echo $?` on Mac/Linux. `0` means success.

### Selective runs
```powershell
dbt test  -s source:airbnb.listings       # test one source
dbt test  -s dim_listings_minimum_nights  # one singular test
dbt run   --empty                         # schema-only dry run (0-row tables) to catch SQL/YAML errors
dbt retry                                 # resume from the failed node after fixing an error
dbt run   -s fct_reviews+                 # a model and everything downstream
dbt test  -s dim_listings_cleansed        # tests for one model
dbt test  --select test_type:unit         # unit tests only
dbt run   -s fct_reviews --full-refresh   # rebuild the incremental table from scratch
dbt compile -s full_moon_no_sleep         # analysis SQL in target/compiled/
dbt ls    -s +mart_fullmoon_reviews       # list upstream lineage
```

---

## 3. Semantic view and agent operations

### 3.1 Verify they exist and are healthy
```sql
SHOW SEMANTIC VIEWS IN SCHEMA AIRBNB.DEV;
DESC SEMANTIC VIEW AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW;
SHOW AGENTS IN SCHEMA AIRBNB.DEV;
DESC AGENT AIRBNB.DEV.AIRBNB_AGENT;

-- Smoke test through the semantic view
SELECT * FROM SEMANTIC_VIEW(AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW
  DIMENSIONS DIM_LISTINGS_CLEANSED.ROOM_TYPE
  METRICS DIM_LISTINGS_CLEANSED.AVG_PRICE, DIM_LISTINGS_CLEANSED.LISTING_COUNT);
-- Expect: Hotel room ≈ 188.18 / 165, Entire home/apt ≈ 93.76 / 9,890, ...
```

### 3.2 Redeploy the semantic view from YAML
Use **Snowsight → AI & ML → Cortex Analyst → Semantic views → Create → Upload YAML**, and pick `Snowflake_Airbnb_Semantic_View/AIRBNB_SEMANTIC_VIEW *.yaml`. Alternatively, in SQL:
```sql
CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('AIRBNB.DEV', $$<paste YAML>$$, TRUE);   -- TRUE = verify only
CALL SYSTEM$CREATE_SEMANTIC_VIEW_FROM_YAML('AIRBNB.DEV', $$<paste YAML>$$);         -- create
GRANT SELECT, REFERENCES ON SEMANTIC VIEW AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW TO ROLE REPORTER;
```
Redeploy it whenever a model's columns change. `dbt build --full-refresh` recreates the base tables but leaves the semantic view in place. Re-run the smoke test afterwards.

### 3.3 Redeploy the agent
```sql
CREATE OR REPLACE AGENT AIRBNB.DEV.AIRBNB_AGENT
  PROFILE = '{"display_name":"Airbnb Analyst"}'
  FROM SPECIFICATION $$<paste Snowflake_Airbnb_Agent/AIRBNB_AGENT.agent.yaml>$$;
GRANT USAGE ON AGENT AIRBNB.DEV.AIRBNB_AGENT TO ROLE REPORTER;
GRANT USAGE ON AGENT AIRBNB.DEV.AIRBNB_AGENT TO ROLE TRANSFORM;
```
Test it in **Snowflake Intelligence / CoWork** as a `REPORTER` user with the four sample questions.

### 3.4 Agent evaluation
Ground truth is in `AIRBNB.DEV.AIRBNB_AGENT_EVAL_DATASET` (10 Q/A pairs) and the config is in `@AIRBNB.DEV.EVAL_CONFIG_STAGE/cortex_project/airbnb_agent_eval.resolved.yaml`. Re-run the evaluation from Snowsight (Agent → Evaluations) after any change to the semantic view, the agent or the data. If the data changes, update the ground truth first:
```sql
SELECT review_sentiment, COUNT(*) FROM AIRBNB.DEV.FCT_REVIEWS GROUP BY 1;
SELECT COUNT(*) FROM AIRBNB.DEV.MART_FULLMOON_REVIEWS WHERE is_full_moon = 'full moon';
```

### 3.5 Regenerate the ontology
```powershell
cd ..\Snowflake_Airbnb_Ontology
pip install rdflib
python build_ontology.py      # prints "TTL ok: N triples, M classes" and "HTML ok"
```
First update the hard-coded counts in `ENTITIES` and `METRICS` from the validation SQL in §2. Afterwards, sync the Streamlit app copy in `airbnb-insights-app/data/` and redeploy it (§3.8).

### 3.6 Tableau
Open `Snowflake_Airbnb_Semantic_View/AIRBNB_SEMANTIC_VIEW.tds` in Tableau Desktop 2025.2 or later and sign in. Use the `REPORTER` role instead of ACCOUNTADMIN, set in the `service` attribute of the .tds.

### 3.7 Preset dashboard (`Preset_Dashboard/Airbnb_Dashboard.pdf`)
**One-time connection setup (ACCOUNTADMIN):**
```sql
CREATE USER IF NOT EXISTS PRESET_NEW TYPE = SERVICE
  DEFAULT_ROLE = REPORTER DEFAULT_WAREHOUSE = COMPUTE_WH;
GRANT ROLE REPORTER TO USER PRESET_NEW;
-- Auth: key-pair (ALTER USER PRESET_NEW SET RSA_PUBLIC_KEY='...') or a PAT (already configured)
```
In Preset, go to **Settings → Database Connections → + Database → Snowflake** and enter:
- account `NTFFGXF-DMC00725`
- user `PRESET_NEW`
- role `REPORTER`
- warehouse `COMPUTE_WH`
- database `AIRBNB`

Then go to **Datasets → + Dataset** and pick schema `DEV`, table `MART_FULLMOON_REVIEWS`.

**Rebuild the chart "Airbnb_Preset_Report":**

| Setting | Value |
| --- | --- |
| Chart type | Bar Chart |
| X-axis | `IS_FULL_MOON` |
| Metric | `COUNT(*)` |
| Dimensions | `REVIEW_SENTIMENT` |

Save the chart to a dashboard, then export it with **Download → Export to PDF** into `Preset_Dashboard/`.

**After each dbt run**, confirm the dashboard still matches Snowflake:
```sql
SELECT is_full_moon, review_sentiment, COUNT(*) FROM AIRBNB.DEV.MART_FULLMOON_REVIEWS GROUP BY 1,2 ORDER BY 1,2;
-- 2026-12-06 baseline: full moon 7,877 / 4,903 / 1,070 ; not full moon 224,678 / 142,352 / 28,818 (pos/neu/neg)
```
Preset caches query results. If the bars look stale, use **Force refresh** on the dashboard.

To see the Snowflake connection values while filling in the Preset form, follow the course tip: `Get-Content ~\.dbt\profiles.yml` (PowerShell) or `type %USERPROFILE%\.dbt\profiles.yml` (cmd). In this project the profile is at `airbnb\profiles.yml` instead.

**Register the dashboard in dbt lineage (exposure):** create `models/dashboard.yml` as described in PROJECT_GUIDE §8a. Then run `dbt docs generate` to see it in the DAG, and `dbt build -s +exposure:executive_dashboard` to rebuild only what the dashboard needs.

| Preset symptom | Fix |
| --- | --- |
| "Object does not exist or not authorized" | `mart_fullmoon_reviews` was rebuilt without grants. Run `dbt run -s mart_fullmoon_reviews` (the `+grants` setting re-applies SELECT to REPORTER) |
| Login / JWT / PAT error | The PAT expired or the key was rotated. Regenerate it and update the Preset connection |
| Warehouse suspended error | `GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE REPORTER` (already granted, along with OPERATE) |
| Column not found | The model's columns changed. Sync the columns on the Preset dataset (Edit dataset → Sync columns from source) |

### 3.8 Streamlit app (`AIRBNB.DEV.AIRBNB_INSIGHTS_APP`)

The source is in `airbnb-insights-app/` (see PROJECT_GUIDE §8b). The app uses warehouse `COMPUTE_WH`, compute pool `SYSTEM_COMPUTE_POOL_CPU` and runtime `SYSTEM$ST_CONTAINER_RUNTIME_PY3_11`.

**Verify it exists:**
```sql
SHOW STREAMLITS IN SCHEMA AIRBNB.DEV;
DESC STREAMLIT AIRBNB.DEV.AIRBNB_INSIGHTS_APP;
```

**Deploy or redeploy.** Run these from `Final\airbnb-insights-app`, where `snowflake.yml` lives. They need the Snowflake CLI (`snow`) and a connection to `NTFFGXF-DMC00725`:
```powershell
cd ..\airbnb-insights-app
snow streamlit deploy --replace           # uploads the artifacts listed in snowflake.yml; regenerates output/bundle/
snow streamlit get-url AIRBNB_INSIGHTS_APP --database AIRBNB --schema DEV
```
Alternatively, edit and run it from **Snowsight → Projects → Workspaces / Streamlit**; the app was created with *streamlit-in-workspaces*. Edit the top-level files only. `output/bundle/` is regenerated on every deploy.

**Share with consumers:**
```sql
GRANT USAGE ON STREAMLIT AIRBNB.DEV.AIRBNB_INSIGHTS_APP TO ROLE REPORTER;
-- the viewer role also needs: SELECT/REFERENCES on AIRBNB_SEMANTIC_VIEW (§3.2), USAGE on AIRBNB_AGENT (§3.3),
-- USAGE on COMPUTE_WH and the DB/schema
```
The app runs with the owner's rights, so check how a `REPORTER` user actually sees it after granting, before you rely on it.

**When to redeploy:**

| Change | Action |
| --- | --- |
| Data only (dbt run) | Nothing to deploy. Click **Refresh data** on the Dashboard (the cache TTL is 1 h) |
| Semantic view metric or dimension renamed | Update the SQL constants in `app_pages/dashboard.py` (`KPI_SQL`, `SENTIMENT_SQL`, `ROOM_SQL`, `YEAR_SQL`, `HOSTS_SQL`), then redeploy |
| New room type value | Update `ROOM_TYPES` in `dashboard.py`, then redeploy |
| Agent renamed or recreated | Check `AGENT` in `app_pages/agent_chat.py`, then redeploy |
| Ontology regenerated (§3.5) | Copy `airbnb_business_ontology.ttl` to `airbnb-insights-app/data/`, update the `rows` values etc. in `data/ontology.json`, then redeploy |

**Smoke test** (after each deploy, or after each dbt run plus Refresh):
1. **Dashboard** with Room type = *All*: Reviews 409,698 · Listings 17,499 · Hosts 14,111 · Superhosts 1,920 · Avg price $74.91. With *Hotel room*: 4,378 / 165 / 50 / 9 / $188.18. With *Entire home/apt*: 261,075 / 9,890 / 7,964 / 1,178 / $93.76.
2. **Ask the Agent**: "How many reviews are there by sentiment, split by full moon vs not?" should return 13,850 full-moon reviews and 395,848 others, the 6-row table from §3.7, and a "SQL generated by the agent" expander.
3. **Business Ontology**: the ER diagram renders and the **Download OWL ontology (.ttl)** button works.
4. Optionally, export the page as a PDF into `Snowflake_Streamlit_App_Interactions/` for the record.

The reference SQL for the dashboard KPIs (it should match the cards):
```sql
SELECT AGG(TOTAL_REVIEWS), AGG(LISTING_COUNT), AGG(HOST_COUNT), AGG(SUPERHOST_COUNT), AGG(AVG_PRICE)
FROM AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW;
```

---

## 3a. Course lesson procedures (from `Course_Resources.md`)

These are repeatable checks that prove each dbt feature works. Run them only in DEV.

**Incremental load test (`fct_reviews`):**
```sql
SELECT * FROM AIRBNB.DEV.FCT_REVIEWS WHERE listing_id = 3176;
INSERT INTO AIRBNB.RAW.RAW_REVIEWS VALUES (3176, CURRENT_TIMESTAMP(), 'Zoltan', 'excellent stay!', 'positive');
```
```powershell
dbt run -s fct_reviews        # only the new row is merged in
```
Load a fixed window (the course's orchestrator-friendly version of the model uses `start_date` / `end_date` vars):
```powershell
dbt run -s fct_reviews --vars '{start_date: "2024-02-15 00:00:00", end_date: "2024-03-15 23:59:59"}'
```
The current `fct_reviews.sql` does **not** yet contain the `start_date`/`end_date` branch, so add it first (see PROJECT_GUIDE §11).

**Snapshot (SCD2) test:**
```sql
UPDATE AIRBNB.RAW.RAW_LISTINGS SET minimum_nights = 30, updated_at = CURRENT_TIMESTAMP() WHERE id = 3176;
```
```powershell
dbt snapshot
```
```sql
SELECT * FROM AIRBNB.DEV.SCD_RAW_LISTINGS WHERE id = 3176;   -- 2 rows: old version closed, new one with dbt_valid_to NULL
```
This explains why `SCD_RAW_LISTINGS` and `SCD_RAW_HOSTS` each have one more row than the source.

**Clean up views left over from before `src` became ephemeral:**
```sql
DROP VIEW IF EXISTS AIRBNB.DEV.SRC_HOSTS;
DROP VIEW IF EXISTS AIRBNB.DEV.SRC_LISTINGS;
DROP VIEW IF EXISTS AIRBNB.DEV.SRC_REVIEWS;
```
These are already absent in the live account.

**Debugging aids:**
```powershell
dbt --debug test -s dim_listings_w_hosts          # verbose; usually reading target/compiled/... is better
dbt run --empty                                   # build structure only, then: SELECT COUNT(*) FROM AIRBNB.DEV.DIM_LISTINGS_W_HOSTS  -> 0
dbt run -s dim_listings_w_hosts --sample "3 days" # needs event_time='created_at' on dim_listings_cleansed; may return 0 rows
dbt run-operation learn_logging                   # macros/logging.sql (log() demo)
dbt run-operation learn_variables --vars "{user_name: vinay}"
```
The executed SQL is in `target/run/airbnb/models/...` and the compiled SQL is in `target/compiled/...`.

---

## 3b. Production, state and orchestration (course "dbt in Production" chapter)

None of this is implemented in `Final/` yet. These are the procedures to follow once it is.

**Targets:** add a `prod` output next to `dev` in `profiles.yml`, then run `dbt build --target prod`.

**Env-var based profile** (`airbnb/_prod_profiles/profiles.yml`). Download `set-env.ps1` from https://dbtsetup.nordquant.com, then in **PowerShell (not cmd)**:
```powershell
. ..\set-env.ps1
$env:DBT_ENV_NAME = "MYDEV"
dbt debug --profiles-dir _prod_profiles
```

**Custom schemas:** add `schema='mart'` to the model config together with `macros/generate_schema_name.sql` from the course repo, then dry-run it:
```powershell
dbt build --target prod --profiles-dir _prod_profiles --empty
dbt run-operation drop_dev_schemas --profiles-dir _prod_profiles   # macros/drop_dev_schemas.sql
```

**State, retry and defer (Slim CI):**
```powershell
dbt build --profiles-dir _prod_profiles; dbt retry --profiles-dir _prod_profiles     # resume after fixing a failure
dbt compile --profiles-dir _prod_profiles --target prod --target-path target-prod     # snapshot prod state
dbt ls  --profiles-dir _prod_profiles --target dev --state target-prod -s state:modified
dbt run --profiles-dir _prod_profiles --target dev --state target-prod -s state:modified --defer
```
Reference CI repo: https://github.com/zoltanctoth/dbt-reference-production-repo

**Microbatch** (if `mart_fullmoon_reviews` is switched to `incremental_strategy='microbatch'`, `batch_size='year'`, `begin='2009-06-20'`). Set `threads: 4` first, because microbatch can hang with `threads: 1` (a dbt bug since 1.9):
```powershell
dbt run -s mart_fullmoon_reviews --full-refresh --event-time-start "2020-01-01" --event-time-end "2030-01-01"
```

**Tags and selectors:**
```powershell
dbt run -s tag:fact
dbt run --selector dim_except_listings_w_hosts      # dbt < 1.12
dbt run -s selector:dim_except_listings_w_hosts     # dbt >= 1.12
```

**Dagster orchestration:**
```powershell
pip install dagster-dbt dagster-webserver
dagster-dbt project scaffold --project-name my_dbt_dagster_project --dbt-project-dir=airbnb
cd my_dbt_dagster_project; dagster dev               # UI at http://localhost:3000
```
Uncomment the schedule in `schedules.py`. Other supported orchestrators: Airflow, Prefect, Azure Data Factory, dbt Cloud.

---

## 4. Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `dbt debug` fails with JWT token invalid | Public key not set or mismatched, or wrong passphrase | `DESC USER DBT`; reset `RSA_PUBLIC_KEY`; check the passphrase env var |
| `Object 'AIRBNB.RAW.RAW_REVIEWS' does not exist or not authorized` | Missing grants for TRANSFORM on RAW | `GRANT SELECT ON ALL TABLES IN SCHEMA AIRBNB.RAW TO ROLE TRANSFORM` |
| `dbt source freshness` WARN | `max(date)` older than 1 h | Expected unless loads are hourly; ERROR after 24 h means the load is stuck |
| `fct_reviews` fails: "The source and target schemas ... are out of sync" | `on_schema_change='fail'` and columns changed | `dbt run -s fct_reviews+ --full-refresh` |
| Contract error on `dim_hosts_cleansed` | Column type or name drifted from `schema.yml` | Align the SQL cast or the YAML `data_type` |
| `relationships` test fails | Listing with a host_id missing from hosts | Query `DEV__TEST_FAILURES.RELATIONSHIPS_DIM_LISTINGS_CLE_*`; fix upstream data |
| `minimum_row_count` WARN | Fewer than 1,000 listings (partial load) | Check the RAW load; rerun |
| `unittest_fullmoon_matcher` fails | Join offset in the mart changed | The mart must match `review_date = full_moon_date + 1 day` |
| Post-hook error on `audit_log` | Table dropped mid-run | `on-run-start` recreates it; rerun |
| Agent answers "no access" / object not found | Role lacks SELECT on base tables or the SV | Re-run the `+grants` via `dbt run`, plus the SV/agent grants in §3 |
| Agent numbers differ from ground truth | Data was refreshed | Refresh the eval dataset (§3.4) |
| PowerShell "running scripts is disabled" when activating the venv | Execution policy | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| `dbt` finds no `dbt_project.yml` / profile | Command run outside `airbnb/` | `cd Final\airbnb` first |
| Microbatch run hangs | `threads: 1` | Set `threads: 4` in `profiles.yml` |
| `--sample` build returns 0 rows | No data in the sample window | Expected; widen the window |
| `SEMANTIC_VIEW(...)` invalid identifier | Model column renamed | Update the YAML and redeploy (§3.2) |
| Streamlit Dashboard shows old numbers | `st.cache_data` TTL is 1 h | Click **Refresh data** |
| Streamlit Dashboard error "invalid identifier" or "metric not found" | A semantic view field was renamed | Update the SQL in `app_pages/dashboard.py`, then `snow streamlit deploy --replace` |
| "The agent call failed: ..." in Ask the Agent | The app's role lacks USAGE on `AIRBNB_AGENT`, or the agent was dropped | Redeploy the agent and re-grant it (§3.3) |
| App stuck starting / compute pool error | `SYSTEM_COMPUTE_POOL_CPU` is unavailable or suspended | Check with `SHOW COMPUTE POOLS`; restart the app from Snowsight |
| App runs an older Streamlit than 1.54 | No External Access Integration for PyPI | Expected fallback (see `pyproject.toml`); add an EAI if newer features are needed |
| Ontology page shows outdated counts | `data/ontology.json` was not refreshed | Update it and redeploy (§3.8) |

Where to look for evidence:
- `airbnb/logs/dbt.log`
- `airbnb/target/run_results.json`
- `DEV__TEST_FAILURES.*` tables
- `SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY` filtered by `user_name = 'DBT'`

---

## 5. Recovery procedures

**Rebuild DEV from scratch** (RAW is untouched):
```powershell
dbt clean; dbt deps
dbt seed --full-refresh
dbt snapshot          # snapshots are NOT rebuilt by --full-refresh; history is preserved
dbt build --full-refresh
```
Then redeploy the semantic view, the agent and the Streamlit app if they were dropped (§3.2–3.3, §3.8).

**Restore a dropped or corrupted table** (within Time Travel retention):
```sql
UNDROP TABLE AIRBNB.DEV.FCT_REVIEWS;
-- or
CREATE OR REPLACE TABLE AIRBNB.DEV.FCT_REVIEWS CLONE AIRBNB.DEV.FCT_REVIEWS AT (OFFSET => -3600);
```
Snapshot tables (`SCD_RAW_*`) cannot be regenerated from the source because they hold history. Protect them with Time Travel and clones, and **never** drop them casually.

**Roll back a bad deploy:** check out the previous project version, run `dbt build -s state:modified+ --state <prev_target>`, then redeploy the previous semantic view YAML.

---

## 6. Housekeeping (pending items)

```sql
-- After confirming nothing depends on these:
DROP TABLE IF EXISTS AIRBNB.DEV.ZZZ_MART_FULL_MOON_REVIEWS;
DROP TABLE IF EXISTS AIRBNB.DEV__TEST_FAILURES.MINIMUM_ROW_COUNT_DIM_LISTINGS_CLEANSED_100000000;

-- Least privilege for BI users: PRESET (default role ACCOUNTADMIN) has never logged in;
-- Preset uses PRESET_NEW / REPORTER. Disable the old user:
ALTER USER PRESET SET DISABLED = TRUE;   -- or DROP USER PRESET;
```
- Remove the secrets from `airbnb/profiles.yml` and git-ignore it (§1.5).
- Optionally transfer ownership of the semantic view and agent from ACCOUNTADMIN to TRANSFORM.
- Replace the starter `airbnb/README.md` with a link to these docs.

---

## 7. Scheduling (production)

Options, in order of simplicity:
1. **dbt Projects on Snowflake / Snowflake Task**: deploy the project to Snowflake and run `dbt build` from a scheduled task on `COMPUTE_WH`.
2. **Local or CI scheduler** (Windows Task Scheduler or GitHub Actions) running §2 with the env-var profile.

Suggested cadence: daily `dbt source freshness` → `dbt snapshot` → `dbt build`, then the agent eval weekly.

---

## 8. Health checklist

- [ ] `dbt build` finishes with 0 errors
- [ ] `fct_reviews` count = raw reviews with non-NULL comments
- [ ] Every `DEV__TEST_FAILURES` table has 0 rows (except known stale tables)
- [ ] `AUDIT_LOG` has new rows for this run
- [ ] Semantic view smoke query returns 4 room types
- [ ] The agent answers the 4 sample questions correctly as REPORTER
- [ ] Agent eval passes against the refreshed ground truth
- [ ] Preset dashboard (refreshed) matches the full-moon × sentiment SQL in §3.7
- [ ] Streamlit app `AIRBNB_INSIGHTS_APP`: Dashboard KPIs match the reference SQL in §3.8, the agent chat answers, and the ontology page renders
