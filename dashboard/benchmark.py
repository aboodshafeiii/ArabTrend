
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import DB_NAME, get_benchmark_results


COLORS = {
    "Exact": "#64748B",
    "Approximate": "#8B5CF6"
}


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
        df["exact_time_ms"] /
        df["approx_time_ms"].where(
            df["approx_time_ms"] > 0
        )
    )

    df["memory_reduction_percentage"] = (
        (
            df["exact_memory_bytes"] -
            df["approx_memory_bytes"]
        ) /
        df["exact_memory_bytes"].where(
            df["exact_memory_bytes"] > 0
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


def render_benchmark_page():

    st.header("Performance Benchmark")

    st.caption(
        "Compare exact and approximate algorithms "
        "using measured benchmark results."
    )

    if DB_NAME == "arabtrend_test":
        st.info(
            "Test database — results may be synthetic."
        )

    if st.button(
        "Refresh Benchmark",
        key="refresh_benchmark"
    ):
        st.cache_data.clear()

    try:
        df = get_benchmark_results()

    except Exception as e:
        st.error(
            f"Failed to load benchmark results: {e}"
        )
        return

    if df.empty:
        st.warning(
            "No benchmark results available. "
            "Run SketchBenchmark and "
            "BenchmarkMongoWriter first."
        )
        return

    required_columns = {
        "algorithm",
        "source",
        "dataset_size",
        "configuration",
        "exact_time_ms",
        "approx_time_ms",
        "exact_memory_bytes",
        "approx_memory_bytes",
        "mean_relative_error",
        "mean_absolute_error",
        "accuracy",
        "exact_match_rate"
    }

    missing = required_columns - set(df.columns)

    if missing:
        st.error(
            f"Missing benchmark columns: "
            f"{', '.join(sorted(missing))}"
        )
        return

    df = calculate_metrics(df)

    st.subheader("Benchmark Configuration")

    col1, col2 = st.columns(2)

    with col1:

        source = st.selectbox(
            "Dataset Source",
            sorted(df["source"].dropna().unique())
        )

    source_df = df[
        df["source"] == source
    ]

    with col2:

        algorithm = st.selectbox(
            "Select Algorithm",
            sorted(
                source_df["algorithm"].dropna().unique()
            )
        )

    algorithm_df = source_df[
        source_df["algorithm"] == algorithm
    ].copy()

    col3, col4 = st.columns(2)

    with col3:

        configuration = st.selectbox(
            "Algorithm Configuration",
            sorted(
                algorithm_df[
                    "configuration"
                ].dropna().unique()
            )
        )

    config_df = algorithm_df[
        algorithm_df["configuration"] == configuration
    ].sort_values("dataset_size")

    with col4:

        sizes = sorted(
            config_df["dataset_size"].dropna().unique()
        )

        if not sizes:
            st.warning("No valid dataset sizes.")
            return

        dataset_size = st.selectbox(
            "Dataset Size",
            sizes,
            index=len(sizes) - 1,
            format_func=lambda x: f"{int(x):,} posts"
        )

    selected_df = config_df[
        config_df["dataset_size"] == dataset_size
    ]

    if len(selected_df) != 1:
        st.error(
            "Expected one benchmark result for "
            "the selected configuration and size."
        )
        return

    result = selected_df.iloc[0]

    st.caption(
        f"Source: {source} | "
        f"Algorithm: {algorithm} | "
        f"Configuration: {configuration}"
    )

    st.divider()

    # ======================================
    # Execution Time
    # ======================================

    st.subheader("Execution Time")

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Exact Execution Time",
        f"{result['exact_time_ms']:,.2f} ms"
    )

    m2.metric(
        "Approximate Execution Time",
        f"{result['approx_time_ms']:,.2f} ms"
    )

    m3.metric(
        "Speedup",
        f"{result['speedup']:.2f}x"
    )

    time_df = pd.DataFrame({
        "Method": ["Exact", "Approximate"],
        "Execution Time (ms)": [
            result["exact_time_ms"],
            result["approx_time_ms"]
        ]
    })

    fig_time = px.bar(
        time_df,
        x="Method",
        y="Execution Time (ms)",
        color="Method",
        color_discrete_map=COLORS,
        text_auto=".2f"
    )

    fig_time.update_layout(
        showlegend=False,
        height=350
    )

    st.plotly_chart(
        fig_time,
        use_container_width=True
    )

    st.divider()

    # ======================================
    # Estimated Memory
    # ======================================

    st.subheader("Estimated Memory Usage")

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Exact Memory",
        f"{result['exact_memory_kib']:,.2f} KiB"
    )

    m2.metric(
        "Approximate Memory",
        f"{result['approx_memory_kib']:,.2f} KiB"
    )

    m3.metric(
        "Memory Reduction",
        f"{result['memory_reduction_percentage']:.2f}%"
    )

    if result["memory_reduction_percentage"] < 0:
        st.info(
            "The approximate structure uses more "
            "estimated memory for this configuration."
        )

    memory_df = pd.DataFrame({
        "Method": ["Exact", "Approximate"],
        "Estimated Memory (KiB)": [
            result["exact_memory_kib"],
            result["approx_memory_kib"]
        ]
    })

    fig_memory = px.bar(
        memory_df,
        x="Method",
        y="Estimated Memory (KiB)",
        color="Method",
        color_discrete_map=COLORS,
        text_auto=".2f"
    )

    fig_memory.update_layout(
        showlegend=False,
        height=350
    )

    st.plotly_chart(
        fig_memory,
        use_container_width=True
    )

    st.caption(
        "Memory values are estimated data-structure "
        "sizes, not measured JVM heap consumption."
    )

    with st.expander("Memory Estimation Method"):

        st.write(
            "Exact:",
            result.get("exact_memory_basis", "N/A")
        )

        st.write(
            "Approximate:",
            result.get("approx_memory_basis", "N/A")
        )

    st.divider()

    # ======================================
    # Accuracy and Error
    # ======================================

    st.subheader("Accuracy and Error Analysis")

    a1, a2, a3, a4 = st.columns(4)

    a1.metric(
        "Benchmark Accuracy",
        f"{result['accuracy_percentage']:.2f}%"
    )

    a2.metric(
        "Mean Relative Error",
        f"{result['relative_error_percentage']:.4f}%"
    )

    a3.metric(
        "Mean Absolute Error",
        f"{result['mean_absolute_error']:.4f}"
    )

    a4.metric(
        "Exact Match Rate",
        f"{result['exact_match_percentage']:.2f}%"
    )

    if {
        "mean_exact",
        "mean_estimated"
    }.issubset(df.columns):

        accuracy_df = pd.DataFrame({
            "Method": ["Exact", "Approximate"],
            "Mean Answer": [
                result["mean_exact"],
                result["mean_estimated"]
            ]
        })

        fig_accuracy = px.bar(
            accuracy_df,
            x="Method",
            y="Mean Answer",
            color="Method",
            color_discrete_map=COLORS,
            text_auto=".2f"
        )

        fig_accuracy.update_layout(
            showlegend=False,
            height=350
        )

        st.plotly_chart(
            fig_accuracy,
            use_container_width=True
        )

    st.caption(
        "Benchmark accuracy describes counting "
        "estimation quality, not AI sentiment accuracy."
    )

    st.divider()

    # ======================================
    # Scalability
    # ======================================

    st.subheader("Scalability Analysis")

    time_scalability = config_df.melt(
        id_vars=["dataset_size"],
        value_vars=[
            "exact_time_ms",
            "approx_time_ms"
        ],
        var_name="Method",
        value_name="Execution Time (ms)"
    )

    time_scalability["Method"] = (
        time_scalability["Method"].map({
            "exact_time_ms": "Exact",
            "approx_time_ms": "Approximate"
        })
    )

    fig_scale_time = px.line(
        time_scalability,
        x="dataset_size",
        y="Execution Time (ms)",
        color="Method",
        color_discrete_map=COLORS,
        markers=True,
        title="Execution Time vs Dataset Size"
    )

    fig_scale_time.update_xaxes(
        title="Dataset Size",
        tickformat=",d"
    )

    st.plotly_chart(
        fig_scale_time,
        use_container_width=True
    )

    memory_scalability = config_df.melt(
        id_vars=["dataset_size"],
        value_vars=[
            "exact_memory_kib",
            "approx_memory_kib"
        ],
        var_name="Method",
        value_name="Estimated Memory (KiB)"
    )

    memory_scalability["Method"] = (
        memory_scalability["Method"].map({
            "exact_memory_kib": "Exact",
            "approx_memory_kib": "Approximate"
        })
    )

    fig_scale_memory = px.line(
        memory_scalability,
        x="dataset_size",
        y="Estimated Memory (KiB)",
        color="Method",
        color_discrete_map=COLORS,
        markers=True,
        title="Estimated Memory vs Dataset Size"
    )

    fig_scale_memory.update_xaxes(
        title="Dataset Size",
        tickformat=",d"
    )

    st.plotly_chart(
        fig_scale_memory,
        use_container_width=True
    )

    st.divider()

    # ======================================
    # Configuration Comparison
    # ======================================

    st.subheader("Configuration Comparison")

    comparison_df = algorithm_df[
        algorithm_df["dataset_size"] == dataset_size
    ].copy()

    c1, c2 = st.columns(2)

    with c1:

        fig_configs_time = px.bar(
            comparison_df,
            x="configuration",
            y="approx_time_ms",
            color="configuration",
            text_auto=".2f",
            title="Approximate Execution Time"
        )

        fig_configs_time.update_layout(
            showlegend=False,
            xaxis_title="Configuration",
            yaxis_title="Time (ms)"
        )

        st.plotly_chart(
            fig_configs_time,
            use_container_width=True
        )

    with c2:

        fig_configs_error = px.bar(
            comparison_df,
            x="configuration",
            y="relative_error_percentage",
            color="configuration",
            text_auto=".4f",
            title="Relative Error by Configuration"
        )

        fig_configs_error.update_layout(
            showlegend=False,
            xaxis_title="Configuration",
            yaxis_title="Relative Error (%)"
        )

        st.plotly_chart(
            fig_configs_error,
            use_container_width=True
        )

    st.divider()

    # ======================================
    # Benchmark Methodology
    # ======================================

    st.subheader("Benchmark Methodology")

    p1, p2, p3, p4 = st.columns(4)

    p1.metric(
        "Spark Partitions",
        str(result.get("partitions", "N/A"))
    )

    p2.metric(
        "Warm-up Runs",
        str(result.get("warmups", "N/A"))
    )

    p3.metric(
        "Measured Repeats",
        str(result.get("repeats", "N/A"))
    )

    p4.metric(
        "Evaluated Answers",
        str(result.get("answers", "N/A"))
    )

    st.divider()

    # ======================================
    # Full Results
    # ======================================

    st.subheader("All Benchmark Results")

    table_columns = [
        "algorithm",
        "source",
        "dataset_size",
        "configuration",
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

    table_df = df[table_columns].sort_values(
        [
            "algorithm",
            "configuration",
            "dataset_size"
        ]
    )

    st.dataframe(
        table_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "speedup": st.column_config.NumberColumn(
                "Speedup",
                format="%.2fx"
            ),
            "relative_error_percentage":
                st.column_config.NumberColumn(
                    "Relative Error (%)",
                    format="%.4f"
                ),
            "accuracy_percentage":
                st.column_config.NumberColumn(
                    "Accuracy (%)",
                    format="%.2f"
                ),
            "memory_reduction_percentage":
                st.column_config.NumberColumn(
                    "Memory Reduction (%)",
                    format="%.2f"
                )
        }
    )

    st.download_button(
        label="Download Benchmark Results",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name="arabtrend_benchmark_results.csv",
        mime="text/csv"
    )

    st.caption(
        "Performance results depend on the dataset, "
        "algorithm configuration, hardware and "
        "execution environment."
    )
