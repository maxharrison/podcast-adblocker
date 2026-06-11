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


def format_duration(seconds) -> str:
    """Format seconds as mm:ss or hh:mm:ss."""
    if seconds is None:
        return "-"
    seconds = int(float(seconds))
    if seconds >= 3600:
        return f"{seconds // 3600}:{(seconds % 3600) // 60:02d}:{seconds % 60:02d}"
    return f"{seconds // 60}:{seconds % 60:02d}"


def format_timestamp(seconds) -> str:
    """Format seconds as mm:ss timestamp."""
    seconds = int(seconds)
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
    if episode.get("podcast_artwork_url"):
        st.image(episode["podcast_artwork_url"], width=100)
    else:
        st.markdown("# 🎙️")
with col2:
    st.title(episode.get("title", "Unknown Episode"))
    st.caption(episode.get("podcast_title", "Unknown Podcast"))

st.divider()

# Episode status and stats
status = episode.get("status", "unknown")

if status == "completed":
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "Original Duration",
            format_duration(episode.get("original_duration_seconds")),
        )
    with col2:
        st.metric(
            "Cleaned Duration", format_duration(episode.get("cleaned_duration_seconds"))
        )
    with col3:
        st.metric(
            "Ads Removed", format_duration(episode.get("total_ad_duration_seconds", 0))
        )

    st.divider()

    # Cleaned episode player
    st.subheader("Cleaned Episode")
    if episode.get("cleaned_audio_url"):
        st.audio(episode["cleaned_audio_url"])
    else:
        st.warning("Audio not available")

    st.divider()

    # Ad segments
    st.subheader(f"Removed Ads ({episode.get('ad_segment_count', 0)} segments)")

    # Individual segments
    for i, segment in enumerate(episode.get("ad_segments", [])):
        with st.container():
            col1, col2 = st.columns([2, 3])

            with col1:
                start = segment.get("start_seconds", 0)
                end = segment.get("end_seconds", 0)
                duration = end - start
                st.markdown(
                    f"**{i + 1}. {segment.get('description', 'Ad')}**\n\n"
                    f"`{format_timestamp(start)}` → "
                    f"`{format_timestamp(end)}` "
                    f"({format_duration(duration)})"
                )

            with col2:
                # Support both clip_url (API) and audio_url (mock)
                audio_url = segment.get("clip_url") or segment.get("audio_url")
                if audio_url:
                    st.audio(audio_url)

            st.divider()

elif status == "failed":
    st.error(f"Processing failed: {episode.get('error_message', 'Unknown error')}")

    if st.button("🔄 Retry"):
        st.info("Retry functionality not yet implemented")

elif status == "processing":
    st.info("Episode is still processing...")
    if st.button("Refresh"):
        st.rerun()

# Processing metadata
with st.expander("Processing Details"):
    st.json(
        {
            "episode_id": episode.get("id"),
            "podcast_id": episode.get("podcast_id"),
            "status": episode.get("status"),
            "processed_at": episode.get("processed_at"),
            "original_duration_seconds": episode.get("original_duration_seconds"),
            "cleaned_duration_seconds": episode.get("cleaned_duration_seconds"),
            "ad_segment_count": episode.get("ad_segment_count"),
            "original_audio_url": episode.get("original_audio_url"),
            "cleaned_audio_url": episode.get("cleaned_audio_url"),
        }
    )
