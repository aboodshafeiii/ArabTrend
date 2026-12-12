
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import DB_NAME, get_benchmark_results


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
    "Exact": "#94A3B8",
    "Approximate": PRIMARY
}

CHART_CONFIG = {
    "displayModeBar": False,
    "displaylogo": False,
    "scrollZoom": False,
    "responsive": True
}


# ==========================================
# DATA PREPARATION
# ==========================================

def calculate_metrics(df):

    df = df.copy()

    numeric_columns = [
        "requested_size",
        "dataset_size",
        "input_values",
        "partitions",
        "warmups",
        "repeats",
        "exact_time_ms",
        "approx_time_ms",
        "exact_memory_bytes",
        "approx_memory_bytes",
        "answers",
        "mean_exact",
        "mean_estimated",
        "mean_absolute_error",
        "mean_relative_error",
        "max_absolute_error",
        "accuracy",
        "exact_match_rate",
        "exact_probe_time_ms"
    ]

    for column in numeric_columns:

        if column in df.columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    df["speedup"] = (
        df["exact_time_ms"]
        / df["approx_time_ms"].where(df["approx_time_ms"] > 0)
    )

    df["time_reduction_percentage"] = (
        1 - (
            df["approx_time_ms"]
            / df["exact_time_ms"].where(df["exact_time_ms"] > 0)
        )
    ) * 100

    df["memory_reduction_percentage"] = (
        1 - (
            df["approx_memory_bytes"]
            / df["exact_memory_bytes"].where(df["exact_memory_bytes"] > 0)
        )
    ) * 100

    df["exact_memory_kib"] = (
        df["exact_memory_bytes"] / 1024
    )

    df["approx_memory_kib"] = (
        df["approx_memory_bytes"] / 1024
    )

    df["relative_error_percentage"] = (
        df["mean_relative_error"] * 100
    )

    df["accuracy_percentage"] = (
        df["accuracy"] * 100
    )

    df["exact_match_percentage"] = (
        df["exact_match_rate"] * 100
    )

    return df


def format_number(value, decimals=2, suffix=""):

    if pd.isna(value):

        return "N/A"

    return f"{value:,.{decimals}f}{suffix}"


# ==========================================
# REUSABLE COMPARISON CHART
# ==========================================

def comparison_chart(
    exact,
    approximate,
    title,
    unit,
    key
):

    data = pd.DataFrame({
        "method": ["Exact", "Approximate"],
        "value": [exact, approximate]
    })

    fig = px.bar(
        data,
        x="method",
        y="value",
        color="method",
        text="value",
        color_discrete_map=COLORS,
        title=title
    )

    fig = style_chart(
        fig,
        height=390
    )

    fig.update_traces(
        texttemplate=f"%{{y:,.2f}} {unit}",
        textposition="outside",
        cliponaxis=False,
        marker_line_width=0,
        hovertemplate=(
            "%{x}<br>"
            f"Value: %{{y:,.2f}} {unit}"
            "<extra></extra>"
        )
    )

    maximum = max(
        float(exact),
        float(approximate),
        0.001
    )

    fig.update_yaxes(
        title=unit,
        range=[0, maximum * 1.25],
        gridcolor="#F1F5F9"
    )

    fig.update_xaxes(
        title=None,
        showgrid=False
    )

    fig.update_layout(
        showlegend=False,
        bargap=0.55,
        barcornerradius=7
    )

    with st.container(border=True):

        st.plotly_chart(
            fig,
            use_container_width=True,
            config=CHART_CONFIG,
            key=key
        )


# ==========================================
# MAIN BENCHMARK PAGE
# ==========================================

def render_benchmark_page():

    page_header(
        "Performance Benchmark",
        "Evaluate algorithm efficiency, estimation quality and scalability.",
        "gauge"
    )

    if DB_NAME != "arabtrend":

        st.info(
            f"Viewing database: {DB_NAME}. Test results may be synthetic." if DB_NAME == "arabtrend_test" else f"Viewing database: {DB_NAME}"
        )

    if st.button(
        "Refresh Benchmark Results",
        icon=":material/refresh:",
        key="benchmark_refresh"
    ):

        st.cache_data.clear()

    # ======================================
    # LOAD DATA
    # ======================================

    try:

        with st.spinner(
            "Loading benchmark results..."
        ):

            df = get_benchmark_results()

        if df.empty:

            empty_state(
                "No benchmark results available",
                "Run SketchBenchmark and BenchmarkMongoWriter.",
                "gauge"
            )

            return

        required = {
            "algorithm",
            "source",
            "configuration",
            "dataset_size",
            "exact_time_ms",
            "approx_time_ms",
            "exact_memory_bytes",
            "approx_memory_bytes",
            "mean_exact",
            "mean_estimated",
            "mean_absolute_error",
            "mean_relative_error",
            "max_absolute_error",
            "accuracy",
            "exact_match_rate",
            "partitions",
            "warmups",
            "repeats",
            "answers"
        }

        missing = required - set(df.columns)

        if missing:

            st.error(
                f"Missing benchmark columns: {sorted(missing)}"
            )

            return

        df = calculate_metrics(df)

        df = df.dropna(
            subset=[
                "source",
                "algorithm",
                "configuration",
                "dataset_size",
                "exact_time_ms",
                "approx_time_ms",
                "exact_memory_bytes",
                "approx_memory_bytes"
            ]
        )

    except Exception as error:

        st.error(
            "Unable to load benchmark results."
        )

        with st.expander("Technical details"):

            st.exception(error)

        return

    if df.empty:

        empty_state(
            "No valid benchmark records",
            "Check the stored benchmark results.",
            "gauge"
        )
        return

    # ======================================
    # BENCHMARK FILTERS
    # ======================================

    with st.container(border=True):

        section_title(
            "Benchmark Configuration",
            "Choose an algorithm, configuration and dataset size."
        )

        c1, c2 = st.columns(2)

        with c1:

            sources = sorted(
                df["source"].unique().tolist()
            )

            source = st.selectbox(
                "Data Source",
                sources,
                key="benchmark_source"
            )

        source_data = df[
            df["source"] == source
        ]

        with c2:

            algorithms = sorted(
                source_data["algorithm"]
                .unique()
                .tolist()
            )

            algorithm = st.selectbox(
                "Algorithm",
                algorithms,
                key="benchmark_algorithm"
            )

        algorithm_data = source_data[
            source_data["algorithm"] == algorithm
        ]

        c3, c4 = st.columns([2, 1])

        with c3:

            configurations = sorted(
                algorithm_data["configuration"]
                .unique()
                .tolist()
            )

            configuration = st.selectbox(
                "Algorithm Configuration",
                configurations,
                key="benchmark_configuration"
            )

        configuration_data = algorithm_data[
            algorithm_data["configuration"]
            == configuration
        ].copy()

        with c4:

            sizes = sorted(
                configuration_data["dataset_size"]
                .unique()
                .tolist()
            )

            dataset_size = st.selectbox(
                "Dataset Size",
                sizes,
                index=len(sizes) - 1,
                format_func=lambda x: f"{int(x):,} records",
                key="benchmark_size"
            )

    selected = configuration_data[
        configuration_data["dataset_size"]
        == dataset_size
    ]

    if len(selected) != 1:
        st.warning(
            "Expected exactly one benchmark result "
            "for the selected configuration."
        )
        return

    row = selected.iloc[0]

    exact_time = float(row["exact_time_ms"])

    approx_time = float(row["approx_time_ms"])

    speedup = row["speedup"]

    time_reduction = row[
        "time_reduction_percentage"
    ]

    memory_reduction = row[
        "memory_reduction_percentage"
    ]

    accuracy = row["accuracy_percentage"]

    relative_error = row[
        "relative_error_percentage"
    ]

    # ======================================
    # SUMMARY METRICS
    # ======================================

    st.subheader("Benchmark Summary")
    c1, c2, c3, c4 = st.columns(4)

    with c1:

        metric_card(
            "Dataset Size",
            f"{int(dataset_size):,}",
            "database",
            "Benchmark input records"
        )

    with c2:

        metric_card(
            "Execution Speedup",
            format_number(speedup, 2, "x"),
            "gauge",
            "Exact time / approximate time"
        )

    with c3:

        metric_card(
            "Memory Reduction",
            format_number(
                memory_reduction, 2, "%"
            ),
            "layers",
            "Estimated memory savings"
        )

    with c4:

        metric_card(
            "Benchmark Accuracy",
            format_number(accuracy, 2, "%"),
            "target",
            "Approximation quality"
        )

    st.write("")

    # ======================================
    # BENCHMARK TABS
    # ======================================

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        ":material/speed: Execution Time",
        ":material/memory: Memory Usage",
        ":material/track_changes: Accuracy & Error",
        ":material/trending_up: Scalability",
        ":material/table_chart: Data & Export"
    ])

    # ======================================
    # TAB 1: EXECUTION TIME
    # ======================================

    with tab1:

        section_title(
            "Execution Time Comparison",
            "Compare exact and approximate computation times."
        )

        c1, c2, c3 = st.columns(3)

        with c1:

            metric_card(
                "Exact Execution",
                format_number(exact_time, 2, " ms"),
                "clock"
            )

        with c2:

            metric_card(
                "Approximate Execution",
                format_number(approx_time, 2, " ms"),
                "gauge"
            )

        with c3:

            metric_card(
                "Time Reduction",
                format_number(time_reduction, 2, "%"),
                "trending-up"
            )

        comparison_chart(
            exact_time,
            approx_time,
            "Execution Time",
            "ms",
            "benchmark_time_chart"
        )

        if pd.notna(speedup):

            if speedup > 1:

                st.success(
                    f"The approximate algorithm is "
                    f"{speedup:.2f}x as fast as the exact "
                    f"method in this benchmark.",
                    icon=":material/check_circle:"
                )

            elif speedup < 1:

                st.info(
                    "The exact method is faster "
                    "in this benchmark configuration."
                )

            else:

                st.info(
                    "Both methods have equal execution times."
                )

        st.caption(
            "Execution times depend on the hardware, "
            "dataset, Spark configuration and benchmark methodology."
        )

    # ======================================
    # TAB 2: MEMORY USAGE
    # ======================================

    with tab2:

        section_title(
            "Estimated Memory Consumption",
            "Compare estimated data structure memory requirements."
        )

        exact_memory = row["exact_memory_kib"]

        approx_memory = row["approx_memory_kib"]

        c1, c2, c3 = st.columns(3)

        with c1:

            metric_card(
                "Exact Memory",
                format_number(exact_memory, 2, " KiB"),
                "database"
            )

        with c2:

            metric_card(
                "Approximate Memory",
                format_number(approx_memory, 2, " KiB"),
                "layers"
            )

        with c3:

            metric_card(
                "Memory Reduction",
                format_number(
                    memory_reduction, 2, "%"
                ),
                "calculator"
            )

        comparison_chart(
            exact_memory,
            approx_memory,
            "Estimated Memory Usage",
            "KiB",
            "benchmark_memory_chart"
        )

        if pd.notna(memory_reduction):

            if memory_reduction > 0:

                st.success(
                    f"The approximate structure uses "
                    f"{memory_reduction:.2f}% less "
                    "estimated memory.",
                    icon=":material/check_circle:"
                )

            elif memory_reduction < 0:

                st.warning(
                    "The approximate structure uses more "
                    "estimated memory in this configuration. "
                    "This can occur when the exact structure "
                    "contains relatively few distinct items.",
                    icon=":material/info:"
                )

            else:

                st.info(
                    "Both structures have equal estimated memory usage."
                )

        with st.expander(
            "Memory Estimation Methodology",
            icon=":material/info:"
        ):

            st.markdown(
                "**Exact memory basis**"
            )

            st.write(
                str(row.get(
                    "exact_memory_basis",
                    "Not available"
                ))
            )

            st.markdown(
                "**Approximate memory basis**"
            )

            st.write(
                str(row.get(
                    "approx_memory_basis",
                    "Not available"
                ))
            )

        st.caption(
            "Memory values are data structure estimates, "
            "not measured JVM heap consumption."
        )

    # ======================================
    # TAB 3: ACCURACY AND ERROR
    # ======================================

    with tab3:

        section_title(
            "Estimation Quality",
            "Evaluate the accuracy and error of approximate results."
        )

        c1, c2, c3, c4 = st.columns(4)

        with c1:

            metric_card(
                "Accuracy",
                format_number(accuracy, 2, "%"),
                "target"
            )

        with c2:

            metric_card(
                "Mean Relative Error",
                format_number(
                    relative_error, 4, "%"
                ),
                "gauge"
            )

        with c3:

            metric_card(
                "Mean Absolute Error",
                format_number(
                    row["mean_absolute_error"], 4
                ),
                "calculator"
            )

        with c4:

            metric_card(
                "Exact Match Rate",
                format_number(
                    row["exact_match_percentage"],
                    2,
                    "%"
                ),
                "check"
            )

        left, right = st.columns([1, 2])

        with left:

            with st.container(border=True):

                st.subheader(
                    "Accuracy Score"
                )

                st.markdown(
                    f"## {format_number(accuracy, 2, '%')}"
                )

                if pd.notna(accuracy):

                    st.progress(
                        min(
                            max(accuracy / 100, 0),
                            1
                        )
                    )

                st.caption(
                    "Reported benchmark accuracy"
                )

                st.metric(
                    "Maximum Absolute Error",
                    format_number(
                        row["max_absolute_error"], 2
                    )
                )

        with right:

            if pd.notna(row["mean_exact"]) and pd.notna(
                row["mean_estimated"]
            ):

                comparison_chart(
                    row["mean_exact"],
                    row["mean_estimated"],
                    "Mean Exact vs Estimated Answer",
                    "count",
                    "benchmark_accuracy_chart"
                )

        with st.expander(
            "Understanding Estimation Error",
            icon=":material/info:"
        ):

            st.latex(
                r"Absolute\ Error="
                r"|Estimated-Exact|"
            )

            st.latex(
                r"Relative\ Error="
                r"\frac{|Estimated-Exact|}{Exact}"
                r"\times100"
            )

            st.write(
                "Exact match rate measures the proportion "
                "of evaluated answers that match their "
                "exact values."
            )

        st.caption(
            "Benchmark accuracy measures approximate "
            "counting quality, not sentiment model accuracy."
        )

    # ======================================
    # TAB 4: SCALABILITY
    # ======================================

    with tab4:

        section_title(
            "Scalability Analysis",
            "Explore performance as the dataset size increases."
        )

        trend = configuration_data.sort_values(
            "dataset_size"
        )

        if len(trend) < 2:

            empty_state(
                "Not enough dataset sizes",
                "Run the benchmark using multiple input sizes.",
                "trending-up"
            )

        else:

            time_data = trend.melt(
                id_vars=["dataset_size"],
                value_vars=[
                    "exact_time_ms",
                    "approx_time_ms"
                ],
                var_name="method",
                value_name="execution_time"
            )

            time_data["method"] = (
                time_data["method"].map({
                    "exact_time_ms": "Exact",
                    "approx_time_ms": "Approximate"
                })
            )

            fig = px.line(
                time_data,
                x="dataset_size",
                y="execution_time",
                color="method",
                markers=True,
                color_discrete_map=COLORS,
                title="Execution Time Scalability",
                labels={
                    "dataset_size": "Dataset Size",
                    "execution_time": "Execution Time (ms)",
                    "method": "Method"
                }
            )

            fig.update_traces(
                line=dict(width=3),
                marker=dict(size=9)
            )

            fig.update_xaxes(
                tickformat=",d"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True,
                config=CHART_CONFIG,
                key="benchmark_time_scalability"
            )

            memory_data = trend.melt(
                id_vars=["dataset_size"],
                value_vars=[
                    "exact_memory_kib",
                    "approx_memory_kib"
                ],
                var_name="method",
                value_name="memory"
            )

            memory_data["method"] = (
                memory_data["method"].map({
                    "exact_memory_kib": "Exact",
                    "approx_memory_kib": "Approximate"
                })
            )

            fig = px.line(
                memory_data,
                x="dataset_size",
                y="memory",
                color="method",
                markers=True,
                color_discrete_map=COLORS,
                title="Memory Scalability",
                labels={
                    "dataset_size": "Dataset Size",
                    "memory": "Estimated Memory (KiB)",
                    "method": "Method"
                }
            )

            fig.update_traces(
                line=dict(width=3),
                marker=dict(size=9)
            )

            fig.update_xaxes(
                tickformat=",d"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True,
                config=CHART_CONFIG,
                key="benchmark_memory_scalability"
            )

            left, right = st.columns(2)

            with left:

                fig = px.line(
                    trend,
                    x="dataset_size",
                    y="speedup",
                    markers=True,
                    title="Speedup by Dataset Size",
                    color_discrete_sequence=[PRIMARY],
                    labels={
                        "dataset_size": "Dataset Size",
                        "speedup": "Speedup"
                    }
                )

                fig.add_hline(
                    y=1,
                    line_dash="dash",
                    line_color=MUTED
                )

                fig.update_yaxes(
                    ticksuffix="x"
                )

                fig.update_xaxes(
                    tickformat=",d"
                )

                st.plotly_chart(
                    style_chart(fig, height=350),
                    use_container_width=True,
                    config=CHART_CONFIG,
                    key="benchmark_speedup_trend"
                )

            with right:

                fig = px.line(
                    trend,
                    x="dataset_size",
                    y="relative_error_percentage",
                    markers=True,
                    title="Error by Dataset Size",
                    color_discrete_sequence=[DANGER],
                    labels={
                        "dataset_size": "Dataset Size",
                        "relative_error_percentage":
                            "Mean Relative Error"
                    }
                )

                fig.update_yaxes(
                    ticksuffix="%"
                )

                fig.update_xaxes(
                    tickformat=",d"
                )

                st.plotly_chart(
                    style_chart(fig, height=350),
                    use_container_width=True,
                    config=CHART_CONFIG,
                    key="benchmark_error_trend"
                )

        # ==================================
        # CONFIGURATION COMPARISON
        # ==================================

        section_title(
            "Configuration Comparison",
            "Compare algorithm settings at the selected dataset size."
        )

        config_data = algorithm_data[
            algorithm_data["dataset_size"]
            == dataset_size
        ].copy()

        config_data["configuration_label"] = [
            f"Config {i + 1}"
            for i in range(len(config_data))
        ]

        left, right = st.columns(2)

        with left:

            fig = px.bar(
                config_data,
                x="configuration_label",
                y="approx_time_ms",
                text="approx_time_ms",
                title="Approximate Execution Time",
                color_discrete_sequence=[PRIMARY],
                hover_data=["configuration"],
                labels={
                    "configuration_label": "Configuration",
                    "approx_time_ms": "Time (ms)"
                }
            )

            fig.update_traces(
                texttemplate="%{y:.2f} ms",
                textposition="outside"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True,
                config=CHART_CONFIG,
                key="benchmark_config_time"
            )

        with right:

            fig = px.bar(
                config_data,
                x="configuration_label",
                y="relative_error_percentage",
                text="relative_error_percentage",
                title="Configuration Relative Error",
                color_discrete_sequence=[DANGER],
                hover_data=["configuration"],
                labels={
                    "configuration_label": "Configuration",
                    "relative_error_percentage":
                        "Relative Error"
                }
            )

            fig.update_traces(
                texttemplate="%{y:.4f}%",
                textposition="outside"
            )

            fig.update_yaxes(
                ticksuffix="%"
            )

            st.plotly_chart(
                style_chart(fig),
                use_container_width=True,
                config=CHART_CONFIG,
                key="benchmark_config_error"
            )

        st.dataframe(
            config_data[[
                "configuration_label",
                "configuration",
                "approx_time_ms",
                "speedup",
                "relative_error_percentage"
            ]],
            hide_index=True,
            use_container_width=True,
            column_config={
                "configuration_label": "ID",
                "configuration": "Settings",
                "approx_time_ms":
                    st.column_config.NumberColumn(
                        "Approximate Time (ms)",
                        format="%.2f"
                    ),
                "speedup":
                    st.column_config.NumberColumn(
                        "Speedup",
                        format="%.2fx"
                    ),
                "relative_error_percentage":
                    st.column_config.NumberColumn(
                        "Relative Error",
                        format="%.4f%%"
                    )
            }
        )

    # ======================================
    # TAB 5: DATA AND EXPORT
    # ======================================

    with tab5:

        section_title(
            "Benchmark Results",
            "Explore the recorded performance measurements."
        )

        scope = st.radio(
            "Export Scope",
            [
                "Selected Configuration",
                "Selected Algorithm",
                "All Benchmark Results"
            ],
            horizontal=True,
            key="benchmark_export_scope"
        )

        if scope == "Selected Configuration":

            export_data = configuration_data.copy()

        elif scope == "Selected Algorithm":

            export_data = algorithm_data.copy()

        else:

            export_data = df.copy()

        display_columns = [
            "algorithm",
            "source",
            "configuration",
            "dataset_size",
            "exact_time_ms",
            "approx_time_ms",
            "speedup",
            "exact_memory_bytes",
            "approx_memory_bytes",
            "memory_reduction_percentage",
            "relative_error_percentage",
            "accuracy_percentage",
            "exact_match_percentage"
        ]

        st.caption(
            f"{len(export_data):,} benchmark records"
        )

        st.dataframe(
            export_data[display_columns],
            hide_index=True,
            use_container_width=True,
            column_config={
                "algorithm": "Algorithm",
                "source": "Source",
                "configuration": "Configuration",
                "dataset_size": "Dataset Size",
                "exact_time_ms":
                    st.column_config.NumberColumn(
                        "Exact Time (ms)",
                        format="%.2f"
                    ),
                "approx_time_ms":
                    st.column_config.NumberColumn(
                        "Approx. Time (ms)",
                        format="%.2f"
                    ),
                "speedup":
                    st.column_config.NumberColumn(
                        "Speedup",
                        format="%.2fx"
                    ),
                "exact_memory_bytes": "Exact Memory (B)",
                "approx_memory_bytes": "Approx. Memory (B)",
                "memory_reduction_percentage":
                    st.column_config.NumberColumn(
                        "Memory Reduction",
                        format="%.2f%%"
                    ),
                "relative_error_percentage":
                    st.column_config.NumberColumn(
                        "Relative Error",
                        format="%.4f%%"
                    ),
                "accuracy_percentage":
                    st.column_config.NumberColumn(
                        "Accuracy",
                        format="%.2f%%"
                    ),
                "exact_match_percentage":
                    st.column_config.NumberColumn(
                        "Exact Match Rate",
                        format="%.2f%%"
                    )
            }
        )

        st.download_button(
            "Download Benchmark CSV",
            icon=":material/download:",
            data=export_data.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="arabtrend_benchmark_results.csv",
            mime="text/csv",
            key="download_benchmark_results"
        )

        # ==================================
        # BENCHMARK METHODOLOGY
        # ==================================

        section_title(
            "Benchmark Methodology",
            "Experimental settings used for the selected result."
        )

        c1, c2, c3, c4 = st.columns(4)

        with c1:

            metric_card(
                "Spark Partitions",
                format_number(row["partitions"], 0),
                "layers"
            )

        with c2:

            metric_card(
                "Warmup Runs",
                format_number(row["warmups"], 0),
                "flame"
            )

        with c3:

            metric_card(
                "Measured Repeats",
                format_number(row["repeats"], 0),
                "refresh"
            )

        with c4:

            metric_card(
                "Evaluated Answers",
                format_number(row["answers"], 0),
                "check"
            )

        with st.expander(
            "Technical Environment",
            icon=":material/info:"
        ):

            st.markdown(
                """
                - **Processing:** Apache Spark
                - **Implementation:** Scala
                - **Algorithms:** Count-Min Sketch and HyperLogLog
                - **Storage:** MongoDB
                - **Visualization:** Streamlit and Plotly
                """
            )

    st.divider()

    st.caption(
        "Performance measurements represent recorded "
        "benchmark experiments. Results may vary with "
        "hardware, dataset size and algorithm configuration."
    )
