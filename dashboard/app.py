import streamlit as st
import plotly.express as px

from sentiment import render_sentiment_page
from live import render_live_page
from rising import render_rising_page
from probabilistic import render_probabilistic_page
from benchmark import render_benchmark_page

from database import (
    DB_NAME,
    check_connection,
    get_summary,
    get_hashtag_counts,
    get_top_hashtags,
    get_hashtag_percentages,
    get_hashtag_ranking
)

# Page configuration
st.set_page_config(
    page_title="ArabTrend Analytics",
    page_icon="📊",
    layout="wide"
)

# Sidebar
with st.sidebar:

    st.title("ArabTrend")

    st.caption("Big Data Analytics Platform")

    st.divider()

    st.subheader("Navigation")

    page = st.radio(
        "Select Page",
        [
            "Overview",
            "Hashtag Analytics",
            "Hashtag Ranking",
            "Sentiment Analytics",
            "Live Streaming",
            "Rising Hashtags",
            "Probabilistic Analytics",
            "Performance Benchmark"
        ]
    )

    st.divider()

    st.subheader("Database")

    st.code(DB_NAME)

    try:
        check_connection()
        st.success("MongoDB Connected")

    except Exception as e:
        st.error("MongoDB Disconnected")
        st.error(str(e))
        st.stop()

    if st.button("Refresh Data"):
        st.cache_data.clear()
        st.rerun()


# Main header
st.title("📊 ArabTrend Analytics")

st.caption(
    "Arabic Social Media Hashtag Analytics"
)

if DB_NAME == "arabtrend_test":
    st.info("Demo Mode — Using sample data")

st.divider()


# Load batch data only when needed
if page in [
    "Overview",
    "Hashtag Analytics",
    "Hashtag Ranking"
]:

    try:
        summary = get_summary()
        counts = get_hashtag_counts()
        top = get_top_hashtags()
        percentages = get_hashtag_percentages()
        ranking = get_hashtag_ranking()

    except Exception as e:
        st.error(f"Failed to load data: {e}")
        st.stop()


# ==========================================
# Overview Page
# ==========================================

if page == "Overview":

    st.header("Dataset Overview")

    total_posts = 0
    unique_posts = 0

    if not summary.empty:

        total_posts = int(
            summary.iloc[0]["total_posts"]
        )

        unique_posts = int(
            summary.iloc[0]["unique_posts"]
        )

    unique_hashtags = len(counts)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Total Posts",
        f"{total_posts:,}"
    )

    col2.metric(
        "Unique Posts",
        f"{unique_posts:,}"
    )

    col3.metric(
        "Unique Hashtags",
        f"{unique_hashtags:,}"
    )

    st.divider()

    st.subheader("Top 10 Hashtags")

    if not top.empty:

        fig = px.bar(
            top,
            x="post_count",
            y="hashtag",
            orientation="h",
            text="post_count",
            color_discrete_sequence=["#7C3AED"],
            labels={
                "post_count": "Number of Posts",
                "hashtag": "Hashtag"
            }
        )

        fig.update_traces(
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            height=400,
            yaxis=dict(
                categoryorder="total ascending"
            ),
            xaxis=dict(
                range=[
                    0,
                    max(top["post_count"]) * 1.2
                ],
                tickmode="auto",
                nticks=8,
                tickformat=",d"
            ),
            showlegend=False,
            margin=dict(
                l=20,
                r=40,
                t=20,
                b=20
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    else:
        st.warning("No hashtag data available.")


# ==========================================
# Hashtag Analytics Page
# ==========================================

elif page == "Hashtag Analytics":

    st.header("Hashtag Analytics")

    if not counts.empty:

        search = st.text_input(
            "Search for a hashtag"
        )

        filtered = counts.copy()

        if search:

            filtered = filtered[
                filtered["hashtag"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        st.dataframe(
            filtered,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("No hashtag data available.")

    st.divider()

    st.subheader("Hashtag Percentages")

    if not percentages.empty:

        fig = px.bar(
            percentages,
            x="hashtag",
            y="percentage",
            color="hashtag",
            text="percentage",
            labels={
                "percentage": "Percentage of Posts (%)",
                "hashtag": "Hashtag"
            }
        )

        fig.update_layout(
            showlegend=False
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.dataframe(
            percentages,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.warning("No percentage data available.")


# ==========================================
# Hashtag Ranking Page
# ==========================================

elif page == "Hashtag Ranking":

    st.header("Hashtag Ranking")

    if not ranking.empty:

        st.dataframe(
            ranking[
                [
                    "hashtag_rank",
                    "hashtag",
                    "post_count"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        fig = px.bar(
            ranking,
            x="hashtag",
            y="post_count",
            color="hashtag",
            text="post_count",
            labels={
                "post_count": "Number of Posts",
                "hashtag": "Hashtag"
            }
        )

        fig.update_layout(
            showlegend=False
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    else:
        st.warning("No ranking data available.")


# ==========================================
# Sentiment Analytics Page
# ==========================================

elif page == "Sentiment Analytics":

    try:
        render_sentiment_page()

    except Exception as e:
        st.error(
            f"Failed to load sentiment data: {e}"
        )
elif page == "Live Streaming":

    render_live_page()


elif page == "Rising Hashtags":

    render_rising_page()

elif page == "Probabilistic Analytics":

    render_probabilistic_page()

elif page == "Performance Benchmark":

    render_benchmark_page()
# ==========================================
# Footer
# ==========================================

st.divider()

st.caption(
    "ArabTrend | Big Data Engineering Project"
)