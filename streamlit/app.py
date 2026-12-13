import sys
from datetime import datetime
from pathlib import Path

# Add the project root directory to Python path using pathlib
project_root = Path(__file__).parent.parent
sys.path.append(str(project_root))

import pandas as pd
import streamlit as st

from evaluate import calculate_metrics
from pipeline.scam_detector.detector import ScamDetector

# ---------------------------------------------------------------------------
# Personal branding: edit these to make the app yours
# ---------------------------------------------------------------------------
APP_NAME = "ScamGuard"
APP_ICON = "🛡️"
TAGLINE = "AI-powered scam detection for SMS, email and chat messages"
AUTHOR = ""  # e.g. "Your Name"; shown in the sidebar footer when set
AUTHOR_LINK = ""  # e.g. a GitHub or LinkedIn URL

EXAMPLES = {
    "🎁 Prize": "Congratulations! You've won ₹50,000 in our lucky draw. "
               "Click http://bit.ly/claim-now and pay ₹99 processing fee to claim.",
    "🏦 Bank KYC": "Dear customer, your bank account will be blocked today. "
                  "Update your KYC immediately by sharing the OTP sent to your phone.",
    "📦 Delivery": "Your parcel could not be delivered. Reschedule at "
                  "http://track-parcel-help.xyz within 24 hours.",
    "✅ Legit": "Reminder: Your gas cylinder booking is confirmed for tomorrow.",
}

VERDICTS = {
    "Scam": {"color": "red", "icon": ":material/gpp_bad:", "headline": "Likely a scam",
             "advice": "Don't click links, share OTPs or send money. Block and report the sender."},
    "Not Scam": {"color": "green", "icon": ":material/verified_user:", "headline": "Looks safe",
                 "advice": "No strong scam signals found. Still verify anything that asks for money or personal data."},
    "Uncertain": {"color": "orange", "icon": ":material/help:", "headline": "Can't tell for sure",
                  "advice": "Treat with caution and confirm with the sender through an official channel."},
}

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="wide")


@st.cache_resource
def get_detector() -> ScamDetector:
    """Create the detector once per server instead of on every rerun."""
    return ScamDetector()


try:
    detector = get_detector()
except ValueError as e:
    st.error(
        "**Gemini API key not found.** Add `GEMINI_API_KEY` to a `.env` file in the project folder "
        "when running locally, or to the app's **Secrets** when deployed on Streamlit Cloud.",
        icon=":material/key_off:",
    )
    st.caption(f"Details: {e}")
    st.stop()

if "history" not in st.session_state:
    st.session_state.history = []
if "message" not in st.session_state:
    st.session_state.message = ""


def use_example() -> None:
    choice = st.session_state.example_choice
    if choice:
        st.session_state.message = EXAMPLES[choice]


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title(f"{APP_ICON} {APP_NAME}")
st.markdown(f"<p style='font-size:1.1rem;opacity:0.75;margin-top:-0.75rem'>{TAGLINE}</p>",
            unsafe_allow_html=True)

tab1, tab2 = st.tabs([":material/search: Check a message", ":material/analytics: Evaluate a dataset"])

# ---------------------------------------------------------------------------
# Single message analysis
# ---------------------------------------------------------------------------
with tab1:
    left, right = st.columns([3, 2], gap="large")

    with left:
        st.pills("Try an example", list(EXAMPLES), key="example_choice", on_change=use_example)
        user_input = st.text_area(
            "Message to check",
            key="message",
            height=170,
            placeholder="Paste a suspicious SMS, email or WhatsApp message here…",
        )
        analyze = st.button("Analyze message", type="primary", icon=":material/shield:",
                            use_container_width=True)

    with right:
        if analyze and not user_input.strip():
            st.warning("Please enter a message to analyze.", icon=":material/edit:")
        elif analyze:
            with st.spinner("Inspecting message…"):
                try:
                    result = detector.detect(user_input)
                except Exception as e:
                    result = None
                    st.error(f"Analysis failed: {e}", icon=":material/error:")

            if result:
                label = result.get("label", "Uncertain")
                st.session_state.history.append({
                    "message": user_input.strip(),
                    "label": label,
                    "time": datetime.now().strftime("%H:%M"),
                })
                v = VERDICTS.get(label, VERDICTS["Uncertain"])

                with st.container(border=True):
                    st.badge(label, icon=v["icon"], color=v["color"])
                    st.markdown(f"### :{v['color']}[{v['headline']}]")
                    st.caption(v["advice"])
                    st.markdown(f"**Intent:** {result.get('intent', 'Unknown')}")

                    risk_factors = result.get("risk_factors", [])
                    if risk_factors:
                        st.markdown("**Red flags**")
                        st.markdown(" ".join(f":red-badge[{f}]" for f in risk_factors))
                    else:
                        st.markdown(":green-badge[No red flags found]")

                with st.expander("How the AI reached this verdict", icon=":material/psychology:"):
                    st.write(result.get("reasoning", "No reasoning provided"))
        else:
            with st.container(border=True):
                st.markdown("#### :material/tips_and_updates: How it works")
                st.markdown(
                    "1. Paste any message you're unsure about\n"
                    "2. The AI checks intent, urgency, links and requests for money or data\n"
                    "3. You get a verdict, the red flags it found and its reasoning"
                )

# ---------------------------------------------------------------------------
# Dataset evaluation
# ---------------------------------------------------------------------------
with tab2:
    st.markdown("Upload a CSV with a **`text`** (or **`message_text`**) column and a **`label`** column "
                "(`Scam` / `Not Scam`).")

    uploaded_file = st.file_uploader("Choose CSV file", type=["csv"], label_visibility="collapsed")

    if uploaded_file:
        try:
            df = pd.read_csv(uploaded_file)
        except Exception as e:
            st.error(f"Error loading CSV file: {e}")
            df = None

        if df is not None:
            text_col = next((c for c in ("text", "message_text") if c in df.columns), None)

            if text_col is None or "label" not in df.columns:
                st.error("CSV must contain 'text' (or 'message_text') and 'label' columns")
            else:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
                    c1.markdown(f"**{uploaded_file.name}** · {len(df)} messages")
                    limit = c2.number_input("Messages to evaluate", min_value=1,
                                            max_value=len(df), value=min(50, len(df)))
                    run = c3.button("Evaluate", type="primary", icon=":material/play_arrow:",
                                    use_container_width=True)
                    with st.expander("Preview data"):
                        st.dataframe(df.head(), hide_index=True)

                if run:
                    with st.spinner(f"Analyzing {limit} messages…"):
                        try:
                            messages = df[text_col].tolist()[:limit]
                            actual_labels = df["label"].tolist()[:limit]
                            predicted = detector.detect_batch(messages)
                            predicted_labels = [r["label"] for r in predicted]
                            results = calculate_metrics(actual_labels, predicted_labels)
                        except Exception as e:
                            results = None
                            st.error(f"Error processing dataset: {e}")

                    if results:
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Accuracy", f"{results['accuracy']}%", border=True)
                        m2.metric("Predictions", results["total"], border=True)
                        m3.metric("Correct", results["correct"], border=True)

                        st.subheader("Per-class metrics")
                        class_df = pd.DataFrame([
                            {"Class": label.title(),
                             "Recall": m["recall"],
                             "F1-score": m["f1_score"]}
                            for label, m in results["class_metrics"].items()
                        ])
                        st.dataframe(
                            class_df, hide_index=True, use_container_width=True,
                            column_config={
                                "Recall": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100),
                                "F1-score": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100),
                            },
                        )

                        st.subheader("Predictions")
                        detail = pd.DataFrame({
                            "Message": messages,
                            "Actual": actual_labels,
                            "Predicted": predicted_labels,
                        })
                        detail["Correct"] = [
                            str(a).strip().lower() == str(p).strip().lower()
                            for a, p in zip(actual_labels, predicted_labels)
                        ]
                        st.dataframe(detail, hide_index=True, use_container_width=True)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(f"## {APP_ICON} {APP_NAME}")
    st.caption(TAGLINE)

    history = st.session_state.history
    scams = sum(1 for h in history if h["label"] == "Scam")
    c1, c2 = st.columns(2)
    c1.metric("Checked", len(history))
    c2.metric("Scams caught", scams)

    st.markdown("#### Recent checks")
    if not history:
        st.caption("Messages you analyze will show up here.")
    for item in reversed(history[-8:]):
        v = VERDICTS.get(item["label"], VERDICTS["Uncertain"])
        with st.container(border=True):
            st.badge(item["label"], icon=v["icon"], color=v["color"])
            preview = item["message"][:70] + ("…" if len(item["message"]) > 70 else "")
            st.caption(f"{item['time']} · {preview}")
    if history and st.button("Clear history", icon=":material/delete:", use_container_width=True):
        st.session_state.history = []
        st.rerun()

    st.divider()
    if AUTHOR:
        st.caption(f"Built by [{AUTHOR}]({AUTHOR_LINK})" if AUTHOR_LINK else f"Built by {AUTHOR}")
    st.caption("Powered by Gemini · Results are AI estimates, not guarantees.")
