# Airbnb Semantic View Creation

This document describes the `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` semantic view, which was built in Snowflake on top of the dbt-generated Airbnb models.

**Sources:**

| Folder | File | Content |
| --- | --- | --- |
| `Airbnb_Semantic_View_Details` | `Snowflake_Airbnb_Semantic_View_Details.PNG` | Snowsight Overview tab |
| `Airbnb_Semantic_View_Details` | `Snowflake_Airbnb_Semantic_Lineage_Details.PNG` | Snowsight Lineage tab |
| `Snowflake_Airbnb_Semantic_View` | `AIRBNB_SEMANTIC_VIEW 12_6_2026, 9_49 AM.yaml` | Full semantic model YAML export |
| `Snowflake_Airbnb_Semantic_View` | `AIRBNB_SEMANTIC_VIEW.tds` | Tableau data source (`.tds`) connected to the semantic view |

---

## 1. Overview

| Property | Value |
| --- | --- |
| Account | `DMC00725` (`ntffgxf-dmc00725.snowflakecomputing.com`) |
| Fully qualified name | `AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW` |
| Object type | `SEMANTIC_VIEW` |
| Owner | `ACCOUNTADMIN` |
| `execute_as` | `OWNER` |
| Created | Dec 6, 2026 |
| Warehouse | `COMPUTE_WH` |
| Description | Airbnb analytics: reviews, sentiment, full-moon effect, listings, hosts and their SCD history. |
| Variables | 0 |
| Logical tables | 8 |
| Relationships | 4 |
| Verified queries | 1 |
| Validation status | Valid semantic model |
| Contacts (Steward / Support / Approver) | Not set |

The view was created with the Snowsight AI assistant (the chat is titled "Creating Semantic View from AI..."). The YAML records `Semantic Model Generator` as the verifier of the included verified query.

---

## 2. Source Objects (`AIRBNB.DEV`)

| Object | dbt type | In semantic view | Primary key |
| --- | --- | --- | --- |
| `AUDIT_LOG` | Table | No | n/a |
| `DIM_HOSTS_CLEANSED` | Model (table) | Yes | `HOST_ID` |
| `DIM_LISTINGS_CLEANSED` | Model (view) | Yes | `LISTING_ID` |
| `DIM_LISTINGS_W_HOSTS` | Model (table) | Yes | `LISTING_ID` |
| `FCT_REVIEWS` | Model (table) | Yes | `REVIEW_ID` |
| `MART_FULLMOON_REVIEWS` | Model (table) | Yes | `REVIEW_ID` |
| `SCD_RAW_HOSTS` | Snapshot (SCD2) | Yes | `DBT_SCD_ID` |
| `SCD_RAW_LISTINGS` | Snapshot (SCD2) | Yes | `DBT_SCD_ID` |
| `SEED_FULL_MOON_DATES` | Seed | Yes | (none) |
| `ZZZ_MART_FULL_MOON_...` | Table | No | n/a |

---

## 3. Lineage

```
AIRBNB.DEV
 ├── DIM_HOSTS_CLEANSED     ─┐
 ├── DIM_LISTINGS_CLEANSED  ─┤
 ├── DIM_LISTINGS_W_HOSTS   ─┤
 ├── FCT_REVIEWS            ─┤
 ├── MART_FULLMOON_REVIEWS  ─┼──►  AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW  ──►  Tableau (AIRBNB_SEMANTIC_VIEW.tds)
 ├── SCD_RAW_HOSTS          ─┤
 ├── SCD_RAW_LISTINGS       ─┤
 └── SEED_FULL_MOON_DATES   ─┘
```

---

## 4. Logical Table Summary

| Logical table | Dimensions | Time dimensions | Facts | Metrics |
| --- | --- | --- | --- | --- |
| `DIM_HOSTS_CLEANSED` | 3 | 2 | 0 | 2 |
| `DIM_LISTINGS_CLEANSED` | 5 | 2 | 1 | 3 |
| `DIM_LISTINGS_W_HOSTS` | 7 | 2 | 1 | 0 |
| `FCT_REVIEWS` | 5 | 1 | 0 | 4 |
| `MART_FULLMOON_REVIEWS` | 6 | 1 | 0 | 2 |
| `SCD_RAW_HOSTS` | 4 | 5 | 0 | 0 |
| `SCD_RAW_LISTINGS` | 8 | 5 | 0 | 0 |
| `SEED_FULL_MOON_DATES` | 0 | 1 | 0 | 0 |
| **Total** | **38** | **19** | **2** | **11** |

No table has named filters. Every field uses `access_modifier: public_access`.

---

## 5. Logical Table Details

### 5.1 `DIM_HOSTS_CLEANSED` (PK: `HOST_ID`)

| Kind | Name | Expression / type | Notes |
| --- | --- | --- | --- |
| Dimension | `HOST_ID` | `NUMBER(38,0)` | |
| Dimension | `HOST_NAME` | `VARCHAR` | |
| Dimension | `IS_SUPERHOST` | `VARCHAR` | Superhost flag: `'t'` = true, `'f'` = false |
| Time dim | `CREATED_AT` | `TIMESTAMP_NTZ(9)` | |
| Time dim | `UPDATED_AT` | `TIMESTAMP_NTZ(9)` | |
| Metric | `HOST_COUNT` | `COUNT(DISTINCT HOST_ID)` | |
| Metric | `SUPERHOST_COUNT` | `COUNT(DISTINCT CASE WHEN IS_SUPERHOST = 't' THEN HOST_ID END)` | |

### 5.2 `DIM_LISTINGS_CLEANSED` (PK: `LISTING_ID`)

| Kind | Name | Expression / type | Notes |
| --- | --- | --- | --- |
| Dimension | `HOST_ID` | `NUMBER(38,0)` | FK to hosts |
| Dimension | `LISTING_ID` | `NUMBER(38,0)` | |
| Dimension | `LISTING_NAME` | `VARCHAR` | |
| Dimension | `MINIMUM_NIGHTS` | `NUMBER(38,0)` | |
| Dimension | `ROOM_TYPE` | `VARCHAR` | |
| Fact | `PRICE` | `NUMBER(10,2)` | |
| Time dim | `CREATED_AT` | `TIMESTAMP_NTZ(9)` | |
| Time dim | `UPDATED_AT` | `TIMESTAMP_NTZ(9)` | |
| Metric | `AVG_PRICE` | `AVG(PRICE)` | Average nightly listing price |
| Metric | `LISTING_COUNT` | `COUNT(DISTINCT LISTING_ID)` | |
| Metric | `TOTAL_PRICE` | `SUM(PRICE)` | |

### 5.3 `DIM_LISTINGS_W_HOSTS` (PK: `LISTING_ID`)

| Kind | Name | Expression / type |
| --- | --- | --- |
| Dimension | `HOST_ID` | `NUMBER(38,0)` |
| Dimension | `HOST_IS_SUPERHOST` | `VARCHAR` |
| Dimension | `HOST_NAME` | `VARCHAR` |
| Dimension | `LISTING_ID` | `NUMBER(38,0)` |
| Dimension | `LISTING_NAME` | `VARCHAR` |
| Dimension | `MINIMUM_NIGHTS` | `NUMBER(38,0)` |
| Dimension | `ROOM_TYPE` | `VARCHAR` |
| Fact | `PRICE` | `NUMBER(10,2)` |
| Time dim | `CREATED_AT` | `TIMESTAMP_NTZ(9)` |
| Time dim | `UPDATED_AT` | `TIMESTAMP_NTZ(9)` |

### 5.4 `FCT_REVIEWS` (PK: `REVIEW_ID`)

| Kind | Name | Expression / type | Notes |
| --- | --- | --- | --- |
| Dimension | `LISTING_ID` | `NUMBER(38,0)` | FK to listings |
| Dimension | `REVIEWER_NAME` | `VARCHAR` | |
| Dimension | `REVIEW_ID` | `VARCHAR(32)` | |
| Dimension | `REVIEW_SENTIMENT` | `VARCHAR` | Sample values: `positive`, `negative`, `neutral` |
| Dimension | `REVIEW_TEXT` | `VARCHAR` | |
| Time dim | `REVIEW_DATE` | `TIMESTAMP_NTZ(9)` | |
| Metric | `NEGATIVE_REVIEWS` | `COUNT_IF(REVIEW_SENTIMENT = 'negative')` | |
| Metric | `NEUTRAL_REVIEWS` | `COUNT_IF(REVIEW_SENTIMENT = 'neutral')` | |
| Metric | `POSITIVE_REVIEWS` | `COUNT_IF(REVIEW_SENTIMENT = 'positive')` | |
| Metric | `TOTAL_REVIEWS` | `COUNT(REVIEW_ID)` | Total number of reviews |

### 5.5 `MART_FULLMOON_REVIEWS` (PK: `REVIEW_ID`)

| Kind | Name | Expression / type | Notes |
| --- | --- | --- | --- |
| Dimension | `IS_FULL_MOON` | `VARCHAR(13)` | Whether the review was written the day after a full moon. Sample values: `full moon`, `not full moon` |
| Dimension | `LISTING_ID` | `NUMBER(38,0)` | |
| Dimension | `REVIEWER_NAME` | `VARCHAR` | |
| Dimension | `REVIEW_ID` | `VARCHAR(32)` | |
| Dimension | `REVIEW_SENTIMENT` | `VARCHAR` | Sample values: `positive`, `negative`, `neutral` |
| Dimension | `REVIEW_TEXT` | `VARCHAR` | |
| Time dim | `REVIEW_DATE` | `TIMESTAMP_NTZ(9)` | |
| Metric | `FULLMOON_TABLE_REVIEWS` | `COUNT(REVIEW_ID)` | Number of reviews in the full moon mart |
| Metric | `FULL_MOON_REVIEWS` | `COUNT_IF(IS_FULL_MOON = 'full moon')` | |

### 5.6 `SCD_RAW_HOSTS` (PK: `DBT_SCD_ID`)

> dbt snapshot (SCD type 2) history, one row per version. The current row has `DBT_VALID_TO IS NULL`.

| Kind | Names |
| --- | --- |
| Dimensions | `DBT_SCD_ID` (`VARCHAR(32)`), `ID` (`NUMBER`), `IS_SUPERHOST`, `NAME` |
| Time dims | `CREATED_AT`, `DBT_UPDATED_AT`, `DBT_VALID_FROM`, `DBT_VALID_TO`, `UPDATED_AT` |

### 5.7 `SCD_RAW_LISTINGS` (PK: `DBT_SCD_ID`)

> dbt snapshot (SCD type 2) history, one row per version. The current row has `DBT_VALID_TO IS NULL`.

| Kind | Names |
| --- | --- |
| Dimensions | `DBT_SCD_ID`, `HOST_ID`, `ID`, `LISTING_URL`, `MINIMUM_NIGHTS`, `NAME`, `PRICE` (raw `VARCHAR`), `ROOM_TYPE` |
| Time dims | `CREATED_AT`, `DBT_UPDATED_AT`, `DBT_VALID_FROM`, `DBT_VALID_TO`, `UPDATED_AT` |

### 5.8 `SEED_FULL_MOON_DATES` (no PK)

| Kind | Name | Type |
| --- | --- | --- |
| Time dim | `FULL_MOON_DATE` | `DATE` |

---

## 6. Relationships

All relationships are `many_to_one` with a `left_outer` join.

| Name | Left table | Right table | Join column |
| --- | --- | --- | --- |
| `LISTINGS_TO_HOSTS` | `DIM_LISTINGS_CLEANSED` | `DIM_HOSTS_CLEANSED` | `HOST_ID` |
| `REVIEWS_TO_LISTINGS` | `FCT_REVIEWS` | `DIM_LISTINGS_CLEANSED` | `LISTING_ID` |
| `REVIEWS_TO_LISTINGS_W_HOSTS` | `FCT_REVIEWS` | `DIM_LISTINGS_W_HOSTS` | `LISTING_ID` |
| `FULLMOON_TO_LISTINGS` | `MART_FULLMOON_REVIEWS` | `DIM_LISTINGS_CLEANSED` | `LISTING_ID` |

```
FCT_REVIEWS ──► DIM_LISTINGS_CLEANSED ──► DIM_HOSTS_CLEANSED
     │                  ▲
     ▼                  │
DIM_LISTINGS_W_HOSTS    MART_FULLMOON_REVIEWS
```

`SCD_RAW_HOSTS`, `SCD_RAW_LISTINGS` and `SEED_FULL_MOON_DATES` are not joined to any other table, so they can only be queried on their own.

---

## 7. Verified Query

| Field | Value |
| --- | --- |
| Name | `REVIEWS_BY_SENTIMENT_AND_FULL_MOON` |
| Question | How many reviews are there by sentiment, split by full moon versus non-full moon? |
| Verified by | Semantic Model Generator |
| Onboarding question | No |

```sql
SELECT IS_FULL_MOON, REVIEW_SENTIMENT, COUNT(*) AS reviews
FROM mart_fullmoon_reviews
GROUP BY IS_FULL_MOON, REVIEW_SENTIMENT
ORDER BY IS_FULL_MOON, REVIEW_SENTIMENT;
```

---

## 8. Creation Steps

1. Build the dbt models, snapshots and seeds into `AIRBNB.DEV` (`dbt build`).
2. In Snowsight, go to **Catalog explorer → AIRBNB → DEV → Semantic views** and create a new semantic view (manually or with the AI assistant).
3. Add the 8 logical tables and set a primary key for each (see Section 2).
4. Define the dimensions, time dimensions, facts and metrics (Section 5), with descriptions and sample values for the enum-like columns.
5. Add the 4 relationships (Section 6).
6. Add the verified query (Section 7).
7. **Save**. Snowsight confirms "Valid semantic model". Check the **Lineage** tab.
8. Optionally, export the definition as YAML (the file in `Snowflake_Airbnb_Semantic_View`).

To retrieve the definition from Snowflake:

```sql
SELECT GET_DDL('SEMANTIC_VIEW', 'AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW');
DESCRIBE SEMANTIC VIEW AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW;
```

---

## 9. Tableau Integration (`AIRBNB_SEMANTIC_VIEW.tds`)

| Property | Value |
| --- | --- |
| TDS schema version | 18.1 (validated against Tableau Desktop 2025.2) |
| Connection | Snowflake, Username/Password, server `ntffgxf-dmc00725.snowflakecomputing.com` |
| Database / schema / warehouse / role | `AIRBNB` / `DEV` / `COMPUTE_WH` / `ACCOUNTADMIN` |
| Relation | `[AIRBNB].[DEV].[AIRBNB_SEMANTIC_VIEW]` |

**How metrics are exposed:** each semantic-view metric is a hidden raw column wrapped in a calculated field that uses `RAWSQLAGG_INT("AGG(%1)", [METRIC])` or `RAWSQLAGG_REAL(...)`. This makes Tableau push the `AGG()` function down to the semantic view, so the metric logic defined in Snowflake is what gets computed.

**Connection customizations:** these suppress metadata queries, disable temp tables, `SELECT INTO` and partial aggregation (`CAP_QUERY_ALLOW_PARTIAL_AGGREGATION = no`). Semantic views require this.

**Fields exposed, grouped by folder:**

| Folder | Measures | Dimensions |
| --- | --- | --- |
| Dim Hosts Cleansed | Host Count, Superhost Count | |
| Dim Listings Cleansed | Avg Price, Listing Count, Total Price | |
| Dim Listings W Hosts | | Host Is Superhost |
| Fct Reviews | Negative / Neutral / Positive / Total Reviews | |
| Mart Fullmoon Reviews | Fullmoon Table Reviews, Full Moon Reviews | Is Full Moon |
| Scd Raw Listings | | Listing Url |
| Seed Full Moon Dates | | Full Moon Date |

**Not exposed in Tableau:** fields whose names appear in more than one logical table are left out of the TDS. These are `CREATED_AT`, `DBT_SCD_ID`, `DBT_UPDATED_AT`, `DBT_VALID_FROM`, `DBT_VALID_TO`, `HOST_ID`, `HOST_NAME`, `ID`, `IS_SUPERHOST`, `LISTING_ID`, `LISTING_NAME`, `MINIMUM_NIGHTS`, `NAME`, `PRICE`, `REVIEWER_NAME`, `REVIEW_DATE`, `REVIEW_ID`, `REVIEW_SENTIMENT`, `REVIEW_TEXT`, `ROOM_TYPE` and `UPDATED_AT`. This is why `ROOM_TYPE` and `REVIEW_SENTIMENT` can't be used for slicing in Tableau. To make them usable, give them unique names in the semantic view (for example `LISTING_ROOM_TYPE`).

---

## 10. Validation with Cortex Analyst

**Question:**
> Which AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW listings have the highest average price by room type?

| Room type | Avg price |
| --- | --- |
| Hotel room | 188.18 |
| Entire home/apt | 93.76 |
| Private room | 47.41 |
| Shared room | 45.53 |

Hotel rooms are the most expensive by a wide margin. The answer came from the `AVG_PRICE` metric (`AVG(PRICE)` on `DIM_LISTINGS_CLEANSED`) grouped by `ROOM_TYPE`, so it did not list individual listings.

**Suggested follow-up:**
> Show the top 5 most expensive listings in AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW for each room type
