import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import (
    DB_NAME,
    get_cms_results,
    get_hll_results
)


def calculate_errors(df, exact_col, estimated_col):

    df = df.copy()

    df[exact_col] = pd.to_numeric(
        df[exact_col],
        errors="raise"
    )

    df[estimated_col] = pd.to_numeric(
        df[estimated_col],
        errors="raise"
    )

    # Absolute error
    df["absolute_error"] = (
        df[estimated_col] - df[exact_col]
    ).abs()

    # Relative error
    df["relative_error"] = np.nan

    valid = df[exact_col] > 0

    df.loc[valid, "relative_error"] = (
        df.loc[valid, "absolute_error"] /
        df.loc[valid, exact_col]
    ) * 100

    df["relative_error"] = (
        df["relative_error"].round(4)
    )

    return df


def prepare_windows(df):

    df = df.copy()

    df["window_start"] = pd.to_datetime(
        df["window_start"],
        utc=True
    )

    df["window_end"] = pd.to_datetime(
        df["window_end"],
        utc=True
    )

    return df


def select_window(df, key):

    windows = (
        df[["window_start", "window_end"]]
        .drop_duplicates()
        .sort_values(
            "window_start",
            ascending=False
        )
    )

    options = list(
        windows.itertuples(index=False, name=None)
    )

    selected = st.selectbox(
        "Select Time Window",
        options=["Latest"] + options,
        key=key,
        format_func=lambda w: (
            "Latest Window"
            if w == "Latest"
            else (
                f"{w[0]:%Y-%m-%d %H:%M} - "
                f"{w[1]:%H:%M} UTC"
            )
        )
    )

    if selected == "Latest":
        selected = options[0]

    start, end = selected

    st.caption(
        f"Selected Window: "
        f"{start:%Y-%m-%d %H:%M} - "
        f"{end:%H:%M} UTC"
    )

    return df[
        (df["window_start"] == start) &
        (df["window_end"] == end)
    ].copy()


# ==========================================
# Count-Min Sketch
# ==========================================

def render_cms():

    st.subheader("Count-Min Sketch")

    st.caption(
        "Compare exact hashtag frequencies "
        "with approximate CMS frequencies."
    )

    df = get_cms_results()

    if df.empty:

        st.warning(
            "No Count-Min Sketch results available yet."
        )

        return

    required = [
        "hashtag",
        "window_start",
        "window_end",
        "exact_count",
        "estimated_count"
    ]

    if not all(c in df.columns for c in required):

        st.error("Invalid CMS data schema.")

        return

    df = prepare_windows(df)

    df = calculate_errors(
        df,
        "exact_count",
        "estimated_count"
    )

    selected = select_window(
        df,
        "cms_window"
    )

    if selected.empty:
        return

    selected = selected.sort_values(
        ["exact_count", "hashtag"],
        ascending=[False, True]
    )

    # Summary metrics
    average_error = selected["relative_error"].mean()

    max_error = selected["relative_error"].max()

    total_hashtags = selected["hashtag"].nunique()

    exact_matches = int(
        (
            selected["exact_count"] ==
            selected["estimated_count"]
        ).sum()
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Hashtags Evaluated",
        total_hashtags
    )

    c2.metric(
        "Average Relative Error",
        f"{average_error:.2f}%"
        if pd.notna(average_error)
        else "N/A"
    )

    c3.metric(
        "Maximum Relative Error",
        f"{max_error:.2f}%"
        if pd.notna(max_error)
        else "N/A"
    )

    c4.metric(
        "Exact Matches",
        exact_matches
    )

    # Validate standard CMS behavior
    if (
        selected["estimated_count"] <
        selected["exact_count"]
    ).any():

        st.warning(
            "Some CMS estimates are below exact counts. "
            "Check the sketch implementation and input data."
        )

    st.divider()

    # Exact vs approximate chart
    st.subheader("Exact vs Estimated Counts")

    top10 = selected.head(10)

    fig = px.bar(
        top10,
        x="hashtag",
        y=["exact_count", "estimated_count"],
        barmode="group",
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ],
        labels={
            "value": "Count",
            "variable": "Counting Method",
            "hashtag": "Hashtag"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # Error analysis
    st.subheader("Relative Error by Hashtag")

    errors = (
        selected.dropna(
            subset=["relative_error"]
        )
        .sort_values(
            "relative_error",
            ascending=False
        )
        .head(10)
    )

    if not errors.empty:

        fig = px.bar(
            errors,
            x="relative_error",
            y="hashtag",
            orientation="h",
            text="relative_error",
            color_discrete_sequence=["#F59E0B"],
            labels={
                "relative_error": "Relative Error (%)",
                "hashtag": "Hashtag"
            }
        )

        fig.update_traces(
            texttemplate="%{text:.2f}%",
            textposition="outside",
            cliponaxis=False
        )

        fig.update_layout(
            yaxis=dict(
                categoryorder="total ascending"
            ),
            xaxis=dict(
                range=[
                    0,
                    max(
                        1,
                        errors["relative_error"].max()
                        * 1.3
                    )
                ]
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.divider()

    # Complete results
    st.subheader("CMS Comparison Details")

    st.dataframe(
        selected[
            [
                "hashtag",
                "exact_count",
                "estimated_count",
                "absolute_error",
                "relative_error"
            ]
        ],
        use_container_width=True,
        hide_index=True,
        column_config={
            "hashtag": "Hashtag",
            "exact_count": "Exact Count",
            "estimated_count": "Estimated Count",
            "absolute_error": "Absolute Error",
            "relative_error":
                st.column_config.NumberColumn(
                    "Relative Error (%)",
                    format="%.4f%%"
                )
        }
    )


# ==========================================
# HyperLogLog
# ==========================================

def render_hll():

    st.subheader("HyperLogLog")

    st.caption(
        "Estimate the number of distinct post IDs "
        "within each time window."
    )

    df = get_hll_results()

    if df.empty:

        st.warning(
            "No HyperLogLog results available yet."
        )

        return

    required = [
        "window_start",
        "window_end",
        "exact_distinct",
        "estimated_distinct"
    ]

    if not all(c in df.columns for c in required):

        st.error("Invalid HLL data schema.")

        return

    df = prepare_windows(df)

    df = calculate_errors(
        df,
        "exact_distinct",
        "estimated_distinct"
    )

    selected = select_window(
        df,
        "hll_window"
    )

    if selected.empty:
        return

    if len(selected) != 1:

        st.error(
            "Expected one HLL result per window."
        )

        return

    result = selected.iloc[0]

    exact = int(result["exact_distinct"])

    estimated = int(result["estimated_distinct"])

    absolute_error = int(result["absolute_error"])

    relative_error = result["relative_error"]

    # Summary metrics
    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Exact Unique Posts",
        f"{exact:,}"
    )

    c2.metric(
        "Estimated Unique Posts",
        f"{estimated:,}"
    )

    c3.metric(
        "Absolute Error",
        f"{absolute_error:,}"
    )

    c4.metric(
        "Relative Error",
        f"{relative_error:.2f}%"
        if pd.notna(relative_error)
        else "N/A"
    )

    st.divider()

    # Selected window comparison
    st.subheader("Exact vs Estimated Unique Posts")

    comparison = pd.DataFrame({
        "Method": [
            "Exact Count",
            "HyperLogLog"
        ],
        "Unique Posts": [
            exact,
            estimated
        ]
    })

    fig = px.bar(
        comparison,
        x="Method",
        y="Unique Posts",
        color="Method",
        text="Unique Posts",
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ]
    )

    fig.update_traces(
        textposition="outside",
        cliponaxis=False
    )

    fig.update_layout(
        showlegend=False,
        yaxis=dict(
            range=[
                0,
                max(1, max(exact, estimated) * 1.2)
            ]
        )
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # Results over time
    st.subheader("Distinct Posts Over Time")

    history = df.sort_values("window_start")

    fig = px.line(
        history,
        x="window_start",
        y=[
            "exact_distinct",
            "estimated_distinct"
        ],
        markers=True,
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ],
        labels={
            "window_start": "Time Window (UTC)",
            "value": "Unique Posts",
            "variable": "Counting Method"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    st.subheader("HyperLogLog Details")

    st.dataframe(
        history[
            [
                "window_start",
                "window_end",
                "exact_distinct",
                "estimated_distinct",
                "absolute_error",
                "relative_error"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "HyperLogLog estimates distinct post IDs, "
        "not distinct users."
    )


# ==========================================
# Main Page
# ==========================================

def render_probabilistic_page():

    st.header("Probabilistic Analytics")

    st.caption(
        "Evaluate approximate counting techniques "
        "against exact Spark analytics."
    )

    if DB_NAME == "arabtrend_test":

        st.info(
            "Test Mode — Synthetic demonstration results"
        )

    auto_refresh = st.toggle(
        "Enable Auto Refresh",
        value=True,
        key="probabilistic_auto_refresh"
    )

    method = st.radio(
        "Select Algorithm",
        [
            "Count-Min Sketch",
            "HyperLogLog"
        ],
        horizontal=True
    )

    @st.fragment(
        run_every=5 if auto_refresh else None
    )
    def probabilistic_content():

        if st.button("Refresh Results"):
            st.cache_data.clear()

        try:

            if method == "Count-Min Sketch":

                render_cms()

            else:

                render_hll()

        except Exception as e:

            st.error(
                f"Failed to load probabilistic results: {e}"
            )

    probabilistic_content()