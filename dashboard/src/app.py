import streamlit as st
import os
from datetime import datetime
from components.api_client import MockAPIClient, DashboardAPIClient

st.set_page_config(
    page_title="Podcast Adblocker",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Hide sidebar navigation
st.markdown(
    """
    <style>
    [data-testid="stSidebarNav"] {display: none;}
    </style>
    """,
    unsafe_allow_html=True,
)


def format_duration(seconds: float | int | None) -> str:
    """Format seconds as mm:ss or hh:mm:ss."""
    if seconds is None:
        return "-"
    seconds = int(seconds)
    if seconds >= 3600:
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
    return f"{seconds // 60}:{seconds % 60:02d}"


def format_time_ago(iso_string: str) -> str:
    """Format ISO timestamp as relative time."""
    dt = datetime.fromisoformat(iso_string)
    # Make now timezone-aware if dt is timezone-aware
    if dt.tzinfo is not None:
        from datetime import timezone

        now = datetime.now(timezone.utc)
    else:
        now = datetime.now()
    diff = now - dt

    if diff.days > 0:
        return f"{diff.days}d ago"
    hours = diff.seconds // 3600
    if hours > 0:
        return f"{hours}h ago"
    minutes = diff.seconds // 60
    return f"{minutes}m ago"


def get_client():
    """Get API client - mock for dev, real for production."""
    use_mock = os.getenv("USE_MOCK_API", "false").lower() == "true"

    if use_mock:
        return MockAPIClient()

    try:
        return DashboardAPIClient(
            base_url=st.secrets["api_base_url"],
            api_key=st.secrets["api_key"],
        )
    except KeyError:
        return MockAPIClient()


# Initialize client (cached to preserve mock data across reruns)
if "client" not in st.session_state:
    st.session_state.client = get_client()

client = st.session_state.client

# Header
col_title, col_nav = st.columns([4, 1])
with col_title:
    st.title("🎙️ Podcast Adblocker")
with col_nav:
    if st.button("📋 Manage Podcasts"):
        st.switch_page("pages/podcasts.py")

# Stats row
stats = client.get_stats()
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.metric("Episodes", stats["total_episodes"])
with col2:
    st.metric("Ads Removed", stats["total_ads_removed"])
with col3:
    st.metric("Time Saved", format_duration(stats["total_ad_time_seconds"]))
with col4:
    if stats["failures_today"] > 0:
        st.metric(
            "Failures Today", stats["failures_today"], delta=None, delta_color="inverse"
        )
    else:
        st.metric("Failures Today", "0")

st.divider()

# Add Podcast section
st.subheader("Add Podcast")
col1, col2 = st.columns(2)

with col1:
    feed_url = st.text_input(
        "RSS Feed URL", placeholder="https://feeds.example.com/podcast.xml"
    )
    if feed_url and st.button("Add Feed"):
        response = client.add_podcast(feed_url)
        st.success(f"Added! {response.get('message', '')}")

with col2:
    search_query = st.text_input("Search for podcast", placeholder="Search by name...")
    if search_query:
        results = client.search_itunes(search_query)
        if results:
            for result in results:
                col_img, col_info, col_btn = st.columns([1, 4, 1])
                with col_img:
                    st.image(result["artwork_url"], width=40)
                with col_info:
                    st.caption(f"**{result['title']}** · {result['artist']}")
                with col_btn:
                    if st.button("Add", key=f"add_{result['id']}"):
                        response = client.add_podcast(result["feed_url"])
                        st.success("Added!")

st.divider()

# Recent Episodes section
col1, col2 = st.columns([3, 1])
with col1:
    st.subheader("Recent Episodes")
with col2:
    show_only_failures = st.checkbox("Failures only")

episodes = client.list_episodes(
    status="failed" if show_only_failures else None, limit=10
)

for ep in episodes:
    col_img, col_info, col_audio, col_btn = st.columns([1, 4, 4, 1])

    with col_img:
        if ep.get("podcast_artwork_url"):
            st.image(ep["podcast_artwork_url"], width=50)
        else:
            st.markdown("🎙️")

    with col_info:
        status_icon = {"completed": "✓", "failed": "✗", "processing": "⏳"}.get(
            ep["status"], "?"
        )
        status_color = {
            "completed": "green",
            "failed": "red",
            "processing": "orange",
        }.get(ep["status"], "gray")

        st.markdown(f":{status_color}[{status_icon}] **{ep['title']}**")

        if ep["status"] == "completed":
            st.caption(
                f"{format_time_ago(ep['processed_at'])} · removed {format_duration(ep['total_ad_duration_seconds'])} ads"
            )
        elif ep["status"] == "failed":
            st.caption(f":{status_color}[{ep.get('error_message', 'Unknown error')}]")
        else:
            st.caption("Processing...")

    with col_audio:
        if ep["status"] == "completed":
            st.audio(ep["cleaned_audio_url"])

    with col_btn:
        if ep["status"] == "completed":
            if st.button("→", key=f"details_{ep['id']}", help="View details"):
                st.session_state.selected_episode_id = ep["id"]
                st.switch_page("pages/episode.py")

if not episodes:
    st.info("No episodes yet.")
