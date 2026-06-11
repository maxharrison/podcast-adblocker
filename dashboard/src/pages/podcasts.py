import streamlit as st
import os
from datetime import datetime
from components.api_client import MockAPIClient, DashboardAPIClient

st.set_page_config(
    page_title="Podcasts",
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


def format_time_ago(iso_string: str | None) -> str:
    """Format ISO timestamp as relative time."""
    if not iso_string:
        return "-"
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


def get_s3_public_url() -> str:
    """Get S3 public URL from secrets or environment."""
    try:
        return st.secrets.get("s3_public_url", "")
    except Exception:
        return os.getenv("S3_PUBLIC_URL", "")


# Get client from session state or create new
if "client" not in st.session_state:
    st.session_state.client = get_client()

client = st.session_state.client
s3_public_url = get_s3_public_url()

# Back button
if st.button("← Back to Dashboard"):
    st.switch_page("app.py")

# Header
st.title("🎙️ Subscribed Podcasts")
st.caption("Manage your podcast subscriptions and get ad-free feed URLs")

st.divider()

# Fetch podcasts
podcasts = client.list_podcasts()

if not podcasts:
    st.info("No podcasts subscribed yet. Add one from the dashboard!")
    st.stop()

# Display podcasts
for podcast in podcasts:
    with st.container():
        col_img, col_info, col_feed, col_actions = st.columns([1, 3, 4, 1])

        with col_img:
            if podcast.get("artwork_url"):
                st.image(podcast["artwork_url"], width=80)
            else:
                st.markdown("# 🎙️")

        with col_info:
            st.markdown(f"**{podcast.get('title', 'Unknown')}**")
            author = podcast.get("author", "")
            if author:
                st.caption(f"By {author}")
            st.caption(f"Added {format_time_ago(podcast.get('created_at'))}")

        with col_feed:
            feed_guid = podcast.get("id")
            if s3_public_url and feed_guid:
                adblocked_feed_url = f"{s3_public_url}/{feed_guid}/feed.xml"
                st.text_input(
                    "Ad-free Feed URL",
                    value=adblocked_feed_url,
                    key=f"feed_url_{feed_guid}",
                    help="Copy this URL into your podcast app",
                    label_visibility="collapsed",
                )
                st.caption("Copy this URL to your podcast app for ad-free episodes")
            else:
                st.caption(
                    "Feed URL not available - configure s3_public_url in secrets"
                )

        with col_actions:
            if st.button("🗑️", key=f"delete_{podcast.get('id')}", help="Delete podcast"):
                st.session_state[f"confirm_delete_{podcast.get('id')}"] = True
                st.rerun()

        # Confirmation dialog
        if st.session_state.get(f"confirm_delete_{podcast.get('id')}"):
            st.warning(
                f"Are you sure you want to delete **{podcast.get('title')}** and all its episodes?"
            )
            col_yes, col_no = st.columns(2)
            with col_yes:
                if st.button(
                    "Yes, delete",
                    key=f"confirm_yes_{podcast.get('id')}",
                    type="primary",
                ):
                    try:
                        client.delete_podcast(podcast.get("id"))
                        st.success("Podcast deleted successfully!")
                        del st.session_state[f"confirm_delete_{podcast.get('id')}"]
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed to delete: {e}")
            with col_no:
                if st.button("Cancel", key=f"confirm_no_{podcast.get('id')}"):
                    del st.session_state[f"confirm_delete_{podcast.get('id')}"]
                    st.rerun()

        st.divider()

# Summary
st.caption(f"Total: {len(podcasts)} podcast(s)")
