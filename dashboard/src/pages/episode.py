import streamlit as st
import os
from components.api_client import MockAPIClient, DashboardAPIClient

st.set_page_config(
    page_title="Episode Details",
    page_icon="🔍",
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


def format_timestamp(seconds: int) -> str:
    """Format seconds as mm:ss timestamp."""
    return f"{seconds // 60}:{seconds % 60:02d}"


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


# Get client from session state or create new
if "client" not in st.session_state:
    st.session_state.client = get_client()

client = st.session_state.client

# Back button
if st.button("← Back"):
    st.switch_page("app.py")

# Get episode ID from session state or URL params
episode_id = st.session_state.get("selected_episode_id")

if not episode_id:
    # Allow manual selection
    st.warning("No episode selected. Select one below:")
    episodes = client.list_episodes(limit=20)
    episode_options = {
        f"{ep['podcast_title']} - {ep['title']}": ep["id"] for ep in episodes
    }

    selected = st.selectbox("Select episode", options=list(episode_options.keys()))
    if selected:
        episode_id = episode_options[selected]
        st.session_state.selected_episode_id = episode_id
        st.rerun()
    st.stop()

# Fetch episode details
episode = client.get_episode(episode_id)

if not episode:
    st.error("Episode not found")
    st.stop()

# Header
col1, col2 = st.columns([1, 5])
with col1:
    st.image(episode["podcast_artwork_url"], width=100)
with col2:
    st.title(episode["title"])
    st.caption(episode["podcast_title"])

st.divider()

# Episode status and stats
if episode["status"] == "completed":
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Original Duration", format_duration(episode["original_duration_seconds"])
        )
    with col2:
        st.metric(
            "Cleaned Duration", format_duration(episode["cleaned_duration_seconds"])
        )
    with col3:
        st.metric("Ads Removed", format_duration(episode["total_ad_duration_seconds"]))

    st.divider()

    # Cleaned episode player
    st.subheader("Cleaned Episode")
    st.audio(episode["cleaned_audio_url"])

    st.divider()

    # Ad segments
    st.subheader(f"Removed Ads ({episode['ad_segment_count']} segments)")

    # Individual segments
    for i, segment in enumerate(episode.get("ad_segments", [])):
        with st.container():
            col1, col2 = st.columns([2, 3])

            with col1:
                duration = segment["end_seconds"] - segment["start_seconds"]
                st.markdown(
                    f"**{i + 1}. {segment['description']}**\n\n"
                    f"`{format_timestamp(segment['start_seconds'])}` → "
                    f"`{format_timestamp(segment['end_seconds'])}` "
                    f"({format_duration(duration)})"
                )

            with col2:
                st.audio(segment["audio_url"])

            st.divider()

elif episode["status"] == "failed":
    st.error(f"Processing failed: {episode.get('error_message', 'Unknown error')}")

    if st.button("🔄 Retry"):
        st.info("Retry functionality not yet implemented")

elif episode["status"] == "processing":
    st.info("Episode is still processing...")
    if st.button("Refresh"):
        st.rerun()

# Processing metadata
with st.expander("Processing Details"):
    st.json(
        {
            "episode_id": episode["id"],
            "podcast_id": episode["podcast_id"],
            "status": episode["status"],
            "processed_at": episode["processed_at"],
            "original_duration_seconds": episode["original_duration_seconds"],
            "cleaned_duration_seconds": episode.get("cleaned_duration_seconds"),
            "ad_segment_count": episode["ad_segment_count"],
            "original_audio_url": episode["original_audio_url"],
            "cleaned_audio_url": episode.get("cleaned_audio_url"),
        }
    )
