
import streamlit as st
import pandas as pd
import numpy as np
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
    PRIMARY,
    SUCCESS,
    DANGER,
    MUTED
)


STATUS_COLORS = {
    "Rising": SUCCESS,
    "Declining": DANGER,
    "New": PRIMARY,
    "Stable": MUTED
}


# ==========================================
# GROWTH CALCULATION
# ==========================================

def calculate_growth(
    df,
    current_window,
    previous_window
):

    current = (
        df[df["window_start"] == current_window]
        .groupby("hashtag", as_index=False)["count"]
        .sum()
        .rename(columns={"count": "current_count"})
    )

    previous = (
        df[df["window_start"] == previous_window]
        .groupby("hashtag", as_index=False)["count"]
        .sum()
        .rename(columns={"count": "previous_count"})
    )

    result = current.merge(
        previous,
        on="hashtag",
        how="outer"
    )

    for column in [
        "current_count",
        "previous_count"
    ]:

        result[column] = (
            result[column]
            .fillna(0)
            .astype(int)
        )

    result["change"] = (
        result["current_count"]
        - result["previous_count"]
    )

    result["growth_percentage"] = (
        result["change"]
        .div(
            result["previous_count"]
            .replace(0, np.nan)
        )
        .mul(100)
        .round(2)
    )

    conditions = [
        (
            (result["previous_count"] == 0)
            &
            (result["current_count"] > 0)
        ),
        result["change"] > 0,
        result["change"] < 0
    ]

    result["status"] = np.select(
        conditions,
        ["New", "Rising", "Declining"],
        default="Stable"
    )

    return result.sort_values(
        ["change", "hashtag"],
        ascending=[False, True]
    )


# ==========================================
# DATA PREPARATION
# ==========================================

def prepare_data(df):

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

    df = df.copy()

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

    return df


def format_time(value):

    return value.strftime(
        "%d %b %Y | %H:%M UTC"
    )


# ==========================================
# RISING HASHTAGS PAGE
# ==========================================

def render_rising_page():

    page_header(
        "Rising Hashtags",
        "Discover emerging trends and track changes in hashtag activity.",
        "trending-up"
    )

    if DB_NAME != "arabtrend":

        st.info(
            f"Viewing database: {DB_NAME}"
        )

    # ==========================================
    # REFRESH SETTINGS
    # ==========================================

    with st.container(border=True):

        c1, c2, c3 = st.columns(3)

        with c1:

            auto_refresh = st.toggle(
                "Auto Refresh",
                value=True,
                key="rising_auto_refresh"
            )

        with c2:

            interval = st.selectbox(
                "Refresh Interval",
                [5, 10, 15, 30],
                format_func=lambda x: f"{x} seconds",
                disabled=not auto_refresh,
                key="rising_refresh_interval"
            )

        with c3:

            st.caption("Comparison Mode")

            st.markdown(
                "**Consecutive 5-minute windows**"
            )

    # ==========================================
    # LIVE FRAGMENT
    # ==========================================

    @st.fragment(
        run_every=interval if auto_refresh else None
    )
    def rising_content():

        if st.button(
            "Refresh Results",
            icon=":material/refresh:",
            key="refresh_rising_results"
        ):

            st.cache_data.clear()

        try:

            df = get_streaming_hashtag_counts()

            if df.empty:

                empty_state(
                    "Waiting for streaming data",
                    "At least two consecutive windows are required.",
                    "clock"
                )

                return

            df = prepare_data(df)

        except Exception as error:

            st.error(
                "Unable to load trend results."
            )

            with st.expander("Technical details"):

                st.exception(error)

            return

        windows = sorted(
            df["window_start"].unique(),
            reverse=True
        )

        if len(windows) < 2:

            empty_state(
                "Not enough time windows",
                "Wait until at least two streaming windows are available.",
                "clock"
            )

            return

        # ==========================================
        # WINDOW SELECTION
        # ==========================================

        with st.container(border=True):

            section_title(
                "Comparison Period",
                "Choose the current window to compare with the previous one."
            )

            selected = st.selectbox(
                "Current Window",
                ["Latest Available Window"] + windows,
                format_func=lambda x: (
                    x if isinstance(x, str)
                    else format_time(x)
                ),
                key="rising_selected_window"
            )

            current_window = (
                windows[0]
                if isinstance(selected, str)
                else selected
            )

            previous_window = (
                current_window
                - pd.Timedelta(minutes=5)
            )

            left, right = st.columns(2)

            with left:

                st.caption("Previous Window")

                st.markdown(
                    f"**{format_time(previous_window)}**"
                )

            with right:

                st.caption("Current Window")

                st.markdown(
                    f"**{format_time(current_window)}**"
                )

        if previous_window not in windows:

            empty_state(
                "Previous window unavailable",
                "Choose another window with a consecutive five-minute interval.",
                "clock"
            )

            return

        result = calculate_growth(
            df,
            current_window,
            previous_window
        )

        if result.empty:

            empty_state(
                "No comparison results"
            )

            return

        # ==========================================
        # METRIC CARDS
        # ==========================================

        status_counts = (
            result["status"]
            .value_counts()
            .to_dict()
        )

        c1, c2, c3, c4 = st.columns(4)

        with c1:

            metric_card(
                "Rising Hashtags",
                status_counts.get("Rising", 0),
                "trending-up",
                "Increasing frequency"
            )

        with c2:

            metric_card(
                "Declining Hashtags",
                status_counts.get("Declining", 0),
                "trending-down",
                "Decreasing frequency"
            )

        with c3:

            metric_card(
                "New Trends",
                status_counts.get("New", 0),
                "sparkles",
                "Absent in previous window"
            )

        with c4:

            metric_card(
                "Stable Hashtags",
                status_counts.get("Stable", 0),
                "minus",
                "Unchanged frequency"
            )

        st.write("")

        # ==========================================
        # TABS
        # ==========================================

        tab1, tab2, tab3, tab4 = st.tabs([
            ":material/trending_up: Growth Analysis",
            ":material/compare_arrows: Window Comparison",
            ":material/donut_large: Trend Distribution",
            ":material/table_chart: Data & Export"
        ])

        # ==========================================
        # TAB 1: GROWTH ANALYSIS
        # ==========================================

        with tab1:

            section_title(
                "Hashtag Growth",
                "Identify the fastest-growing and declining hashtags."
            )

            left, right = st.columns(2)

            with left:

                direction = st.selectbox(
                    "Trend Direction",
                    ["Rising", "Declining"],
                    key="rising_direction"
                )

            with right:

                limit = st.selectbox(
                    "Number of Hashtags",
                    [5, 10, 20],
                    index=1,
                    key="rising_limit"
                )

            growth = result[
                result["status"] == direction
            ].copy()

            if growth.empty:

                empty_state(
                    f"No {direction.lower()} hashtags",
                    "Try selecting another time window.",
                    "trending-up"
                )

            else:

                growth = (
                    growth.sort_values(
                        "growth_percentage",
                        ascending=(
                            direction == "Declining"
                        )
                    )
                    .head(limit)
                )

                fig = px.bar(
                    growth,
                    x="growth_percentage",
                    y="hashtag",
                    orientation="h",
                    text="growth_percentage",
                    color_discrete_sequence=[
                        STATUS_COLORS[direction]
                    ],
                    labels={
                        "growth_percentage": "Growth Rate",
                        "hashtag": "Hashtag"
                    }
                )

                fig.update_traces(
                    texttemplate="%{x:+.2f}%",
                    textposition="outside",
                    cliponaxis=False
                )

                fig.update_xaxes(
                    ticksuffix="%"
                )

                fig.update_yaxes(
                    title=None,
                    autorange="reversed"
                )

                st.plotly_chart(
                    style_chart(
                        fig,
                        height=max(
                            380,
                            len(growth) * 40
                        )
                    ),
                    use_container_width=True
                )

            new_trends = result[
                result["status"] == "New"
            ]

            if not new_trends.empty:

                section_title(
                    "Newly Emerging Hashtags",
                    "Hashtags not present in the previous window."
                )

                st.dataframe(
                    new_trends[
                        ["hashtag", "current_count"]
                    ],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "hashtag":
                            st.column_config.TextColumn(
                                "Hashtag"
                            ),
                        "current_count":
                            st.column_config.NumberColumn(
                                "Current Events",
                                format="%d"
                            )
                    }
                )

        # ==========================================
        # TAB 2: WINDOW COMPARISON
        # ==========================================

        with tab2:

            section_title(
                "Previous vs Current Window",
                "Compare absolute changes in hashtag frequency."
            )

            comparison = result.copy()

            comparison["absolute_change"] = (
                comparison["change"].abs()
            )

            comparison = (
                comparison.sort_values(
                    "absolute_change",
                    ascending=False
                )
                .head(10)
            )

            chart_data = comparison.melt(
                id_vars=["hashtag"],
                value_vars=[
                    "previous_count",
                    "current_count"
                ],
                var_name="period",
                value_name="events"
            )

            chart_data["period"] = (
                chart_data["period"].map({
                    "previous_count": "Previous Window",
                    "current_count": "Current Window"
                })
            )

            fig = px.bar(
                chart_data,
                x="events",
                y="hashtag",
                color="period",
                orientation="h",
                barmode="group",
                color_discrete_map={
                    "Previous Window": "#94A3B8",
                    "Current Window": PRIMARY
                },
                labels={
                    "events": "Hashtag Events",
                    "hashtag": "Hashtag",
                    "period": "Time Window"
                }
            )

            fig.update_yaxes(
                autorange="reversed",
                title=None
            )

            st.plotly_chart(
                style_chart(fig, height=500),
                use_container_width=True
            )

            previous_total = int(
                result["previous_count"].sum()
            )

            current_total = int(
                result["current_count"].sum()
            )

            c1, c2, c3 = st.columns(3)

            c1.metric(
                "Previous Window Events",
                f"{previous_total:,}"
            )

            c2.metric(
                "Current Window Events",
                f"{current_total:,}"
            )

            c3.metric(
                "Event Difference",
                f"{current_total - previous_total:+,}"
            )

        # ==========================================
        # TAB 3: TREND DISTRIBUTION
        # ==========================================

        with tab3:

            section_title(
                "Trend Status Distribution",
                "Understand how hashtags are changing between windows."
            )

            distribution = (
                result["status"]
                .value_counts()
                .rename_axis("status")
                .reset_index(name="hashtags")
            )

            left, right = st.columns(2)

            with left:

                fig = px.pie(
                    distribution,
                    names="status",
                    values="hashtags",
                    color="status",
                    color_discrete_map=STATUS_COLORS,
                    hole=0.65
                )

                fig.update_traces(
                    textinfo="percent+label",
                    textposition="inside"
                )

                fig = style_chart(
                    fig,
                    height=400
                )

                fig.update_layout(
                    annotations=[
                        dict(
                            text=(
                                f"<b>{len(result)}</b>"
                                "<br>Hashtags"
                            ),
                            x=0.5,
                            y=0.5,
                            showarrow=False,
                            font_size=16
                        )
                    ]
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

            with right:

                with st.container(border=True):

                    st.subheader("Trend Summary")

                    for status in [
                        "Rising",
                        "Declining",
                        "New",
                        "Stable"
                    ]:

                        count = status_counts.get(
                            status, 0
                        )

                        share = count / len(result)

                        st.markdown(
                            f"**{status} — {count} hashtags**"
                        )

                        st.progress(
                            share,
                            text=f"{share * 100:.1f}%"
                        )

        # ==========================================
        # TAB 4: DATA AND EXPORT
        # ==========================================

        with tab4:

            section_title(
                "Explore Trend Results",
                "Search, filter and export hashtag comparisons."
            )

            left, right = st.columns(2)

            with left:

                search = st.text_input(
                    "Search Hashtags",
                    placeholder="Enter a hashtag...",
                    key="rising_search"
                )

            with right:

                statuses = st.multiselect(
                    "Trend Status",
                    ["Rising", "Declining", "New", "Stable"],
                    default=[
                        "Rising",
                        "Declining",
                        "New",
                        "Stable"
                    ],
                    key="rising_status_filter"
                )

            filtered = result[
                result["status"].isin(statuses)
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

            if filtered.empty:

                empty_state(
                    "No matching hashtags",
                    "Try changing the selected filters.",
                    "search"
                )

            else:

                display = filtered[
                    [
                        "hashtag",
                        "previous_count",
                        "current_count",
                        "change",
                        "growth_percentage",
                        "status"
                    ]
                ].copy()

                def highlight_status(value):

                    color = STATUS_COLORS.get(
                        value,
                        MUTED
                    )

                    return (
                        f"color: {color};"
                        "font-weight: bold;"
                    )

                styled = (
                    display.style.map(
                        highlight_status,
                        subset=["status"]
                    )
                )

                st.caption(
                    f"{len(filtered):,} matching hashtags"
                )

                st.dataframe(
                    styled,
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "hashtag":
                            st.column_config.TextColumn(
                                "Hashtag"
                            ),
                        "previous_count":
                            st.column_config.NumberColumn(
                                "Previous",
                                format="%d"
                            ),
                        "current_count":
                            st.column_config.NumberColumn(
                                "Current",
                                format="%d"
                            ),
                        "change":
                            st.column_config.NumberColumn(
                                "Difference",
                                format="%+d"
                            ),
                        "growth_percentage":
                            st.column_config.NumberColumn(
                                "Growth",
                                format="%.2f%%"
                            ),
                        "status":
                            st.column_config.TextColumn(
                                "Trend"
                            )
                    }
                )

                export_data = filtered.copy()

                export_data["previous_window"] = (
                    previous_window
                )

                export_data["current_window"] = (
                    current_window
                )

                st.download_button(
                    label="Download Trend Results",
                    icon=":material/download:",
                    data=export_data.to_csv(
                        index=False
                    ).encode("utf-8-sig"),
                    file_name="rising_hashtags.csv",
                    mime="text/csv",
                    key="download_rising_results"
                )

            st.caption(
                "New hashtags have no defined growth "
                "percentage because their previous count is zero."
            )

        # ==========================================
        # METHODOLOGY
        # ==========================================

        st.divider()

        with st.expander(
            "How are rising hashtags calculated?",
            icon=":material/info:"
        ):

            st.latex(
                r"Growth\ Rate = "
                r"\frac{Current-Previous}{Previous}"
                r"\times 100"
            )

            st.markdown(
                """
                - **Rising:** Current count is greater than previous count.
                - **Declining:** Current count is lower than previous count.
                - **New:** Previous count is zero and current count is positive.
                - **Stable:** Both counts are equal.
                """
            )

            st.info(
                "The comparison uses consecutive five-minute "
                "event-time windows."
            )

        st.caption(
            "Trends reflect simulated Kafka replay activity. "
            "Differences in replay volume may influence growth "
            "rates and do not necessarily represent real-world "
            "changes in hashtag popularity."
        )

        st.caption(
            "Dashboard checked at: "
            + pd.Timestamp.now(tz="UTC").strftime(
                "%H:%M:%S UTC"
            )
        )

    rising_content()
