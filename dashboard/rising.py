import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import (
    DB_NAME,
    get_streaming_hashtag_counts
)


def calculate_growth(df, current_window, previous_window):

    current = df[
        df["window_start"] == current_window
    ][["hashtag", "count"]].copy()

    previous = df[
        df["window_start"] == previous_window
    ][["hashtag", "count"]].copy()

    current = current.rename(
        columns={"count": "current_count"}
    )

    previous = previous.rename(
        columns={"count": "previous_count"}
    )

    comparison = current.merge(
        previous,
        on="hashtag",
        how="outer"
    )

    comparison["current_count"] = (
        comparison["current_count"]
        .fillna(0)
        .astype(int)
    )

    comparison["previous_count"] = (
        comparison["previous_count"]
        .fillna(0)
        .astype(int)
    )

    # Absolute change
    comparison["change"] = (
        comparison["current_count"] -
        comparison["previous_count"]
    )

    # Growth percentage
    comparison["growth_percentage"] = np.nan

    valid = comparison["previous_count"] > 0

    comparison.loc[valid, "growth_percentage"] = (
        comparison.loc[valid, "change"] /
        comparison.loc[valid, "previous_count"]
    ) * 100

    comparison["growth_percentage"] = (
        comparison["growth_percentage"].round(2)
    )

    # Trend classification
    def classify(row):

        if (
            row["previous_count"] == 0
            and row["current_count"] > 0
        ):
            return "New"

        if row["change"] > 0:
            return "Rising"

        if row["change"] < 0:
            return "Declining"

        return "Stable"

    comparison["status"] = comparison.apply(
        classify,
        axis=1
    )

    return comparison.sort_values(
        ["change", "hashtag"],
        ascending=[False, True]
    )


def render_rising_page():

    st.header("Rising Hashtags")

    st.caption(
        "Discover emerging trends by comparing "
        "consecutive five-minute windows."
    )

    if DB_NAME == "arabtrend_test":
        st.info("Test Mode — Using demonstration data")

    auto_refresh = st.toggle(
        "Enable Auto Refresh",
        value=True,
        key="rising_auto_refresh"
    )

    @st.fragment(
        run_every=5 if auto_refresh else None
    )
    def rising_content():

        if st.button("Refresh Trends"):
            st.cache_data.clear()

        try:
            df = get_streaming_hashtag_counts()

        except Exception as e:
            st.error(f"Failed to load data: {e}")
            return

        if df.empty:
            st.warning("No streaming data available.")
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

        windows = sorted(
            df["window_start"].dropna().unique(),
            reverse=True
        )

        if len(windows) < 2:

            st.warning(
                "At least two time windows are "
                "required to calculate growth."
            )

            return

        selected = st.selectbox(
            "Select Current Window",
            options=["Latest"] + windows,
            format_func=lambda w: (
                "Latest Window"
                if w == "Latest"
                else w.strftime("%Y-%m-%d %H:%M UTC")
            )
        )

        current_window = (
            windows[0]
            if selected == "Latest"
            else selected
        )

        previous_window = (
            current_window - pd.Timedelta(minutes=5)
        )

        if previous_window not in windows:

            st.warning(
                "The previous consecutive "
                "five-minute window is unavailable."
            )

            return

        st.caption(
            f"Previous Window: "
            f"{previous_window:%Y-%m-%d %H:%M} UTC"
        )

        st.caption(
            f"Current Window: "
            f"{current_window:%Y-%m-%d %H:%M} UTC"
        )

        st.info(
            "Recent window results are provisional "
            "and may change as events arrive."
        )

        comparison = calculate_growth(
            df,
            current_window,
            previous_window
        )

        rising = comparison[
            comparison["status"] == "Rising"
        ].copy()

        declining = comparison[
            comparison["status"] == "Declining"
        ].copy()

        new = comparison[
            comparison["status"] == "New"
        ].copy()

        stable = comparison[
            comparison["status"] == "Stable"
        ].copy()

        # Summary metrics
        c1, c2, c3, c4 = st.columns(4)

        c1.metric(
            "Rising Hashtags",
            len(rising)
        )

        c2.metric(
            "Declining Hashtags",
            len(declining)
        )

        c3.metric(
            "New Hashtags",
            len(new)
        )

        c4.metric(
            "Stable Hashtags",
            len(stable)
        )

        st.divider()

        # Fastest growing hashtags
        st.subheader("Top 10 Fastest Growing Hashtags")

        if rising.empty:

            st.info(
                "No rising hashtags in this window."
            )

        else:

            top10 = rising.sort_values(
                ["growth_percentage", "change"],
                ascending=[False, False]
            ).head(10)

            fig = px.bar(
                top10,
                x="growth_percentage",
                y="hashtag",
                orientation="h",
                text="growth_percentage",
                color_discrete_sequence=["#22C55E"],
                labels={
                    "growth_percentage": "Growth (%)",
                    "hashtag": "Hashtag"
                }
            )

            fig.update_traces(
                texttemplate="%{text:.2f}%",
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
                        max(
                            1,
                            top10["growth_percentage"].max()
                            * 1.25
                        )
                    ]
                )
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.divider()

        # Previous vs current window
        st.subheader("Previous vs Current Window")

        top_comparison = comparison.copy()

        top_comparison["absolute_change"] = (
            top_comparison["change"].abs()
        )

        top_comparison = top_comparison.sort_values(
            "absolute_change",
            ascending=False
        ).head(10)

        fig = px.bar(
            top_comparison,
            x="hashtag",
            y=["previous_count", "current_count"],
            barmode="group",
            color_discrete_sequence=[
                "#94A3B8",
                "#7C3AED"
            ],
            labels={
                "value": "Hashtag Count",
                "variable": "Window",
                "hashtag": "Hashtag"
            }
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.divider()

        # Complete comparison table
        st.subheader("Hashtag Trend Details")

        status_filter = st.selectbox(
            "Filter by Trend",
            [
                "All",
                "Rising",
                "Declining",
                "New",
                "Stable"
            ]
        )

        table = comparison.copy()

        if status_filter != "All":

            table = table[
                table["status"] == status_filter
            ]

        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True,
            column_config={
                "hashtag": "Hashtag",
                "previous_count": "Previous Count",
                "current_count": "Current Count",
                "change": "Count Change",
                "growth_percentage":
                    st.column_config.NumberColumn(
                        "Growth (%)",
                        format="%.2f%%"
                    ),
                "status": "Trend"
            }
        )

        st.caption(
            "New hashtags have no growth percentage "
            "because their previous count was zero."
        )

    rising_content()