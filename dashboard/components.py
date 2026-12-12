
from pathlib import Path
from html import escape

import streamlit as st
import base64

PRIMARY = "#7C3AED"
SECONDARY = "#A78BFA"
SUCCESS = "#10B981"
DANGER = "#EF4444"
WARNING = "#F59E0B"
NEUTRAL = "#94A3B8"
TEXT = "#0F172A"
MUTED = "#64748B"


CHART_COLORS = [
    "#7C3AED",
    "#A78BFA",
    "#6366F1",
    "#C084FC",
    "#818CF8",
    "#4F46E5",
    "#DDD6FE"
]


SENTIMENT_COLORS = {
    "positive": SUCCESS,
    "negative": DANGER,
    "neutral": NEUTRAL
}


COMPARISON_COLORS = {
    "Exact": "#64748B",
    "Approximate": PRIMARY
}


# ==========================================
# SVG ICON LIBRARY
# ==========================================

ICONS = {

    "chart": '''
        <path d="M3 3v18h18"/>
        <path d="M8 16v-3"/>
        <path d="M13 16V8"/>
        <path d="M18 16V5"/>
    ''',

    "file-text": '''
        <path d="M14 2H6a2 2 0 0 0-2 2v16
                 a2 2 0 0 0 2 2h12
                 a2 2 0 0 0 2-2V8Z"/>
        <path d="M14 2v6h6"/>
        <path d="M8 13h8M8 17h8"/>
    ''',

    "layers": '''
        <path d="m12 2 10 5-10 5L2 7Z"/>
        <path d="m2 12 10 5 10-5"/>
        <path d="m2 17 10 5 10-5"/>
    ''',

    "hash": '''
        <path d="M4 9h16M4 15h16"/>
        <path d="m10 3-4 18M18 3l-4 18"/>
    ''',

    "flame": '''
        <path d="M12 22c4 0 7-3 7-7
                 0-5-4-8-7-13
                 1 6-3 7-3 10
                 -2-1-3-3-3-3
                 -2 3-2 5-2 6
                 0 4 4 7 8 7Z"/>
        <path d="M12 22c-2 0-3-2-3-4
                 0-2 2-3 3-5
                 1 2 3 3 3 5
                 0 2-1 4-3 4Z"/>
    ''',

    "trending-up": '''
        <path d="m3 17 6-6 4 4 8-8"/>
        <path d="M15 7h6v6"/>
    ''',

    "trending-down": '''
        <path d="m3 7 6 6 4-4 8 8"/>
        <path d="M15 17h6v-6"/>
    ''',

    "smile": '''
        <circle cx="12" cy="12" r="10"/>
        <path d="M8 14s1.5 3 4 3 4-3 4-3"/>
        <path d="M9 9h.01M15 9h.01"/>
    ''',

    "frown": '''
        <circle cx="12" cy="12" r="10"/>
        <path d="M8 17s1.5-3 4-3 4 3 4 3"/>
        <path d="M9 9h.01M15 9h.01"/>
    ''',

    "meh": '''
        <circle cx="12" cy="12" r="10"/>
        <path d="M8 15h8"/>
        <path d="M9 9h.01M15 9h.01"/>
    ''',

    "brain": '''
        <path d="M12 18V5"/>
        <path d="M12 5a4 4 0 0 0-8 0
                 4 4 0 0 0-1 7
                 4 4 0 0 0 3 6
                 3 3 0 0 0 6 0"/>
        <path d="M12 5a4 4 0 0 1 8 0
                 4 4 0 0 1 1 7
                 4 4 0 0 1-3 6
                 3 3 0 0 1-6 0"/>
        <path d="M6 9c0 2 2 3 3 3"/>
        <path d="M18 9c0 2-2 3-3 3"/>
    ''',

    "radio": '''
        <circle cx="12" cy="12" r="2"/>
        <path d="M16 8a6 6 0 0 1 0 8"/>
        <path d="M8 8a6 6 0 0 0 0 8"/>
        <path d="M19 5a10 10 0 0 1 0 14"/>
        <path d="M5 5a10 10 0 0 0 0 14"/>
    ''',

    "trophy": '''
        <path d="M8 21h8M12 17v4"/>
        <path d="M7 4h10v7a5 5 0 0 1-10 0Z"/>
        <path d="M7 6H3v2a4 4 0 0 0 4 4"/>
        <path d="M17 6h4v2a4 4 0 0 1-4 4"/>
    ''',

    "target": '''
        <circle cx="12" cy="12" r="10"/>
        <circle cx="12" cy="12" r="6"/>
        <circle cx="12" cy="12" r="2"/>
    ''',

    "clock": '''
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 6v6l4 2"/>
    ''',

    "droplet": '''
        <path d="M12 2C9 7 5 10 5 15
                 a7 7 0 0 0 14 0
                 c0-5-4-8-7-13Z"/>
    ''',

    "database": '''
        <ellipse cx="12" cy="5" rx="9" ry="3"/>
        <path d="M3 5v14a9 3 0 0 0 18 0V5"/>
        <path d="M3 12a9 3 0 0 0 18 0"/>
    ''',

    "search": '''
        <circle cx="11" cy="11" r="7"/>
        <path d="m20 20-4-4"/>
    ''',

    "inbox": '''
        <path d="M4 4h16l2 10v6H2v-6Z"/>
        <path d="M2 14h6l2 3h4l2-3h6"/>
    ''',

    "plug": '''
        <path d="M9 2v6M15 2v6"/>
        <path d="M6 8h12v4a6 6 0 0 1-12 0Z"/>
        <path d="M12 18v4"/>
    ''',

    "warning": '''
        <path d="m12 3 10 18H2Z"/>
        <path d="M12 9v4M12 17h.01"/>
    ''',

    "sparkles": '''
        <path d="m12 3 2.5 6.5L21 12
                 l-6.5 2.5L12 21
                 l-2.5-6.5L3 12l6.5-2.5Z"/>
        <path d="M5 3v4M3 5h4"/>
    ''',

    "minus": '''
        <path d="M5 12h14"/>
    ''',

    "gauge": '''
        <path d="M4 19a10 10 0 1 1 16 0"/>
        <path d="m12 12 5-5"/>
        <circle cx="12" cy="12" r="1"/>
    ''',

    "calculator": '''
        <rect x="5" y="2" width="14" height="20" rx="2"/>
        <path d="M8 6h8M8 10h2M14 10h2
                 M8 14h2M14 14h2
                 M8 18h2M14 18h2"/>
    ''',

    "refresh": '''
        <path d="M20 7v5h-5"/>
        <path d="M4 17v-5h5"/>
        <path d="M6 7a8 8 0 0 1 14 5"/>
        <path d="M18 17a8 8 0 0 1-14-5"/>
    ''',

    "download": '''
        <path d="M12 3v12"/>
        <path d="m7 10 5 5 5-5"/>
        <path d="M4 16v5h16v-5"/>
    ''',

    "info": '''
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 11v6M12 7h.01"/>
    ''',

    "check": '''
        <path d="m5 12 4 4L19 6"/>
    '''
}


# ==========================================
# BACKWARD COMPATIBILITY
# ==========================================

EMOJI_MAP = {
    "📊": "chart",
    "📄": "file-text",
    "🗂️": "layers",
    "🗂": "layers",
    "#️⃣": "hash",
    "🔥": "flame",
    "📈": "trending-up",
    "📉": "trending-down",
    "😊": "smile",
    "😞": "frown",
    "😐": "meh",
    "🧠": "brain",
    "📡": "radio",
    "🏆": "trophy",
    "🥇": "trophy",
    "🥈": "trophy",
    "🥉": "trophy",
    "🏅": "trophy",
    "🎯": "target",
    "⏱️": "clock",
    "🕒": "clock",
    "💧": "droplet",
    "🔍": "search",
    "📭": "inbox",
    "🔌": "plug",
    "⚠️": "warning",
    "✨": "sparkles",
    "➖": "minus",
    "🧮": "calculator",
    "⚡": "gauge",
    "🔄": "refresh",
    "⬇": "download",
    "ℹ️": "info",
    "✅": "check"
}


ICON_COLORS = {
    "smile": SUCCESS,
    "frown": DANGER,
    "meh": MUTED,
    "trending-up": SUCCESS,
    "trending-down": DANGER,
    "sparkles": PRIMARY,
    "minus": MUTED,
    "warning": WARNING
}


def safe(value):

    return escape(str(value))


def resolve_icon(name):

    return EMOJI_MAP.get(name, name)


def svg_icon(name="chart", size=24, color=PRIMARY):

    name = resolve_icon(name)

    paths = ICONS.get(
        name,
        ICONS["chart"]
    )

    svg = f"""
    <svg
        xmlns="http://www.w3.org/2000/svg"
        width="{int(size)}"
        height="{int(size)}"
        viewBox="0 0 24 24"
        fill="none"
        stroke="{safe(color)}"
        stroke-width="1.8"
        stroke-linecap="round"
        stroke-linejoin="round"
    >
        {paths}
    </svg>
    """

    encoded = base64.b64encode(
        svg.encode("utf-8")
    ).decode("ascii")

    return (
        f'<img '
        f'src="data:image/svg+xml;base64,{encoded}" '
        f'width="{int(size)}" '
        f'height="{int(size)}" '
        f'alt="" '
        f'style="display:block;flex-shrink:0;"'
        f'/>'
    )

# ==========================================
# GLOBAL CSS
# ==========================================
def load_css():

    css_path = (
        Path(__file__).resolve().parent
        / "assets"
        / "style.css"
    )

    if css_path.exists():

        css = css_path.read_text(
            encoding="utf-8"
        )

        st.html(f"<style>{css}</style>")

# ==========================================
# SIDEBAR BRAND
# ==========================================

def sidebar_brand():

    st.html(
        f"""
        <div class="at-brand">
            <div class="at-brand-icon">
                {svg_icon("chart", 27, "#FFFFFF")}
            </div>
            <div>
                <div class="at-brand-name">
                    ArabTrend
                </div>
                <div class="at-brand-description">
                    Social Media Intelligence
                </div>
            </div>
        </div>
        """,

    )


# ==========================================
# PAGE HEADER
# ==========================================

def page_header(title, description, icon="chart"):

    st.html(
        f"""
        <div class="at-page-header">
            <div class="at-header-content">
                <div class="at-header-icon">
                    {svg_icon(icon, 30)}
                </div>
                <div>
                    <div class="at-page-title">
                        {safe(title)}
                    </div>
                    <div class="at-page-description">
                        {safe(description)}
                    </div>
                </div>
            </div>
        </div>
        """,

    )


# ==========================================
# METRIC CARD
# ==========================================

def metric_card(
    label,
    value,
    icon="chart",
    description=""
):

    icon_name = resolve_icon(icon)

    icon_color = ICON_COLORS.get(
        icon_name,
        PRIMARY
    )

    st.html(
        f"""
        <div class="at-metric-card">
            <div
                class="at-metric-icon"
                style="background-color:{icon_color}18;"
            >
                {svg_icon(icon_name, 24, icon_color)}
            </div>

            <div class="at-metric-label">
                {safe(label)}
            </div>

            <div class="at-metric-value">
                {safe(value)}
            </div>

            <div class="at-metric-description">
                {safe(description)}
            </div>
        </div>
        """,

    )


# ==========================================
# CONNECTION STATUS
# ==========================================

def connection_status(connected):

    color = SUCCESS if connected else DANGER

    message = (
        "MongoDB Connected"
        if connected
        else "MongoDB Disconnected"
    )

    st.html(
        f"""
        <div class="at-status">
            {svg_icon("database", 18, color)}

            <span>{message}</span>

            <div
                class="at-status-dot"
                style="background-color:{color};
                       margin-left:auto;"
            ></div>
        </div>
        """,

    )


# ==========================================
# EMPTY STATE
# ==========================================

def empty_state(
    title="No data available",
    description="Try refreshing the page.",
    icon="inbox"
):

    st.html(
        f"""
        <div class="at-empty-state">
            <div class="at-empty-icon">
                {svg_icon(icon, 42, MUTED)}
            </div>

            <div class="at-empty-title">
                {safe(title)}
            </div>

            <div class="at-empty-description">
                {safe(description)}
            </div>
        </div>
        """,

    )


# ==========================================
# CHART STYLING
# ==========================================

def style_chart(fig, height=400):

    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#FFFFFF",
        font=dict(
            family="Arial, sans-serif",
            size=13,
            color=TEXT
        ),
        title_font=dict(
            size=17,
            color=TEXT
        ),
        margin=dict(
            l=25,
            r=25,
            t=55,
            b=35
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            font_size=13,
            font_color=TEXT
        )
    )

    fig.update_xaxes(
        gridcolor="#F1F5F9",
        linecolor="#E2E8F0",
        zeroline=False,
        automargin=True
    )

    fig.update_yaxes(
        gridcolor="#F1F5F9",
        linecolor="#E2E8F0",
        zeroline=False,
        automargin=True
    )

    return fig


def section_title(title, description=None):

    st.subheader(title)

    if description:

        st.caption(description)


# ==========================================
# FOOTER
# ==========================================

def footer():

    st.html(
        """
        <div class="at-footer">
            ArabTrend © 2026
            &nbsp; | &nbsp;
            Big Data Engineering Project
            &nbsp; | &nbsp;
            Arabic Social Media Analytics
        </div>
        """,

    )


def render_footer():

    technologies = [
        "Apache Spark",
        "Kafka",
        "MongoDB",
        "Scala",
        "Streamlit"
    ]

    tags = "".join(
        f'<span class="at-tech-tag">{tech}</span>'
        for tech in technologies
    )

    html = f"""
    <div class="at-footer">

        <div class="at-footer-main">

            <div class="at-footer-brand">

                <div class="at-footer-logo">
                    {svg_icon("chart", 26, "#7C3AED")}
                </div>

                <div>
                    <div class="at-footer-name">
                        ArabTrend
                    </div>

                    <div class="at-footer-description">
                        Arabic Social Media Intelligence Platform
                    </div>
                </div>

            </div>

            <span class="at-footer-version">
                v1.0
            </span>

        </div>

        <div class="at-footer-technologies">
            {tags}
        </div>

        <div class="at-footer-bottom">
            ArabTrend &copy; 2026
            &middot; Big Data Engineering Project
        </div>

    </div>
    """

    st.html(html)

