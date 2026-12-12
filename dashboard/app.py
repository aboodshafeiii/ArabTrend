
import streamlit as st
import plotly.express as px
from streamlit_option_menu import option_menu
from components import render_footer

from database import (
    DB_NAME,
    check_connection,
    get_summary,
    get_hashtag_counts,
    get_top_hashtags,
    get_hashtag_percentages,
    get_hashtag_ranking,
    get_sentiment_distribution
)

from components import (
    load_css,
    sidebar_brand,
    page_header,
    metric_card,
    connection_status,
    empty_state,
    style_chart,
    section_title,
    footer,
    PRIMARY,
    SENTIMENT_COLORS
)

from sentiment import render_sentiment_page
from live import render_live_page
from rising import render_rising_page
from probabilistic import render_probabilistic_page
from benchmark import render_benchmark_page


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="ArabTrend | Analytics Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_css()


# ==========================================
# SIDEBAR
# ==========================================

with st.sidebar:

    sidebar_brand()

    st.markdown("---")

    page = option_menu(
        menu_title=None,

        options=[
            "Overview",
            "Hashtag Analytics",
            "Hashtag Ranking",
            "Sentiment Analytics",
            "Live Streaming",
            "Rising Hashtags",
            "Probabilistic Analytics",
            "Performance Benchmark"
        ],

        icons=[
            "grid-1x2-fill",
            "hash",
            "trophy",
            "emoji-smile",
            "broadcast",
            "graph-up-arrow",
            "calculator",
            "speedometer2"
        ],

        default_index=0,

        styles={
            "container": {
                "padding": "0!important",
                "background-color": "#0F172A"
            },

            "icon": {
                "color": "#C4B5FD",
                "font-size": "17px"
            },

            "nav-link": {
                "color": "#CBD5E1",
                "font-size": "13px",
                "text-align": "left",
                "margin": "4px 0",
                "padding": "12px",
                "border-radius": "9px",
                "--hover-color": "#1E293B"
            },

            "nav-link-selected": {
                "background-color": "#7C3AED",
                "color": "#FFFFFF",
                "font-weight": "600"
            }
        }
    )

    st.markdown("---")

    st.caption("SYSTEM STATUS")

    try:
        connected = bool(check_connection())
    except Exception:
        connected = False

    connection_status(connected)

    st.caption(f"Database: {DB_NAME}")

    if st.button(
        "🔄 Refresh Data",
        use_container_width=True
    ):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")

    st.caption("ArabTrend v1.0")
    st.caption("Big Data Engineering Project")


# ==========================================
# CONNECTION CHECK
# ==========================================

if not connected:

    page_header(
        "Connection unavailable",
        "The analytics platform cannot connect to MongoDB.",
        "⚠️"
    )

    empty_state(
        "Database disconnected",
        "Make sure Docker and MongoDB are running.",
        "🔌"
    )

    st.code("docker compose up -d")

    st.stop()


if DB_NAME != "arabtrend":
    st.info(
        f"You are viewing database: {DB_NAME}"
    )


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def download_table(df, filename, key):

    st.download_button(
        label="⬇ Download CSV",
        data=df.to_csv(
            index=False
        ).encode("utf-8-sig"),
        file_name=filename,
        mime="text/csv",
        key=key
    )


def hashtag_bar_chart(df, title):

    chart_data = df.sort_values(
        "post_count",
        ascending=True
    )

    fig = px.bar(
        chart_data,
        x="post_count",
        y="hashtag",
        orientation="h",
        text="post_count",
        title=title,
        color_discrete_sequence=[PRIMARY],
        labels={
            "post_count": "Number of Posts",
            "hashtag": "Hashtag"
        }
    )

    fig.update_traces(
        texttemplate="%{x:,.0f}",
        textposition="outside",
        cliponaxis=False,
        marker_line_width=0
    )

    fig.update_layout(
        showlegend=False
    )

    fig.update_xaxes(
        range=[
            0,
            float(chart_data["post_count"].max()) * 1.25
        ],
        tickformat=",d",
        nticks=6
    )

    fig.update_yaxes(
        title=None,
        categoryorder="total ascending"
    )

    return style_chart(
        fig,
        height=max(380, len(chart_data) * 35)
    )


# ==========================================
# OVERVIEW PAGE
# ==========================================

def render_overview():

    page_header(
        "Analytics Overview",
        "Explore Arabic social media trends, hashtags and sentiment insights.",
        "📊"
    )

    with st.spinner("Loading analytics..."):

        summary = get_summary()
        counts = get_hashtag_counts()
        top = get_top_hashtags()

    if summary.empty or counts.empty:

        empty_state(
            "No analytics available",
            "Run the batch analytics pipeline to generate results."
        )

        return

    total_posts = int(
        summary.iloc[0]["total_posts"]
    )

    unique_posts = int(
        summary.iloc[0]["unique_posts"]
    )

    unique_hashtags = counts["hashtag"].nunique()

    most_popular = (
        counts.sort_values(
            "post_count",
            ascending=False
        ).iloc[0]
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        metric_card(
            "Total Posts",
            f"{total_posts:,}",
            "📄",
            "Processed WASM records"
        )

    with col2:

        metric_card(
            "Unique Posts",
            f"{unique_posts:,}",
            "🗂️",
            "Distinct post IDs"
        )

    with col3:

        metric_card(
            "Unique Hashtags",
            f"{unique_hashtags:,}",
            "#️⃣",
            "Analyzed hashtag labels"
        )

    with col4:

        metric_card(
            "Top Hashtag Posts",
            f"{int(most_popular['post_count']):,}",
            "🔥",
            most_popular["hashtag"]
        )

    st.write("")

    left, right = st.columns([1.5, 1])

    with left:

        section_title(
            "Top Hashtags",
            "Most frequently used hashtags in the dataset."
        )

        if not top.empty:

            fig = hashtag_bar_chart(
                top.head(10),
                "Top 10 Hashtags"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        else:

            empty_state(
                "No hashtag results"
            )

    with right:

        section_title(
            "Sentiment Overview",
            "AI-generated sentiment classification."
        )

        sentiment = get_sentiment_distribution()

        if not sentiment.empty:

            fig = px.pie(
                sentiment,
                names="sentiment",
                values="post_count",
                color="sentiment",
                color_discrete_map=SENTIMENT_COLORS,
                hole=0.65
            )

            fig.update_traces(
                textposition="inside",
                textinfo="percent"
            )

            fig = style_chart(
                fig,
                height=380
            )

            fig.update_layout(
                annotations=[
                    dict(
                        text="Sentiment",
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font_size=16
                    )
                ],
                legend=dict(
                    orientation="h",
                    x=0.5,
                    xanchor="center",
                    y=-0.1
                )
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        else:

            empty_state(
                "No sentiment results",
                "Run the sentiment analytics pipeline."
            )

    st.divider()

    section_title(
        "Dataset Information",
        "Information about the analyzed data."
    )

    with st.container(border=True):

        a, b, c = st.columns(3)

        a.metric("Dataset", "WASM")
        b.metric("Language", "Arabic")
        c.metric("Source", "Social Media")

        st.caption(
            "The batch analytics use processed WASM records. "
            "Streaming timestamps are simulated during Kafka replay."
        )


# ==========================================
# HASHTAG ANALYTICS PAGE
# ==========================================

def render_hashtag_analytics():

    page_header(
        "Hashtag Analytics",
        "Search, filter and explore hashtag frequencies.",
        "#️⃣"
    )

    counts = get_hashtag_counts()
    percentages = get_hashtag_percentages()

    if counts.empty:

        empty_state(
            "No hashtag data available"
        )

        return

    counts = counts.sort_values(
        ["post_count", "hashtag"],
        ascending=[False, True]
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        metric_card(
            "Unique Hashtags",
            f"{counts['hashtag'].nunique():,}",
            "#️⃣"
        )

    with col2:

        metric_card(
            "Hashtag Occurrences",
            f"{int(counts['post_count'].sum()):,}",
            "📊"
        )

    with col3:

        metric_card(
            "Highest Frequency",
            f"{int(counts['post_count'].max()):,}",
            "🔥"
        )

    st.write("")

    with st.container(border=True):

        st.subheader("Filter Hashtags")

        left, right = st.columns([2, 1])

        with left:

            search = st.text_input(
                "Search hashtags",
                placeholder="Enter an Arabic or English hashtag..."
            )

        with right:

            limit = st.selectbox(
                "Display results",
                [5, 10, 20, 50, 100],
                index=1
            )

        min_count = st.number_input(
            "Minimum number of posts",
            min_value=0,
            value=0,
            step=1
        )

    filtered = counts[
        counts["post_count"] >= min_count
    ].copy()

    if search.strip():

        filtered = filtered[
            filtered["hashtag"].str.contains(
                search.strip().lstrip("#"),
                case=False,
                regex=False,
                na=False
            )
        ]

    st.caption(
        f"Showing {len(filtered):,} matching hashtags"
    )

    if filtered.empty:

        empty_state(
            "No matching hashtags",
            "Try changing the search or filter settings.",
            "🔍"
        )

        return

    tab1, tab2, tab3 = st.tabs([
        "📊 Frequencies",
        "📈 Percentages",
        "📋 Data Table"
    ])

    with tab1:

        fig = hashtag_bar_chart(
            filtered.head(limit),
            "Hashtag Frequencies"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with tab2:

        if percentages.empty:

            empty_state(
                "No percentage results"
            )

        else:

            percent_data = percentages[
                percentages["hashtag"].isin(
                    filtered["hashtag"]
                )
            ].copy()

            percent_data["percentage"] = (
                percent_data["percentage"].astype(float)
            )

            percent_data = percent_data.sort_values(
                "percentage",
                ascending=False
            ).head(limit)

            fig = px.bar(
                percent_data,
                x="hashtag",
                y="percentage",
                text="percentage",
                color_discrete_sequence=[PRIMARY],
                labels={
                    "hashtag": "Hashtag",
                    "percentage": "Percentage of Posts"
                }
            )

            fig.update_traces(
                texttemplate="%{y:.2f}%",
                textposition="outside"
            )

            fig.update_yaxes(
                ticksuffix="%"
            )

            fig.update_xaxes(
                tickangle=-35
            )

            st.plotly_chart(
                style_chart(fig, height=450),
                use_container_width=True
            )

    with tab3:

        st.dataframe(
            filtered.reset_index(drop=True),
            use_container_width=True,
            hide_index=True,
            column_config={
                "hashtag": st.column_config.TextColumn(
                    "Hashtag"
                ),
                "post_count": st.column_config.NumberColumn(
                    "Number of Posts",
                    format="%d"
                )
            }
        )

        download_table(
            filtered,
            "hashtag_analytics.csv",
            "download_hashtags"
        )


# ==========================================
# HASHTAG RANKING PAGE
# ==========================================

def render_hashtag_ranking():

    page_header(
        "Hashtag Leaderboard",
        "Discover the highest-ranking hashtags in the WASM dataset.",
        "🏆"
    )

    ranking = get_hashtag_ranking()

    if ranking.empty:

        empty_state(
            "No ranking results available"
        )

        return

    ranking = ranking.sort_values(
        ["hashtag_rank", "hashtag"]
    )

    section_title(
        "Top Ranked Hashtags",
        "Leading hashtags based on distinct post frequency."
    )

    medals = {
        1: "🥇",
        2: "🥈",
        3: "🥉"
    }

    top_three = ranking.head(3)

    columns = st.columns(3)

    for col, (_, row) in zip(
        columns,
        top_three.iterrows()
    ):

        rank = int(row["hashtag_rank"])

        with col:

            metric_card(
                f"Rank #{rank}",
                row["hashtag"],
                medals.get(rank, "🏅"),
                f"{int(row['post_count']):,} posts"
            )

    st.write("")

    tab1, tab2 = st.tabs([
        "🏆 Leaderboard",
        "📊 Ranking Chart"
    ])

    with tab1:

        search = st.text_input(
            "Find a hashtag",
            placeholder="Search the leaderboard...",
            key="ranking_search"
        )

        filtered = ranking.copy()

        if search.strip():

            filtered = filtered[
                filtered["hashtag"].str.contains(
                    search.strip().lstrip("#"),
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        if filtered.empty:

            empty_state(
                "No matching hashtags",
                "Try another search term.",
                "🔍"
            )

        else:

            st.dataframe(
                filtered[
                    [
                        "hashtag_rank",
                        "hashtag",
                        "post_count"
                    ]
                ],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "hashtag_rank":
                        st.column_config.NumberColumn(
                            "Rank",
                            format="%d"
                        ),
                    "hashtag":
                        st.column_config.TextColumn(
                            "Hashtag"
                        ),
                    "post_count":
                        st.column_config.ProgressColumn(
                            "Post Count",
                            format="%d",
                            min_value=0,
                            max_value=int(
                                ranking["post_count"].max()
                            )
                        )
                }
            )

            download_table(
                filtered,
                "hashtag_ranking.csv",
                "download_ranking"
            )

    with tab2:

        limit = st.selectbox(
            "Number of hashtags",
            [5, 10, 20],
            index=1,
            key="ranking_limit"
        )

        fig = hashtag_bar_chart(
            ranking.head(limit),
            "Highest Ranking Hashtags"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.caption(
        "Rankings use dense ranking. Hashtags with equal "
        "post counts receive the same rank."
    )


# ==========================================
# PAGE ROUTING
# ==========================================

pages = {
    "Overview": render_overview,
    "Hashtag Analytics": render_hashtag_analytics,
    "Hashtag Ranking": render_hashtag_ranking,
    "Sentiment Analytics": render_sentiment_page,
    "Live Streaming": render_live_page,
    "Rising Hashtags": render_rising_page,
    "Probabilistic Analytics": render_probabilistic_page,
    "Performance Benchmark": render_benchmark_page
}


try:

    pages[page]()

except Exception as error:

    st.error(
        "Unable to load this page."
    )

    st.caption(
        "Check the database connection or refresh the data."
    )

    with st.expander("Technical details"):

        st.exception(error)


footer()
render_footer()
