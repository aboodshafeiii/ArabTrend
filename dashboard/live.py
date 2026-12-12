
import streamlit as st
import pandas as pd
import plotly.express as px

from database import (
    DB_NAME,
    get_streaming_hashtag_counts
)

from components import (
    page_header,
    metric_card,
    empty_state,
    style_chart,
    section_title,
    PRIMARY
)


# ==========================================
# DATA PREPARATION
# ==========================================

def prepare_streaming_data(df):

    df = df.copy()

    required = {
        "hashtag",
        "window_start",
        "window_end",
        "count"
    }

    missing = required - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {sorted(missing)}"
        )

    df["window_start"] = pd.to_datetime(
        df["window_start"],
        utc=True,
        errors="coerce"
    )

    df["window_end"] = pd.to_datetime(
        df["window_end"],
        utc=True,
        errors="coerce"
    )

    df["count"] = pd.to_numeric(
        df["count"],
        errors="coerce"
    )

    df = df.dropna(
        subset=[
            "hashtag",
            "window_start",
            "window_end",
            "count"
        ]
    )

    df["count"] = df["count"].astype(int)

    if "updated_at" in df.columns:

        df["updated_at"] = pd.to_datetime(
            df["updated_at"],
            utc=True,
            errors="coerce"
        )

    return df


# ==========================================
# WINDOW FORMATTING
# ==========================================

def format_window(window):

    start, end = window

    return (
        f"{start.strftime('%d %b %Y | %H:%M')}"
        f" - {end.strftime('%H:%M')} UTC"
    )


# ==========================================
# LIVE STREAMING PAGE
# ==========================================

def render_live_page():

    page_header(
        "Live Streaming Analytics",
        "Monitor hashtag activity and explore incoming streaming results.",
        "📡"
    )

    if DB_NAME != "arabtrend":

        st.info(
            f"Viewing database: {DB_NAME}"
        )

    # ==========================================
    # REFRESH CONTROLS
    # ==========================================

    with st.container(border=True):

        c1, c2, c3 = st.columns([1, 1, 1])

        with c1:

            auto_refresh = st.toggle(
                "Auto Refresh",
                value=True,
                key="live_auto_refresh"
            )

        with c2:

            refresh_interval = st.selectbox(
                "Refresh Interval",
                [5, 10, 15, 30],
                format_func=lambda x: f"{x} seconds",
                key="live_refresh_interval",
                disabled=not auto_refresh
            )

        with c3:

            if auto_refresh:

                st.markdown(
                    "🟢 **Auto Refresh Active**"
                )

                st.caption(
                    f"Updates every {refresh_interval}s"
                )

            else:

                st.markdown(
                    "⏸️ **Auto Refresh Paused**"
                )

                st.caption(
                    "Manual refresh available"
                )

    # ==========================================
    # AUTO REFRESH FRAGMENT
    # ==========================================

    @st.fragment(
        run_every=(
            refresh_interval
            if auto_refresh
            else None
        )
    )
    def live_content():

        left, right = st.columns([3, 1])

        with left:

            st.caption(
                "Streaming results from MongoDB"
            )

        with right:

            if st.button(
                "🔄 Refresh Now",
                key="live_manual_refresh",
                use_container_width=True
            ):

                st.cache_data.clear()

        # ==========================================
        # LOAD DATA
        # ==========================================

        try:

            df = get_streaming_hashtag_counts()

            if df.empty:

                empty_state(
                    "Waiting for streaming results",
                    "Start the Kafka producer and Spark streaming job. "
                    "Finalized windows may take time to appear.",
                    "📡"
                )

                return

            df = prepare_streaming_data(df)

        except Exception as error:

            st.error(
                "Unable to load streaming results."
            )

            with st.expander("Technical details"):

                st.exception(error)

            return

        if df.empty:

            empty_state(
                "No valid streaming records"
            )

            return

        # ==========================================
        # WINDOW SELECTION
        # ==========================================

        windows = list(
            df[
                ["window_start", "window_end"]
            ]
            .drop_duplicates()
            .sort_values(
                "window_start",
                ascending=False
            )
            .itertuples(
                index=False,
                name=None
            )
        )

        latest_window = windows[0]

        with st.container(border=True):

            st.subheader("Time Window")

            selected_option = st.selectbox(
                "Select a streaming window",
                ["Latest Available Window"] + windows,
                format_func=lambda value: (
                    value
                    if isinstance(value, str)
                    else format_window(value)
                ),
                key="live_selected_window"
            )

            if selected_option == "Latest Available Window":

                selected_window = latest_window

            else:

                selected_window = selected_option

            window_start, window_end = selected_window

            st.caption(
                f"Selected window: "
                f"{format_window(selected_window)}"
            )

        selected = df[
            (df["window_start"] == window_start)
            &
            (df["window_end"] == window_end)
        ].copy()

        selected = selected.sort_values(
            ["count", "hashtag"],
            ascending=[False, True]
        )

        if selected.empty:

            empty_state(
                "No data in this window"
            )

            return

        # ==========================================
        # METRICS
        # ==========================================

        total_events = int(
            selected["count"].sum()
        )

        active_hashtags = int(
            selected["hashtag"].nunique()
        )

        top_hashtag = selected.iloc[0]["hashtag"]

        top_count = int(
            selected.iloc[0]["count"]
        )

        c1, c2, c3, c4 = st.columns(4)

        with c1:

            metric_card(
                "Hashtag Events",
                f"{total_events:,}",
                "📊",
                "Events in selected window"
            )

        with c2:

            metric_card(
                "Active Hashtags",
                f"{active_hashtags:,}",
                "#️⃣",
                "Distinct hashtag labels"
            )

        with c3:

            metric_card(
                "Trending Hashtag",
                top_hashtag,
                "🔥",
                "Highest frequency"
            )

        with c4:

            metric_card(
                "Top Hashtag Count",
                f"{top_count:,}",
                "📈",
                "Events for top hashtag"
            )

        st.write("")

        # ==========================================
        # LAST UPDATE
        # ==========================================

        if "updated_at" in selected.columns:

            last_updated = selected["updated_at"].max()

            if pd.notna(last_updated):

                st.caption(
                    "🕒 Last database update: "
                    + last_updated.strftime(
                        "%d %b %Y | %H:%M:%S UTC"
                    )
                )

        st.caption(
            "Dashboard checked at: "
            + pd.Timestamp.now(tz="UTC").strftime(
                "%H:%M:%S UTC"
            )
        )

        # ==========================================
        # TABS
        # ==========================================

        tab1, tab2, tab3, tab4 = st.tabs([
            "🔥 Trending Hashtags",
            "📈 Activity Timeline",
            "📋 Data & Export",
            "ℹ️ Streaming Details"
        ])

        # ==========================================
        # TAB 1: TOP HASHTAGS
        # ==========================================

        with tab1:

            section_title(
                "Trending in Selected Window",
                "Discover the most frequent hashtags."
            )

            limit = st.selectbox(
                "Number of hashtags",
                [5, 10, 20, 50],
                index=1,
                key="live_top_limit"
            )

            top = (
                selected.head(limit)
                .sort_values(
                    "count",
                    ascending=True
                )
            )

            fig = px.bar(
                top,
                x="count",
                y="hashtag",
                orientation="h",
                text="count",
                color_discrete_sequence=[PRIMARY],
                labels={
                    "count": "Hashtag Events",
                    "hashtag": "Hashtag"
                }
            )

            fig.update_traces(
                texttemplate="%{x:,.0f}",
                textposition="outside",
                cliponaxis=False
            )

            fig.update_xaxes(
                range=[
                    0,
                    max(
                        float(top["count"].max()) * 1.25,
                        1
                    )
                ],
                tickformat=",d"
            )

            fig.update_yaxes(
                categoryorder="total ascending",
                title=None
            )

            st.plotly_chart(
                style_chart(
                    fig,
                    height=max(
                        380,
                        len(top) * 35
                    )
                ),
                use_container_width=True
            )

            share = (
                top_count / total_events * 100
                if total_events > 0
                else 0
            )

            st.info(
                f"💡 {top_hashtag} accounts for "
                f"{share:.2f}% of hashtag events "
                f"in this window."
            )

        # ==========================================
        # TAB 2: ACTIVITY TIMELINE
        # ==========================================

        with tab2:

            section_title(
                "Streaming Activity Over Time",
                "Compare hashtag activity across available windows."
            )

            timeline = (
                df.groupby(
                    ["window_start", "window_end"],
                    as_index=False
                )
                .agg(
                    total_events=("count", "sum"),
                    active_hashtags=("hashtag", "nunique")
                )
                .sort_values("window_start")
            )

            window_limit = st.selectbox(
                "Number of recent windows",
                [10, 20, 50, 100],
                index=1,
                key="live_timeline_limit"
            )

            timeline = timeline.tail(
                window_limit
            )

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Available Windows",
                f"{len(windows):,}"
            )

            c2.metric(
                "Displayed Windows",
                f"{len(timeline):,}"
            )

            c3.metric(
                "Peak Window Events",
                f"{int(timeline['total_events'].max()):,}"
            )

            fig = px.line(
                timeline,
                x="window_start",
                y="total_events",
                markers=True,
                title="Hashtag Events Over Time",
                color_discrete_sequence=[PRIMARY],
                labels={
                    "window_start": "Window Start (UTC)",
                    "total_events": "Hashtag Events"
                }
            )

            fig.update_traces(
                line=dict(width=3),
                marker=dict(size=8)
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True
            )

            fig = px.bar(
                timeline,
                x="window_start",
                y="active_hashtags",
                title="Active Hashtags per Window",
                color_discrete_sequence=["#A78BFA"],
                labels={
                    "window_start": "Window Start (UTC)",
                    "active_hashtags": "Unique Hashtags"
                }
            )

            st.plotly_chart(
                style_chart(fig, height=350),
                use_container_width=True
            )

            st.caption(
                "Activity reflects simulated Kafka replay "
                "timestamps and replay volume, not original "
                "social media publication times."
            )

        # ==========================================
        # TAB 3: DATA AND EXPORT
        # ==========================================

        with tab3:

            section_title(
                "Explore Streaming Records",
                "Search hashtags and export the selected results."
            )

            search = st.text_input(
                "Search hashtags",
                placeholder="Enter a hashtag...",
                key="live_search"
            )

            filtered = selected.copy()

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

                filtered["share_percentage"] = (
                    filtered["count"]
                    / max(total_events, 1)
                    * 100
                ).round(2)

                st.caption(
                    f"{len(filtered):,} matching hashtags"
                )

                st.dataframe(
                    filtered[
                        [
                            "hashtag",
                            "count",
                            "share_percentage"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "hashtag":
                            st.column_config.TextColumn(
                                "Hashtag"
                            ),
                        "count":
                            st.column_config.NumberColumn(
                                "Event Count",
                                format="%d"
                            ),
                        "share_percentage":
                            st.column_config.ProgressColumn(
                                "Window Share",
                                format="%.2f%%",
                                min_value=0,
                                max_value=100
                            )
                    }
                )

                st.download_button(
                    "⬇ Download Window CSV",
                    data=filtered.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    file_name=(
                        "streaming_"
                        + window_start.strftime(
                            "%Y%m%d_%H%M"
                        )
                        + ".csv"
                    ),
                    mime="text/csv",
                    key="download_live_window"
                )

        # ==========================================
        # TAB 4: STREAMING DETAILS
        # ==========================================

        with tab4:

            section_title(
                "Streaming Architecture",
                "Understand how streaming results are generated."
            )

            st.markdown(
                """
                **Data Pipeline**

                WASM Dataset → Kafka Producer →
                Apache Kafka → Spark Structured Streaming →
                MongoDB → Streamlit Dashboard
                """
            )

            c1, c2, c3 = st.columns(3)

            with c1:

                metric_card(
                    "Window Duration",
                    "5 min",
                    "⏱️",
                    "Event-time window"
                )

            with c2:

                metric_card(
                    "Watermark",
                    "10 min",
                    "💧",
                    "Event-time delay threshold"
                )

            with c3:

                metric_card(
                    "Kafka Topic",
                    "arabtrend-posts",
                    "📡",
                    "Default streaming topic"
                )

            st.write("")

            with st.expander(
                "What is a time window?"
            ):

                st.write(
                    "A time window groups streaming events "
                    "into fixed five-minute intervals."
                )

            with st.expander(
                "What is a watermark?"
            ):

                st.write(
                    "Spark uses a watermark to manage late "
                    "events and determine when old windows "
                    "can be finalized."
                )

            with st.expander(
                "Why are new results delayed?"
            ):

                st.write(
                    "In sketches mode, results are stored "
                    "after the event-time watermark passes "
                    "the window end. The latest windows may "
                    "remain open when the producer stops."
                )

            with st.expander(
                "Are these real social media timestamps?"
            ):

                st.write(
                    "No. WASM timestamps are simulated "
                    "during Kafka replay because the dataset "
                    "does not provide original event times."
                )

            st.warning(
                "Auto refresh indicates dashboard polling, "
                "not whether Kafka or Spark is currently running."
            )

    live_content()
