
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import (
    DB_NAME,
    get_cms_results,
    get_hll_results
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


COLORS = {
    "Exact": "#64748B",
    "Estimated": PRIMARY
}


# ==========================================
# DATA PREPARATION
# ==========================================

def prepare_windows(df):

    df = df.copy()

    for column in ["window_start", "window_end"]:

        df[column] = pd.to_datetime(
            df[column],
            utc=True,
            errors="coerce"
        )

    return df.dropna(
        subset=["window_start", "window_end"]
    )


def calculate_errors(df, exact, estimated):

    df = df.copy()

    df[exact] = pd.to_numeric(
        df[exact],
        errors="coerce"
    )

    df[estimated] = pd.to_numeric(
        df[estimated],
        errors="coerce"
    )

    df = df.dropna(
        subset=[exact, estimated]
    )

    df["absolute_error"] = (
        df[estimated] - df[exact]
    ).abs()

    df["relative_error"] = (
        df["absolute_error"]
        .div(df[exact].replace(0, np.nan))
        .mul(100)
        .round(4)
    )

    return df


def format_window(window):

    start, end = window

    return (
        f"{start.strftime('%d %b %Y | %H:%M')}"
        f" - {end.strftime('%H:%M')} UTC"
    )


def format_error(value):

    if pd.isna(value):
        return "N/A"

    return f"{value:.4f}%"


# ==========================================
# WINDOW SELECTOR
# ==========================================

def select_window(df, key):

    windows = list(
        df[["window_start", "window_end"]]
        .drop_duplicates()
        .sort_values(
            "window_start",
            ascending=False
        )
        .itertuples(index=False, name=None)
    )

    if not windows:
        return df.iloc[0:0]

    with st.container(border=True):

        selected = st.selectbox(
            "Select Time Window",
            ["Latest Available Window"] + windows,
            format_func=lambda x: (
                x if isinstance(x, str)
                else format_window(x)
            ),
            key=key
        )

        window = (
            windows[0]
            if isinstance(selected, str)
            else selected
        )

        st.caption(format_window(window))

    return df[
        (df["window_start"] == window[0])
        &
        (df["window_end"] == window[1])
    ].copy()


# ==========================================
# COUNT-MIN SKETCH
# ==========================================

def render_cms():

    section_title(
        "Count-Min Sketch",
        "Estimate hashtag frequencies using a compact probabilistic data structure."
    )

    df = get_cms_results()

    if df.empty:

        empty_state(
            "No CMS results available",
            "Run the streaming job in sketches mode.",
            "calculator"
        )

        return

    required = {
        "hashtag",
        "window_start",
        "window_end",
        "exact_count",
        "estimated_count"
    }

    missing = required - set(df.columns)

    if missing:

        st.error(
            f"Missing columns: {sorted(missing)}"
        )

        return

    df = prepare_windows(df)

    df = calculate_errors(
        df,
        "exact_count",
        "estimated_count"
    )

    selected = select_window(
        df,
        "cms_selected_window"
    )

    if selected.empty:

        empty_state(
            "No results in selected window"
        )

        return

    selected = selected.sort_values(
        "exact_count",
        ascending=False
    )

    mean_error = selected["relative_error"].mean()

    max_error = selected["relative_error"].max()

    exact_matches = int(
        (selected["absolute_error"] == 0).sum()
    )

    match_rate = (
        exact_matches / len(selected) * 100
    )

    # ==========================================
    # METRIC CARDS
    # ==========================================

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        metric_card(
            "Evaluated Hashtags",
            f"{selected['hashtag'].nunique():,}",
            "hash",
            "Hashtags in selected window"
        )

    with c2:

        metric_card(
            "Mean Relative Error",
            format_error(mean_error),
            "target",
            "Average estimation error"
        )

    with c3:

        metric_card(
            "Maximum Relative Error",
            format_error(max_error),
            "gauge",
            "Largest relative error"
        )

    with c4:

        metric_card(
            "Exact Match Rate",
            f"{match_rate:.2f}%",
            "check",
            f"{exact_matches} exact matches"
        )

    st.write("")

    if (
        selected["estimated_count"]
        < selected["exact_count"]
    ).any():

        st.warning(
            "Some estimates are below their exact counts. "
            "Verify the CMS implementation and input consistency."
        )

    tab1, tab2, tab3, tab4 = st.tabs([
        ":material/compare_arrows: Comparison",
        ":material/analytics: Error Analysis",
        ":material/table_chart: Data & Export",
        ":material/info: About CMS"
    ])

    # ==========================================
    # COMPARISON
    # ==========================================


    with tab1:

        section_title(
            "Exact vs Estimated Frequencies",
            "Compare exact hashtag counts with Count-Min Sketch estimates."
        )

        # ======================================
        # FILTER CONTROLS
        # ======================================

        with st.container(border=True):

            c1, c2 = st.columns(2)

            with c1:

                limit = st.selectbox(
                    "Number of Hashtags",
                    [5, 10, 15, 20, 50],
                    index=1,
                    key="cms_top_limit"
                )

            with c2:

                sort_by = st.selectbox(
                    "Sort Results By",
                    [
                        "Highest Frequency",
                        "Highest Error",
                        "Hashtag Name"
                    ],
                    key="cms_sort_by"
                )

        chart_source = selected.copy()

        if sort_by == "Highest Frequency":

            chart_source = chart_source.sort_values(
                "exact_count",
                ascending=False
            )

        elif sort_by == "Highest Error":

            chart_source = chart_source.sort_values(
                "relative_error",
                ascending=False,
                na_position="last"
            )

        else:

            chart_source = chart_source.sort_values(
                "hashtag"
            )

        top = chart_source.head(limit).copy()

        # ======================================
        # COMPARISON SUMMARY
        # ======================================

        total_exact = int(
            top["exact_count"].sum()
        )

        total_estimated = int(
            top["estimated_count"].sum()
        )

        total_error = int(
            top["absolute_error"].sum()
        )

        c1, c2, c3 = st.columns(3)

        with c1:

            metric_card(
                "Total Exact Count",
                f"{total_exact:,}",
                "database",
                "Displayed hashtags"
            )

        with c2:

            metric_card(
                "Total CMS Estimate",
                f"{total_estimated:,}",
                "calculator",
                "Displayed hashtags"
            )

        with c3:

            metric_card(
                "Total Absolute Error",
                f"{total_error:,}",
                "target",
                "Sum of estimation errors"
            )

        st.write("")

        # ======================================
        # CHART DATA
        # ======================================

        chart_data = top.melt(
            id_vars=[
                "hashtag",
                "absolute_error",
                "relative_error"
            ],
            value_vars=[
                "exact_count",
                "estimated_count"
            ],
            var_name="method",
            value_name="count"
        )

        chart_data["method"] = (
            chart_data["method"].map({
                "exact_count": "Exact Count",
                "estimated_count": "CMS Estimate"
            })
        )

        # ======================================
        # COMPARISON CHART
        # ======================================

        fig = px.bar(
            chart_data,
            x="count",
            y="hashtag",
            color="method",
            orientation="h",
            barmode="group",
            text="count",
            color_discrete_map={
                "Exact Count": "#94A3B8",
                "CMS Estimate": "#7C3AED"
            },
            category_orders={
                "method": [
                    "Exact Count",
                    "CMS Estimate"
                ],
                "hashtag": top["hashtag"].tolist()
            },
            custom_data=[
                "absolute_error",
                "relative_error"
            ]
        )

        fig = style_chart(
            fig,
            height=max(350, len(top) * 48 + 100)
        )

        fig.update_traces(
            texttemplate="%{x:,.0f}",
            textposition="outside",
            textfont=dict(
                size=12,
                color="#334155"
            ),
            cliponaxis=False,
            marker_line_width=0,
            hovertemplate=(
                "<b>%{y}</b><br><br>"
                "Frequency: %{x:,.0f}<br>"
                "Absolute Error: %{customdata[0]:,.0f}<br>"
                "Relative Error: %{customdata[1]:.4f}%"
                "<extra>%{fullData.name}</extra>"
            )
        )

        max_count = max(
            float(top["exact_count"].max()),
            float(top["estimated_count"].max()),
            1
        )

        fig.update_layout(
            bargap=0.30,
            bargroupgap=0.12,
            barcornerradius=5,

            legend=dict(
                title_text="",
                orientation="h",
                x=0.5,
                xanchor="center",
                y=1.08,
                yanchor="bottom",
                font=dict(size=13)
            ),

            margin=dict(
                l=25,
                r=45,
                t=65,
                b=45
            ),

            hovermode="closest",

            hoverlabel=dict(
                bgcolor="#FFFFFF",
                bordercolor="#DDD6FE",
                font_size=13,
                font_color="#0F172A"
            )
        )

        fig.update_xaxes(
            title="Hashtag Frequency",
            range=[0, max_count * 1.25],
            tickformat=",d",
            nticks=7,
            gridcolor="#F1F5F9",
            zeroline=False
        )

        fig.update_yaxes(
            title=None,
            autorange="reversed",
            showgrid=False,
            automargin=True,
            tickfont=dict(
                family="Tahoma, Arial, sans-serif",
                size=13,
                color="#334155"
            )
        )

        with st.container(border=True):

            st.plotly_chart(
                fig,
                use_container_width=True,
                config={
                    "displayModeBar": False,
                    "displaylogo": False,
                    "scrollZoom": False,
                    "responsive": True
                },
                key="cms_comparison_chart"
            )

        # ======================================
        # DYNAMIC INSIGHT
        # ======================================

        matching = int(
            (top["absolute_error"] == 0).sum()
        )

        match_percentage = (
            matching / len(top) * 100
        )

        if matching == len(top):

            st.success(
                f"All {len(top)} displayed hashtags "
                "have exact matching CMS estimates.",
                icon=":material/check_circle:"
            )

        else:

            st.info(
                f"{matching} out of {len(top)} hashtags "
                f"have exact matching estimates "
                f"({match_percentage:.2f}%).",
                icon=":material/analytics:"
            )

        # ======================================
        # DETAILED COMPARISON
        # ======================================

        with st.expander(
            "View Detailed Comparison",
            icon=":material/table_chart:"
        ):

            details = top[[
                "hashtag",
                "exact_count",
                "estimated_count",
                "absolute_error",
                "relative_error"
            ]].copy()

            details["status"] = np.where(
                details["absolute_error"] == 0,
                "Exact Match",
                "Approximate"
            )

            def color_status(value):

                color = (
                    "#059669"
                    if value == "Exact Match"
                    else "#7C3AED"
                )

                return (
                    f"color: {color};"
                    "font-weight: bold;"
                )

            st.dataframe(
                details.style.map(
                    color_status,
                    subset=["status"]
                ),
                hide_index=True,
                use_container_width=True,
                column_config={
                    "hashtag": "Hashtag",
                    "exact_count": "Exact Count",
                    "estimated_count": "CMS Estimate",
                    "absolute_error": "Absolute Error",
                    "relative_error":
                        st.column_config.NumberColumn(
                            "Relative Error",
                            format="%.4f%%"
                        ),
                    "status": "Result"
                }
            )


    # ==========================================
    # ERROR ANALYSIS
    # ==========================================

    with tab2:

        section_title(
            "Estimation Error",
            "Identify hashtags with the highest relative error."
        )

        error_data = (
            selected.dropna(
                subset=["relative_error"]
            )
            .sort_values(
                "relative_error",
                ascending=False
            )
            .head(15)
        )

        if error_data.empty:

            empty_state(
                "No defined relative errors"
            )

        elif (
            error_data["relative_error"] == 0
        ).all():

            st.success(
                "All displayed hashtags have zero relative error.",
                icon=":material/check_circle:"
            )

        else:

            fig = px.bar(
                error_data,
                x="relative_error",
                y="hashtag",
                orientation="h",
                text="relative_error",
                color_discrete_sequence=[DANGER],
                labels={
                    "relative_error": "Relative Error",
                    "hashtag": "Hashtag"
                }
            )

            fig.update_traces(
                texttemplate="%{x:.4f}%",
                textposition="outside",
                cliponaxis=False
            )

            fig.update_xaxes(
                ticksuffix="%"
            )

            fig.update_yaxes(
                autorange="reversed"
            )

            st.plotly_chart(
                style_chart(fig, height=500),
                use_container_width=True
            )

        distribution = pd.DataFrame({
            "result": [
                "Exact Match",
                "Non-exact Estimate"
            ],
            "hashtags": [
                exact_matches,
                len(selected) - exact_matches
            ]
        })

        fig = px.pie(
            distribution,
            names="result",
            values="hashtags",
            hole=0.65,
            color="result",
            color_discrete_map={
                "Exact Match": SUCCESS,
                "Non-exact Estimate": PRIMARY
            },
            title="Exact Match Distribution"
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )

    # ==========================================
    # DATA AND EXPORT
    # ==========================================

    with tab3:

        search = st.text_input(
            "Search Hashtags",
            placeholder="Enter a hashtag...",
            key="cms_search"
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

        errors_only = st.toggle(
            "Show Non-exact Estimates Only",
            key="cms_errors_only"
        )

        if errors_only:

            filtered = filtered[
                filtered["absolute_error"] > 0
            ]

        st.caption(
            f"{len(filtered):,} matching records"
        )

        st.dataframe(
            filtered[[
                "hashtag",
                "exact_count",
                "estimated_count",
                "absolute_error",
                "relative_error"
            ]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "hashtag": "Hashtag",
                "exact_count": "Exact Count",
                "estimated_count": "Estimated Count",
                "absolute_error": "Absolute Error",
                "relative_error":
                    st.column_config.NumberColumn(
                        "Relative Error",
                        format="%.4f%%"
                    )
            }
        )

        st.download_button(
            "Download CMS Results",
            icon=":material/download:",
            data=filtered.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="cms_results.csv",
            mime="text/csv",
            key="download_cms"
        )

    # ==========================================
    # METHODOLOGY
    # ==========================================

    with tab4:

        st.markdown(
            """
            Count-Min Sketch estimates the frequency
            of items in a data stream using multiple
            hash functions and a fixed-size counter array.

            It is useful when storing exact counts
            for every distinct item is expensive.

            Standard CMS may overestimate frequencies
            because of hash collisions.
            """
        )

        st.latex(
            r"\hat{f}(x)=\min_i C[i,h_i(x)]"
        )

        st.latex(
            r"Relative\ Error="
            r"\frac{|Estimated-Exact|}{Exact}"
            r"\times100"
        )

        st.info(
            "A zero error in one window does not guarantee "
            "zero error for every dataset or configuration."
        )


# ==========================================
# HYPERLOGLOG
# ==========================================

def render_hll():

    section_title(
        "HyperLogLog",
        "Estimate the number of distinct post IDs using compact memory."
    )

    df = get_hll_results()

    if df.empty:

        empty_state(
            "No HLL results available",
            "Run the streaming job in sketches mode.",
            "layers"
        )

        return

    required = {
        "window_start",
        "window_end",
        "exact_distinct",
        "estimated_distinct"
    }

    missing = required - set(df.columns)

    if missing:

        st.error(
            f"Missing columns: {sorted(missing)}"
        )

        return

    df = prepare_windows(df)

    df = calculate_errors(
        df,
        "exact_distinct",
        "estimated_distinct"
    )

    selected = select_window(
        df,
        "hll_selected_window"
    )

    if selected.empty:

        empty_state(
            "No results in selected window"
        )

        return

    if len(selected) != 1:

        st.error(
            "Expected one HLL result per time window."
        )

        return

    row = selected.iloc[0]

    exact = int(row["exact_distinct"])

    estimated = int(row["estimated_distinct"])

    absolute_error = int(row["absolute_error"])

    relative_error = row["relative_error"]

    # ==========================================
    # METRIC CARDS
    # ==========================================

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        metric_card(
            "Exact Distinct Posts",
            f"{exact:,}",
            "file-text",
            "Exact distinct post IDs"
        )

    with c2:

        metric_card(
            "Estimated Distinct Posts",
            f"{estimated:,}",
            "calculator",
            "HyperLogLog estimate"
        )

    with c3:

        metric_card(
            "Absolute Error",
            f"{absolute_error:,}",
            "target",
            "Difference from exact count"
        )

    with c4:

        metric_card(
            "Relative Error",
            format_error(relative_error),
            "gauge",
            "Percentage estimation error"
        )

    st.write("")

    tab1, tab2, tab3, tab4 = st.tabs([
        ":material/compare_arrows: Comparison",
        ":material/timeline: Accuracy Timeline",
        ":material/table_chart: Data & Export",
        ":material/info: About HLL"
    ])

    # ==========================================
    # COMPARISON
    # ==========================================

    with tab1:

        left, right = st.columns([2, 1])

        with left:

            comparison = pd.DataFrame({
                "method": ["Exact", "Estimated"],
                "posts": [exact, estimated]
            })

            fig = px.bar(
                comparison,
                x="method",
                y="posts",
                color="method",
                text="posts",
                color_discrete_map=COLORS,
                title="Distinct Post Count Comparison"
            )

            fig.update_traces(
                texttemplate="%{y:,.0f}",
                textposition="outside"
            )

            fig.update_yaxes(
                range=[
                    0,
                    max(exact, estimated, 1) * 1.2
                ]
            )

            fig.update_layout(
                showlegend=False
            )

            st.plotly_chart(
                style_chart(fig, height=420),
                use_container_width=True
            )

        with right:

            with st.container(border=True):

                st.subheader("Estimate Summary")

                if estimated == exact:

                    st.success(
                        "Exact match",
                        icon=":material/check_circle:"
                    )

                elif estimated > exact:

                    st.info(
                        f"Overestimated by "
                        f"{estimated - exact:,} posts."
                    )

                else:

                    st.info(
                        f"Underestimated by "
                        f"{exact - estimated:,} posts."
                    )

                st.metric(
                    "Signed Difference",
                    f"{estimated - exact:+,}"
                )

                st.caption(
                    "HLL estimates may be higher "
                    "or lower than exact counts."
                )

    # ==========================================
    # TIMELINE
    # ==========================================

    with tab2:

        section_title(
            "Estimation Performance Over Time",
            "Track exact and estimated distinct counts across windows."
        )

        limit = st.selectbox(
            "Number of Recent Windows",
            [10, 20, 50, 100],
            index=1,
            key="hll_timeline_limit"
        )

        timeline = (
            df.sort_values("window_start")
            .tail(limit)
        )

        chart_data = timeline.melt(
            id_vars=["window_start"],
            value_vars=[
                "exact_distinct",
                "estimated_distinct"
            ],
            var_name="method",
            value_name="posts"
        )

        chart_data["method"] = (
            chart_data["method"].map({
                "exact_distinct": "Exact",
                "estimated_distinct": "Estimated"
            })
        )

        fig = px.line(
            chart_data,
            x="window_start",
            y="posts",
            color="method",
            markers=True,
            color_discrete_map=COLORS,
            title="Distinct Posts Over Time",
            labels={
                "window_start": "Window Start (UTC)",
                "posts": "Distinct Posts",
                "method": "Method"
            }
        )

        st.plotly_chart(
            style_chart(fig),
            use_container_width=True
        )

        fig = px.line(
            timeline,
            x="window_start",
            y="relative_error",
            markers=True,
            color_discrete_sequence=[PRIMARY],
            title="Relative Error Over Time",
            labels={
                "window_start": "Window Start (UTC)",
                "relative_error": "Relative Error"
            }
        )

        fig.update_yaxes(
            ticksuffix="%"
        )

        st.plotly_chart(
            style_chart(fig, height=350),
            use_container_width=True
        )

    # ==========================================
    # DATA AND EXPORT
    # ==========================================

    with tab3:

        export_data = df.sort_values(
            "window_start",
            ascending=False
        )

        st.dataframe(
            export_data[[
                "window_start",
                "window_end",
                "exact_distinct",
                "estimated_distinct",
                "absolute_error",
                "relative_error"
            ]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "window_start": "Window Start (UTC)",
                "window_end": "Window End (UTC)",
                "exact_distinct": "Exact Distinct",
                "estimated_distinct": "Estimated Distinct",
                "absolute_error": "Absolute Error",
                "relative_error":
                    st.column_config.NumberColumn(
                        "Relative Error",
                        format="%.4f%%"
                    )
            }
        )

        st.download_button(
            "Download HLL Results",
            icon=":material/download:",
            data=export_data.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="hll_results.csv",
            mime="text/csv",
            key="download_hll"
        )

    # ==========================================
    # METHODOLOGY
    # ==========================================

    with tab4:

        st.markdown(
            """
            HyperLogLog estimates the cardinality
            of a dataset using hashed values and
            a compact array of registers.

            It avoids storing every distinct item
            individually and provides approximate
            results with bounded memory usage.
            """
        )

        st.latex(
            r"RSE\approx\frac{1.04}{\sqrt{m}}"
        )

        st.caption(
            "m is the number of registers. "
            "RSE is the approximate relative standard error."
        )

        st.info(
            "This project estimates distinct post IDs, "
            "not distinct users, because WASM does not "
            "provide author identifiers."
        )


# ==========================================
# MAIN PAGE
# ==========================================

def render_probabilistic_page():

    page_header(
        "Probabilistic Analytics",
        "Explore scalable approximate counting and cardinality estimation.",
        "calculator"
    )

    if DB_NAME != "arabtrend":

        st.info(
            f"Viewing database: {DB_NAME}"
        )

    with st.container(border=True):

        c1, c2 = st.columns([2, 1])

        with c1:

            algorithm = st.radio(
                "Select Algorithm",
                [
                    "Count-Min Sketch",
                    "HyperLogLog"
                ],
                horizontal=True,
                key="probabilistic_algorithm"
            )

        with c2:

            auto_refresh = st.toggle(
                "Auto Refresh",
                value=True,
                key="probabilistic_refresh"
            )

    @st.fragment(
        run_every=5 if auto_refresh else None
    )
    def probabilistic_content():

        if st.button(
            "Refresh Results",
            icon=":material/refresh:",
            key="refresh_probabilistic"
        ):

            st.cache_data.clear()

        try:

            if algorithm == "Count-Min Sketch":

                render_cms()

            else:

                render_hll()

        except Exception as error:

            st.error(
                "Unable to load probabilistic results."
            )

            with st.expander("Technical details"):

                st.exception(error)

        st.divider()

        st.caption(
            "Results are generated by Spark using finalized "
            "five-minute streaming windows. Watermarking "
            "may delay the availability of recent windows."
        )

        st.caption(
            "Dashboard checked at: "
            + pd.Timestamp.now(tz="UTC").strftime(
                "%H:%M:%S UTC"
            )
        )

    probabilistic_content()
