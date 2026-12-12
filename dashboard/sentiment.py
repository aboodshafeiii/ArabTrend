
import streamlit as st
import plotly.express as px

from database import (
    get_sentiment_summary,
    get_sentiment_distribution,
    get_sentiment_percentages,
    get_sentiment_per_hashtag,
    get_sentiment_confidence
)

from components import (
    page_header,
    metric_card,
    empty_state,
    style_chart,
    section_title,
    SENTIMENT_COLORS,
    PRIMARY
)


SENTIMENT_ORDER = [
    "positive",
    "negative",
    "neutral"
]


def render_sentiment_page():

    page_header(
        "Sentiment Intelligence",
        "Understand public sentiment across Arabic social media using AI-powered classification.",
        "🧠"
    )

    # ==========================================
    # LOAD DATA
    # ==========================================

    with st.spinner("Loading sentiment insights..."):

        summary = get_sentiment_summary()
        distribution = get_sentiment_distribution()
        percentages = get_sentiment_percentages()
        per_hashtag = get_sentiment_per_hashtag()
        confidence = get_sentiment_confidence()

    if summary.empty:

        empty_state(
            "No sentiment results available",
            "Run the sentiment analytics pipeline to generate AI insights.",
            "🧠"
        )

        return

    row = summary.iloc[0]

    total = int(row["total_posts"])
    positive = int(row["positive_posts"])
    negative = int(row["negative_posts"])
    neutral = int(row["neutral_posts"])

    avg_confidence = (
        float(row["average_confidence"]) * 100
    )

    def percentage(value):

        return (
            value / total * 100
            if total > 0
            else 0
        )

    # ==========================================
    # METRIC CARDS
    # ==========================================

    c1, c2, c3, c4 = st.columns(4)

    with c1:

        metric_card(
            "Analyzed Posts",
            f"{total:,}",
            "📄",
            "AI-classified WASM posts"
        )

    with c2:

        metric_card(
            "Positive",
            f"{positive:,}",
            "😊",
            f"{percentage(positive):.2f}% of posts"
        )

    with c3:

        metric_card(
            "Negative",
            f"{negative:,}",
            "😞",
            f"{percentage(negative):.2f}% of posts"
        )

    with c4:

        metric_card(
            "Neutral",
            f"{neutral:,}",
            "😐",
            f"{percentage(neutral):.2f}% of posts"
        )

    st.write("")

    # ==========================================
    # TABS
    # ==========================================

    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Sentiment Overview",
        "🔍 Hashtag Explorer",
        "🎯 Model Confidence",
        "📋 Data & Export"
    ])

    # ==========================================
    # TAB 1: OVERVIEW
    # ==========================================

    with tab1:

        section_title(
            "Sentiment Distribution",
            "Explore the overall emotional tone of the dataset."
        )

        left, right = st.columns(2)

        with left:

            if not distribution.empty:

                fig = px.pie(
                    distribution,
                    names="sentiment",
                    values="post_count",
                    color="sentiment",
                    color_discrete_map=SENTIMENT_COLORS,
                    hole=0.65,
                    title="Overall Sentiment"
                )

                fig.update_traces(
                    textposition="inside",
                    textinfo="percent",
                    hovertemplate=(
                        "%{label}<br>"
                        "Posts: %{value:,}<br>"
                        "Share: %{percent}"
                        "<extra></extra>"
                    )
                )

                fig = style_chart(
                    fig,
                    height=420
                )

                fig.update_layout(
                    annotations=[
                        dict(
                            text=f"<b>{total:,}</b><br>Posts",
                            x=0.5,
                            y=0.5,
                            showarrow=False,
                            font_size=17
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
                    "No distribution data"
                )

        with right:

            if not percentages.empty:

                data = percentages.copy()

                data["percentage"] = (
                    data["percentage"].astype(float)
                )

                fig = px.bar(
                    data,
                    x="sentiment",
                    y="percentage",
                    color="sentiment",
                    color_discrete_map=SENTIMENT_COLORS,
                    category_orders={
                        "sentiment": SENTIMENT_ORDER
                    },
                    text="percentage",
                    title="Sentiment Breakdown",
                    labels={
                        "sentiment": "Sentiment",
                        "percentage": "Share of Posts"
                    }
                )

                fig.update_traces(
                    texttemplate="%{y:.2f}%",
                    textposition="outside"
                )

                fig.update_yaxes(
                    range=[0, 110],
                    ticksuffix="%"
                )

                fig.update_layout(
                    showlegend=False
                )

                st.plotly_chart(
                    style_chart(fig, height=420),
                    use_container_width=True
                )

            else:

                empty_state(
                    "No percentage data"
                )

        # Dynamic insight

        sentiment_counts = {
            "Positive": positive,
            "Negative": negative,
            "Neutral": neutral
        }

        dominant = max(
            sentiment_counts,
            key=sentiment_counts.get
        )

        dominant_percentage = percentage(
            sentiment_counts[dominant]
        )

        if total > 0:

            st.info(
                f"💡 Key insight: {dominant} sentiment "
                f"has the largest share of the analyzed "
                f"dataset at {dominant_percentage:.2f}%."
            )

    # ==========================================
    # TAB 2: HASHTAG EXPLORER
    # ==========================================

    with tab2:

        section_title(
            "Sentiment by Hashtag",
            "Select a hashtag to explore how its posts were classified."
        )

        if per_hashtag.empty:

            empty_state(
                "No hashtag sentiment data"
            )

        else:

            hashtags = sorted(
                per_hashtag["hashtag"]
                .dropna()
                .unique()
                .tolist()
            )

            if not hashtags:

                empty_state(
                    "No hashtags available"
                )

            else:

                with st.container(border=True):

                    selected_hashtag = st.selectbox(
                        "Select a hashtag",
                        hashtags,
                        key="sentiment_hashtag"
                    )

                selected = per_hashtag[
                    per_hashtag["hashtag"]
                    == selected_hashtag
                ].copy()

                selected_total = int(
                    selected["post_count"].sum()
                )

                selected_counts = (
                    selected.groupby("sentiment")[
                        "post_count"
                    ].sum().to_dict()
                )

                c1, c2, c3, c4 = st.columns(4)

                with c1:

                    metric_card(
                        "Total Posts",
                        f"{selected_total:,}",
                        "#️⃣"
                    )

                with c2:

                    metric_card(
                        "Positive",
                        f"{int(selected_counts.get('positive', 0)):,}",
                        "😊"
                    )

                with c3:

                    metric_card(
                        "Negative",
                        f"{int(selected_counts.get('negative', 0)):,}",
                        "😞"
                    )

                with c4:

                    metric_card(
                        "Neutral",
                        f"{int(selected_counts.get('neutral', 0)):,}",
                        "😐"
                    )

                selected["percentage"] = (
                    selected["post_count"]
                    / max(selected_total, 1)
                    * 100
                ).round(2)

                left, right = st.columns(2)

                with left:

                    fig = px.bar(
                        selected,
                        x="sentiment",
                        y="post_count",
                        color="sentiment",
                        color_discrete_map=SENTIMENT_COLORS,
                        category_orders={
                            "sentiment": SENTIMENT_ORDER
                        },
                        text="post_count",
                        title="Post Count by Sentiment",
                        labels={
                            "sentiment": "Sentiment",
                            "post_count": "Posts"
                        }
                    )

                    fig.update_traces(
                        texttemplate="%{y:,.0f}",
                        textposition="outside"
                    )

                    fig.update_layout(
                        showlegend=False
                    )

                    st.plotly_chart(
                        style_chart(fig),
                        use_container_width=True
                    )

                with right:

                    fig = px.pie(
                        selected,
                        names="sentiment",
                        values="post_count",
                        color="sentiment",
                        color_discrete_map=SENTIMENT_COLORS,
                        hole=0.6,
                        title="Hashtag Sentiment Share"
                    )

                    fig.update_traces(
                        textinfo="percent"
                    )

                    st.plotly_chart(
                        style_chart(fig),
                        use_container_width=True
                    )

                st.dataframe(
                    selected[
                        [
                            "sentiment",
                            "post_count",
                            "percentage"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "sentiment":
                            st.column_config.TextColumn(
                                "Sentiment"
                            ),
                        "post_count":
                            st.column_config.NumberColumn(
                                "Posts",
                                format="%d"
                            ),
                        "percentage":
                            st.column_config.ProgressColumn(
                                "Share",
                                format="%.2f%%",
                                min_value=0,
                                max_value=100
                            )
                    }
                )

    # ==========================================
    # TAB 3: MODEL CONFIDENCE
    # ==========================================

    with tab3:

        section_title(
            "AI Model Confidence",
            "Explore the confidence scores of sentiment predictions."
        )

        left, right = st.columns([1, 2])

        with left:

            metric_card(
                "Average Confidence",
                f"{avg_confidence:.2f}%",
                "🎯",
                "Across all classified posts"
            )

            st.progress(
                min(max(avg_confidence / 100, 0), 1)
            )

            with st.expander(
                "What does confidence mean?"
            ):

                st.write(
                    "Confidence represents the model's "
                    "predicted probability for its selected "
                    "sentiment class. It does not guarantee "
                    "that the prediction is correct."
                )

        with right:

            if not confidence.empty:

                data = confidence.copy()

                data["confidence_percentage"] = (
                    data["average_confidence"]
                    .astype(float) * 100
                )

                fig = px.bar(
                    data,
                    x="confidence_percentage",
                    y="sentiment",
                    orientation="h",
                    color="sentiment",
                    color_discrete_map=SENTIMENT_COLORS,
                    text="confidence_percentage",
                    title="Average Confidence by Sentiment",
                    labels={
                        "sentiment": "Sentiment",
                        "confidence_percentage": "Confidence"
                    }
                )

                fig.update_traces(
                    texttemplate="%{x:.2f}%",
                    textposition="outside"
                )

                fig.update_xaxes(
                    range=[0, 115],
                    ticksuffix="%"
                )

                fig.update_layout(
                    showlegend=False
                )

                st.plotly_chart(
                    style_chart(fig, height=350),
                    use_container_width=True
                )

            else:

                empty_state(
                    "No confidence results"
                )

        st.warning(
            "Model confidence is not the same as model accuracy."
        )

        with st.expander(
            "About the sentiment model"
        ):

            st.markdown(
                """
                - **Framework:** Apache Spark MLlib
                - **Training dataset:** ArSAS
                - **Prediction dataset:** WASM
                - **Classes:** Positive, Negative and Neutral
                - **Processing:** Batch sentiment classification
                """
            )

    # ==========================================
    # TAB 4: DATA AND EXPORT
    # ==========================================

    with tab4:

        section_title(
            "Explore and Export Results",
            "View the underlying analytics and download CSV files."
        )

        datasets = {
            "Sentiment Summary": summary,
            "Sentiment Distribution": distribution,
            "Sentiment Percentages": percentages,
            "Sentiment per Hashtag": per_hashtag,
            "Model Confidence": confidence
        }

        selected_dataset = st.selectbox(
            "Choose a dataset",
            list(datasets.keys()),
            key="sentiment_export"
        )

        export_data = datasets[selected_dataset]

        if export_data.empty:

            empty_state(
                "No data available for export"
            )

        else:

            st.caption(
                f"{len(export_data):,} records available"
            )

            st.dataframe(
                export_data,
                hide_index=True,
                use_container_width=True
            )

            st.download_button(
                "⬇ Download CSV",
                data=export_data.to_csv(
                    index=False
                ).encode("utf-8-sig"),
                file_name=(
                    selected_dataset.lower()
                    .replace(" ", "_")
                    + ".csv"
                ),
                mime="text/csv",
                key="download_sentiment_data"
            )

    st.divider()

    st.caption(
        "Sentiment results are generated using the trained "
        "Spark MLlib model. They represent batch predictions, "
        "not real-time sentiment analysis."
    )
