import os

import altair as alt
import pandas as pd
import streamlit as st

SV = "AIRBNB.DEV.AIRBNB_SEMANTIC_VIEW"
ROOM_TYPES = ["All", "Entire home/apt", "Private room", "Shared room", "Hotel room"]
# Room-type filter: the value is always bound as a parameter, never formatted into SQL.
ROOM_FILTER = "WHERE (? = 'All' OR DIM_LISTINGS_CLEANSED.ROOM_TYPE = ?)"

KPI_SQL = f"""
SELECT AGG(TOTAL_REVIEWS) AS REVIEWS, AGG(LISTING_COUNT) AS LISTINGS, AGG(HOST_COUNT) AS HOSTS,
       AGG(SUPERHOST_COUNT) AS SUPERHOSTS, AGG(AVG_PRICE) AS AVG_PRICE
FROM {SV} {ROOM_FILTER}"""

SENTIMENT_SQL = f"""
SELECT MART_FULLMOON_REVIEWS.IS_FULL_MOON AS MOON_PHASE, MART_FULLMOON_REVIEWS.REVIEW_SENTIMENT AS SENTIMENT,
       COUNT(MART_FULLMOON_REVIEWS.REVIEW_ID) AS REVIEWS
FROM {SV} {ROOM_FILTER}
GROUP BY 1, 2"""

ROOM_SQL = f"""
SELECT DIM_LISTINGS_CLEANSED.ROOM_TYPE AS ROOM_TYPE, AGG(AVG_PRICE) AS AVG_PRICE, AGG(LISTING_COUNT) AS LISTINGS
FROM {SV} {ROOM_FILTER}
GROUP BY 1"""

YEAR_SQL = f"""
SELECT YEAR(FCT_REVIEWS.REVIEW_DATE) AS YEAR, AGG(TOTAL_REVIEWS) AS REVIEWS
FROM {SV} {ROOM_FILTER}
GROUP BY 1"""

HOSTS_SQL = f"""
SELECT DIM_HOSTS_CLEANSED.HOST_ID AS HOST_ID, DIM_HOSTS_CLEANSED.HOST_NAME AS HOST_NAME,
       DIM_HOSTS_CLEANSED.IS_SUPERHOST AS SUPERHOST, AGG(TOTAL_REVIEWS) AS REVIEWS, AGG(LISTING_COUNT) AS LISTINGS
FROM {SV} {ROOM_FILTER}
GROUP BY 1, 2, 3
ORDER BY REVIEWS DESC NULLS LAST
LIMIT 10"""


@st.cache_data(ttl=3600, show_spinner=False)
def run(sql: str, room: str) -> pd.DataFrame:
    conn = st.connection("snowflake", ttl=os.getenv("SNOWFLAKE_CONNECTION_TTL"))
    return conn.session().sql(sql, params=[room, room]).to_pandas()


def clear_cache():
    run.clear()


st.caption(f"All figures come from the semantic view `{SV}`.")

c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
room = c1.selectbox("Room type", ROOM_TYPES)
c2.button("Refresh data", icon=":material/refresh:", on_click=clear_cache)

with st.spinner("Loading metrics..."):
    kpi = run(KPI_SQL, room).iloc[0]
    sentiment = run(SENTIMENT_SQL, room)
    rooms = run(ROOM_SQL, room)
    years = run(YEAR_SQL, room).sort_values("YEAR")
    hosts = run(HOSTS_SQL, room)

k = st.columns(5)
k[0].metric("Reviews", f"{int(kpi.REVIEWS or 0):,}", border=True)
k[1].metric("Listings", f"{int(kpi.LISTINGS or 0):,}", border=True)
k[2].metric("Hosts", f"{int(kpi.HOSTS or 0):,}", border=True)
k[3].metric("Superhosts", f"{int(kpi.SUPERHOSTS or 0):,}", border=True)
k[4].metric("Avg nightly price", f"${float(kpi.AVG_PRICE or 0):,.2f}", border=True)

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Sentiment: full moon vs not")
    sentiment["SHARE"] = sentiment["REVIEWS"] / sentiment.groupby("MOON_PHASE")["REVIEWS"].transform("sum")
    st.altair_chart(
        alt.Chart(sentiment).mark_bar().encode(
            x=alt.X("SHARE:Q", axis=alt.Axis(format="%"), title="Share of reviews"),
            y=alt.Y("MOON_PHASE:N", title=None),
            color=alt.Color("SENTIMENT:N", scale=alt.Scale(
                domain=["positive", "neutral", "negative"], range=["#16a34a", "#94a3b8", "#dc2626"])),
            tooltip=["MOON_PHASE", "SENTIMENT", "REVIEWS", alt.Tooltip("SHARE:Q", format=".1%")],
        ),
        use_container_width=True,
    )
with right.container(border=True):
    st.subheader("Average price by room type")
    st.altair_chart(
        alt.Chart(rooms).mark_bar().encode(
            x=alt.X("AVG_PRICE:Q", title="Avg nightly price ($)"),
            y=alt.Y("ROOM_TYPE:N", sort="-x", title=None),
            tooltip=["ROOM_TYPE", alt.Tooltip("AVG_PRICE:Q", format="$.2f"), "LISTINGS"],
        ),
        use_container_width=True,
    )

with st.container(border=True):
    st.subheader("Reviews per year")
    st.altair_chart(
        alt.Chart(years.dropna()).mark_area(line=True, opacity=0.3).encode(
            x=alt.X("YEAR:O", title=None), y=alt.Y("REVIEWS:Q", title="Reviews"), tooltip=["YEAR", "REVIEWS"]),
        use_container_width=True,
    )

with st.container(border=True):
    st.subheader("Top 10 hosts by reviews")
    hosts["SUPERHOST"] = hosts["SUPERHOST"].map({"t": "Yes", "f": "No"})
    st.dataframe(hosts, hide_index=True, use_container_width=True,
                 column_config={"HOST_ID": st.column_config.TextColumn("Host ID")})
