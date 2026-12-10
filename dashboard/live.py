import streamlit as st
import pandas as pd
import plotly.express as px

from database import (
    DB_NAME,
    get_streaming_hashtag_counts
)


def render_live_page():

    st.header("Live Streaming Analytics")

    st.caption(
        "Real-time hashtag analytics using Apache Kafka, "
        "Spark Structured Streaming and MongoDB."
    )

    if DB_NAME == "arabtrend_test":
        st.info("Test Mode — Using demonstration data")

    col1, col2 = st.columns(2)

    with col1:
        auto_refresh = st.toggle(
            "Enable Auto Refresh",
            value=True
        )

    with col2:
        refresh_interval = st.selectbox(
            "Refresh Interval",
            [5, 10, 15, 30],
            index=0,
            format_func=lambda x: f"{x} seconds"
        )

    @st.fragment(
        run_every=refresh_interval if auto_refresh else None
    )
    def live_content():

        if st.button("Refresh Live Data"):
            st.cache_data.clear()

        try:
            df = get_streaming_hashtag_counts()

        except Exception as e:
            st.error(f"Failed to load streaming data: {e}")
            return

        if df.empty:
            st.warning(
                "No streaming data available yet. "
                "Waiting for incoming Kafka events."
            )
            return

        required = [
            "hashtag",
            "window_start",
            "window_end",
            "count"
        ]

        if not all(c in df.columns for c in required):
            st.error("Invalid streaming data schema.")
            return

        df = df.copy()

        # Convert MongoDB timestamps
        df["window_start"] = pd.to_datetime(
            df["window_start"],
            utc=True
        )

        df["window_end"] = pd.to_datetime(
            df["window_end"],
            utc=True
        )

        df["count"] = pd.to_numeric(
            df["count"],
            errors="raise"
        )

        df = df.sort_values(
            ["window_start", "count"],
            ascending=[False, False]
        )

        # Build window selection
        windows = (
            df[["window_start", "window_end"]]
            .drop_duplicates()
            .sort_values(
                "window_start",
                ascending=False
            )
        )

        window_options = list(
            windows.itertuples(index=False, name=None)
        )

        def format_window(window):

            start, end = window

            return (
                f"{start:%Y-%m-%d %H:%M} - "
                f"{end:%H:%M} UTC"
            )

        selected_window = st.selectbox(
            "Select Time Window",
            options=["Latest"] + window_options,
            format_func=lambda w: (
                "Latest Window"
                if w == "Latest"
                else format_window(w)
            )
        )

        if selected_window == "Latest":
            selected_window = window_options[0]

        selected_start, selected_end = selected_window

        filtered = df[
            (df["window_start"] == selected_start) &
            (df["window_end"] == selected_end)
        ].copy()

        filtered = filtered.sort_values(
            ["count", "hashtag"],
            ascending=[False, True]
        )

        if filtered.empty:
            st.warning("No data for this window.")
            return

        st.caption(
            f"Selected Window: "
            f"{format_window(selected_window)}"
        )

        st.caption(
            "Recent window counts may change "
            "as more events arrive."
        )

        # Summary metrics
        total_events = int(filtered["count"].sum())

        unique_hashtags = filtered["hashtag"].nunique()

        top_hashtag = filtered.iloc[0]["hashtag"]

        top_count = int(filtered.iloc[0]["count"])

        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Hashtag Events",
            f"{total_events:,}"
        )

        c2.metric(
            "Active Hashtags",
            f"{unique_hashtags:,}"
        )

        c3.metric(
            "Trending Hashtag",
            top_hashtag
        )

        c4.metric(
            "Top Hashtag Count",
            f"{top_count:,}"
        )

        st.divider()

        # Top 10 hashtags
        st.subheader("Top 10 Trending Hashtags")

        top10 = filtered.head(10)

        fig = px.bar(
            top10,
            x="count",
            y="hashtag",
            orientation="h",
            text="count",
            color_discrete_sequence=["#7C3AED"],
            labels={
                "count": "Hashtag Count",
                "hashtag": "Hashtag"
            }
        )

        fig.update_traces(
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            height=450,
            showlegend=False,
            yaxis=dict(
                categoryorder="total ascending"
            ),
            xaxis=dict(
                range=[
                    0,
                    max(1, top10["count"].max() * 1.2)
                ],
                tickmode="auto",
                nticks=8,
                tickformat=",d"
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.divider()

        # All hashtags
        st.subheader("Window Hashtag Details")

        search = st.text_input(
            "Search for a hashtag",
            key="live_hashtag_search"
        )

        table = filtered.copy()

        if search:
            table = table[
                table["hashtag"].str.contains(
                    search,
                    case=False,
                    regex=False,
                    na=False
                )
            ]

        st.dataframe(
            table[
                [
                    "hashtag",
                    "count",
                    "window_start",
                    "window_end"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        # Activity over time
        st.subheader("Streaming Activity Over Time")

        activity = (
            df.groupby(
                "window_start",
                as_index=False
            )["count"]
            .sum()
            .sort_values("window_start")
        )

        fig = px.line(
            activity,
            x="window_start",
            y="count",
            markers=True,
            labels={
                "window_start": "Time Window (UTC)",
                "count": "Total Hashtag Events"
            }
        )

        fig.update_traces(
            line_color="#7C3AED",
            line_width=3
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        # Last update
        if "updated_at" in df.columns:

            last_update = pd.to_datetime(
                df["updated_at"],
                utc=True,
                errors="coerce"
            ).max()

            if pd.notna(last_update):
                st.caption(
                    f"Last database update: "
                    f"{last_update:%Y-%m-%d %H:%M:%S} UTC"
                )

        st.caption(
            "Window Duration: 5 minutes | "
            "Watermark: 10 minutes"
        )

    live_content()