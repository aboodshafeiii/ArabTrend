import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from database import (
    DB_NAME,
    get_benchmark_results
)


def calculate_metrics(df):

    df = df.copy()

    numeric_columns = [
        "dataset_size",
        "exact_time_ms",
        "approx_time_ms",
        "exact_memory_bytes",
        "approx_memory_bytes"
    ]

    for column in numeric_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="raise"
        )

    # Execution speedup
    df["speedup"] = np.nan

    valid_time = df["approx_time_ms"] > 0

    df.loc[valid_time, "speedup"] = (
        df.loc[valid_time, "exact_time_ms"] /
        df.loc[valid_time, "approx_time_ms"]
    )

    # Convert bytes to MiB
    df["exact_memory_mb"] = (
        df["exact_memory_bytes"] / (1024 ** 2)
    )

    df["approx_memory_mb"] = (
        df["approx_memory_bytes"] / (1024 ** 2)
    )

    # Memory reduction percentage
    df["memory_reduction"] = np.nan

    valid_memory = df["exact_memory_bytes"] > 0

    df.loc[valid_memory, "memory_reduction"] = (
        (
            df.loc[valid_memory, "exact_memory_bytes"] -
            df.loc[valid_memory, "approx_memory_bytes"]
        ) /
        df.loc[valid_memory, "exact_memory_bytes"]
    ) * 100

    return df


def render_benchmark_page():

    st.header("Performance Benchmark")

    st.caption(
        "Compare execution time and memory usage "
        "between exact and approximate algorithms."
    )

    if DB_NAME == "arabtrend_test":

        st.info(
            "Test Mode — Synthetic benchmark results. "
            "These values are not measured performance."
        )

    if st.button("Refresh Benchmark"):

        st.cache_data.clear()

    try:

        df = get_benchmark_results()

    except Exception as e:

        st.error(f"Failed to load benchmark data: {e}")

        return

    if df.empty:

        st.warning(
            "No benchmark results available yet."
        )

        return

    required = [
        "algorithm",
        "dataset_size",
        "exact_time_ms",
        "approx_time_ms",
        "exact_memory_bytes",
        "approx_memory_bytes"
    ]

    if not all(c in df.columns for c in required):

        st.error("Invalid benchmark data schema.")

        return

    df = calculate_metrics(df)

    algorithms = sorted(
        df["algorithm"].unique()
    )

    selected_algorithm = st.selectbox(
        "Select Algorithm",
        algorithms
    )

    filtered = df[
        df["algorithm"] == selected_algorithm
    ].sort_values("dataset_size")

    sizes = sorted(
        filtered["dataset_size"].unique()
    )

    selected_size = st.selectbox(
        "Select Dataset Size",
        sizes,
        index=len(sizes) - 1,
        format_func=lambda x: f"{x:,} records"
    )

    selected = filtered[
        filtered["dataset_size"] == selected_size
    ]

    if len(selected) != 1:

        st.error(
            "Expected one benchmark result "
            "per algorithm and dataset size."
        )

        return

    result = selected.iloc[0]

    # ==========================================
    # Summary Metrics
    # ==========================================

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Dataset Size",
        f"{selected_size:,}"
    )

    c2.metric(
        "Exact Execution Time",
        f"{result['exact_time_ms']:,.2f} ms"
    )

    c3.metric(
        "Approximate Execution Time",
        f"{result['approx_time_ms']:,.2f} ms"
    )

    c4.metric(
        "Speedup",
        f"{result['speedup']:.2f}x"
        if pd.notna(result["speedup"])
        else "N/A"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Exact Memory",
        f"{result['exact_memory_mb']:.2f} MiB"
    )

    c2.metric(
        "Approximate Memory",
        f"{result['approx_memory_mb']:.2f} MiB"
    )

    c3.metric(
        "Memory Reduction",
        f"{result['memory_reduction']:.2f}%"
        if pd.notna(result["memory_reduction"])
        else "N/A"
    )

    st.divider()

    # ==========================================
    # Execution Time Comparison
    # ==========================================

    st.subheader("Execution Time Comparison")

    time_data = pd.DataFrame({
        "Method": [
            "Exact",
            "Approximate"
        ],
        "Execution Time (ms)": [
            result["exact_time_ms"],
            result["approx_time_ms"]
        ]
    })

    fig = px.bar(
        time_data,
        x="Method",
        y="Execution Time (ms)",
        color="Method",
        text="Execution Time (ms)",
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ]
    )

    fig.update_traces(
        textposition="outside",
        cliponaxis=False
    )

    fig.update_layout(showlegend=False)

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # ==========================================
    # Memory Comparison
    # ==========================================

    st.subheader("Memory Usage Comparison")

    memory_data = pd.DataFrame({
        "Method": [
            "Exact",
            "Approximate"
        ],
        "Memory (MiB)": [
            result["exact_memory_mb"],
            result["approx_memory_mb"]
        ]
    })

    fig = px.bar(
        memory_data,
        x="Method",
        y="Memory (MiB)",
        color="Method",
        text="Memory (MiB)",
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ]
    )

    fig.update_traces(
        texttemplate="%{text:.3f}",
        textposition="outside",
        cliponaxis=False
    )

    fig.update_layout(showlegend=False)

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # ==========================================
    # Scalability Analysis
    # ==========================================

    st.subheader("Execution Time vs Dataset Size")

    fig = px.line(
        filtered,
        x="dataset_size",
        y=[
            "exact_time_ms",
            "approx_time_ms"
        ],
        markers=True,
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ],
        labels={
            "dataset_size": "Number of Records",
            "value": "Execution Time (ms)",
            "variable": "Method"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Memory Usage vs Dataset Size")

    fig = px.line(
        filtered,
        x="dataset_size",
        y=[
            "exact_memory_mb",
            "approx_memory_mb"
        ],
        markers=True,
        color_discrete_sequence=[
            "#7C3AED",
            "#22C55E"
        ],
        labels={
            "dataset_size": "Number of Records",
            "value": "Memory (MiB)",
            "variable": "Method"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.divider()

    # ==========================================
    # Complete Benchmark Results
    # ==========================================

    st.subheader("Benchmark Details")

    st.dataframe(
        filtered[
            [
                "dataset_size",
                "exact_time_ms",
                "approx_time_ms",
                "speedup",
                "exact_memory_mb",
                "approx_memory_mb",
                "memory_reduction"
            ]
        ].round(4),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Performance comparisons require equivalent "
        "input data, execution conditions and "
        "memory measurement methods."
    )