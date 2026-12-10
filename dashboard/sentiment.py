import streamlit as st
import plotly.express as px


from database import (
    get_sentiment_summary,
    get_sentiment_distribution,
    get_sentiment_percentages,
    get_sentiment_per_hashtag,
    get_sentiment_confidence
)


COLORS = {
    "positive": "#22C55E",
    "negative": "#EF4444",
    "neutral": "#94A3B8"
}


def render_sentiment_page():

    st.title("Sentiment Analytics")

    st.caption(
        "Sentiment analysis of Arabic social media posts "
        "using Spark MLlib and Spark SQL."
    )

    # Load data from MongoDB
    summary = get_sentiment_summary()
    distribution = get_sentiment_distribution()
    percentages = get_sentiment_percentages()
    per_hashtag = get_sentiment_per_hashtag()
    confidence = get_sentiment_confidence()

    if summary.empty:
        st.warning("No sentiment data available.")
        return

    row = summary.iloc[0]

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Posts",
        f"{int(row['total_posts']):,}"
    )

    col2.metric(
        "Positive Posts",
        f"{int(row['positive_posts']):,}"
    )

    col3.metric(
        "Negative Posts",
        f"{int(row['negative_posts']):,}"
    )

    col4.metric(
        "Neutral Posts",
        f"{int(row['neutral_posts']):,}"
    )

    st.metric(
        "Average Model Confidence",
        f"{float(row['average_confidence']) * 100:.2f}%"
    )

    st.divider()

    # Sentiment charts
    left, right = st.columns(2)

    with left:

        st.subheader("Sentiment Distribution")

        if not distribution.empty:

            fig = px.pie(
                distribution,
                names="sentiment",
                values="post_count",
                color="sentiment",
                color_discrete_map=COLORS,
                hole=0.45
            )

            fig.update_traces(
                textposition="inside",
                textinfo="percent+label"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    with right:

        st.subheader("Sentiment Percentages")

        if not percentages.empty:

            percentages["percentage"] = (
                percentages["percentage"].astype(float)
            )

            fig = px.bar(
                percentages,
                x="sentiment",
                y="percentage",
                color="sentiment",
                color_discrete_map=COLORS,
                text="percentage"
            )

            fig.update_traces(
                texttemplate="%{text:.2f}%",
                textposition="outside"
            )

            fig.update_yaxes(range=[0, 100])

            fig.update_layout(
                showlegend=False,
                xaxis_title="Sentiment",
                yaxis_title="Percentage (%)"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    st.divider()

    # Sentiment analysis per hashtag
    st.subheader("Sentiment by Hashtag")

    if not per_hashtag.empty:

        hashtags = sorted(
            per_hashtag["hashtag"].dropna().unique()
        )

        selected_hashtag = st.selectbox(
            "Select a hashtag",
            hashtags
        )

        filtered = per_hashtag[
            per_hashtag["hashtag"] == selected_hashtag
        ].copy()

        total = int(filtered["post_count"].sum())

        st.metric(
            "Posts for Selected Hashtag",
            f"{total:,}"
        )

        if total > 0:

            filtered["percentage"] = (
                filtered["post_count"] / total * 100
            ).round(2)

            fig = px.bar(
                filtered,
                x="sentiment",
                y="post_count",
                color="sentiment",
                color_discrete_map=COLORS,
                text="post_count"
            )

            fig.update_traces(
                textposition="outside"
            )

            fig.update_layout(
                showlegend=False,
                xaxis_title="Sentiment",
                yaxis_title="Number of Posts"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

            st.dataframe(
                filtered,
                use_container_width=True,
                hide_index=True
            )

    st.divider()

    # Model confidence
    st.subheader("Average Prediction Confidence")

    if not confidence.empty:

        confidence["confidence_percentage"] = (
            confidence["average_confidence"]
            .astype(float) * 100
        )

        fig = px.bar(
            confidence,
            x="confidence_percentage",
            y="sentiment",
            orientation="h",
            color="sentiment",
            color_discrete_map=COLORS,
            text="confidence_percentage"
        )

        fig.update_traces(
            texttemplate="%{text:.2f}%",
            textposition="outside"
        )

        fig.update_xaxes(range=[0, 110])

        fig.update_layout(
            showlegend=False,
            xaxis_title="Average Confidence (%)",
            yaxis_title="Sentiment"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.caption(
        "Confidence represents model prediction scores, "
        "not overall model accuracy."
    )