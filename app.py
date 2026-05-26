import re
from datetime import datetime
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from src.config import GROQ_API_KEY, OUTPUTS_DIR, PASS_SCORE
from src.graph import blog_graph, rewrite_graph
from src.history import (
    create_session,
    delete_session,
    get_session,
    list_sessions,
    upsert_session,
)

load_dotenv()

STEP_LABELS = {
    "outline": "Generating outline",
    "write": "Writing draft",
    "review": "Reviewing quality",
    "finish": "Formatting final post",
}

TONE_OPTIONS = ["professional", "conversational", "educational", "enthusiastic"]
DEFAULT_AUDIENCE = "developers and technical writers"
DEFAULT_TONE = "professional"

st.set_page_config(
    page_title="Blog Generator",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_styles():
    st.markdown(
        """
        <style>
        /* Main layout — use full width in wide mode */
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 100%;
            padding-left: 2.5rem;
            padding-right: 2.5rem;
        }
        @media (min-width: 1200px) {
            .main .block-container {
                padding-left: 4rem;
                padding-right: 4rem;
            }
        }

        /* Page header */
        .page-header {
            text-align: center;
            margin-bottom: 2rem;
        }
        .page-header h1 {
            color: #F0F6FC !important;
            font-size: 2.25rem !important;
            font-weight: 700 !important;
            letter-spacing: -0.03em;
            margin-bottom: 0.35rem !important;
        }
        .page-header p {
            color: #8B949E !important;
            font-size: 1rem !important;
            margin: 0 !important;
        }

        /* Workflow steps on home */
        .steps-row {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 0.5rem;
            margin: 1rem 0 0.25rem 0;
        }
        .step-pill {
            background: rgba(255, 107, 107, 0.12);
            color: #FF8E8E;
            border: 1px solid rgba(255, 107, 107, 0.25);
            border-radius: 999px;
            padding: 0.25rem 0.75rem;
            font-size: 0.75rem;
            font-weight: 500;
        }

        /* Sidebar */
        div[data-testid="stSidebar"] {
            background-color: #0D1117;
            border-right: 1px solid #21262D;
        }
        div[data-testid="stSidebar"] .block-container {
            padding-top: 1.25rem;
        }
        div[data-testid="stSidebar"] h2, div[data-testid="stSidebar"] h3 {
            color: #F0F6FC !important;
        }
        div[data-testid="stSidebar"] .stMarkdown p {
            color: #8B949E;
        }

        /* Form card accent */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-radius: 12px !important;
            border-color: #30363D !important;
            background: linear-gradient(180deg, #161B22 0%, #0D1117 100%);
            box-shadow: 0 4px 24px rgba(0, 0, 0, 0.35);
        }

        /* Article view */
        .article-meta {
            color: #8B949E;
            font-size: 0.9rem;
            margin-bottom: 1rem;
        }
        div[data-testid="stMarkdownContainer"] h1,
        div[data-testid="stMarkdownContainer"] h2,
        div[data-testid="stMarkdownContainer"] h3 {
            color: #F0F6FC;
        }

        /* Primary button */
        .stButton > button[kind="primary"] {
            border-radius: 8px;
            font-weight: 600;
            padding: 0.6rem 1.25rem;
        }

        /* Hide Streamlit header clutter */
        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header():
    st.markdown(
        """
        <div class="page-header">
            <h1>✍️ Blog Generator</h1>
            <p>LangGraph workflow · Powered by Groq</p>
            <div class="steps-row">
                <span class="step-pill">Outline</span>
                <span class="step-pill">Write</span>
                <span class="step-pill">Review</span>
                <span class="step-pill">Rewrite</span>
                <span class="step-pill">Format</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def slugify(text: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", text.lower())
    slug = re.sub(r"[\s_-]+", "-", slug).strip("-")
    return slug[:60] or "blog-post"


def save_markdown(content: str, topic: str, existing_path: str | None = None) -> Path:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    if existing_path:
        path = Path(existing_path)
        if path.exists():
            path.write_text(content, encoding="utf-8")
            return path
    filename = f"{slugify(topic)}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    path = OUTPUTS_DIR / filename
    path.write_text(content, encoding="utf-8")
    return path


def init_session_state():
    defaults = {
        "active_session_id": None,
        "result": None,
        "saved_path": None,
        "blog_topic": "",
        "blog_audience": "",
        "blog_tone": DEFAULT_TONE,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    if st.session_state.active_session_id is None:
        session = create_session()
        upsert_session(session)
        st.session_state.active_session_id = session["id"]


def _clear_form_widgets():
    for key in ("form_topic", "form_audience", "form_tone"):
        st.session_state.pop(key, None)


def sync_form_widgets():
    """Initialize widget keys from stored blog fields (only if widgets not yet created)."""
    if "form_topic" not in st.session_state:
        st.session_state.form_topic = st.session_state.get("blog_topic", "")
    if "form_audience" not in st.session_state:
        st.session_state.form_audience = st.session_state.get("blog_audience", "")
    if "form_tone" not in st.session_state:
        st.session_state.form_tone = st.session_state.get("blog_tone", DEFAULT_TONE)


def clear_form_state():
    """Reset stored blog fields and widget state."""
    _clear_form_widgets()
    st.session_state.blog_topic = ""
    st.session_state.blog_audience = ""
    st.session_state.blog_tone = DEFAULT_TONE
    st.session_state.result = None
    st.session_state.saved_path = None


def get_active_session() -> dict:
    session = get_session(st.session_state.active_session_id)
    if session is None:
        session = create_session(
            topic=st.session_state.blog_topic,
            audience=st.session_state.blog_audience,
            tone=st.session_state.blog_tone,
        )
        upsert_session(session)
        st.session_state.active_session_id = session["id"]
    return session


def persist_active_session():
    session = get_active_session()
    session["topic"] = st.session_state.blog_topic
    session["audience"] = st.session_state.blog_audience
    session["tone"] = st.session_state.blog_tone
    session["result"] = st.session_state.result
    session["saved_path"] = st.session_state.saved_path
    upsert_session(session)


def load_session_into_state(session: dict):
    st.session_state.active_session_id = session["id"]
    st.session_state.blog_topic = session.get("topic", "")
    st.session_state.blog_audience = session.get("audience", "")
    st.session_state.blog_tone = session.get("tone", DEFAULT_TONE)
    st.session_state.result = session.get("result")
    st.session_state.saved_path = session.get("saved_path")
    _clear_form_widgets()
    if not st.session_state.result:
        sync_form_widgets()


def start_new_chat():
    current = get_active_session()
    if not current.get("result") and not st.session_state.get("blog_topic", "").strip():
        delete_session(current["id"])
    else:
        persist_active_session()

    session = create_session()
    upsert_session(session)
    st.session_state.active_session_id = session["id"]
    clear_form_state()


def format_session_label(session: dict) -> str:
    title = session.get("title", "Untitled")
    if len(title) > 36:
        title = title[:33] + "..."
    updated = session.get("updated_at", "")
    try:
        dt = datetime.fromisoformat(updated)
        date_str = dt.strftime("%b %d, %H:%M")
    except ValueError:
        date_str = ""
    return f"{title} · {date_str}" if date_str else title


def render_compose_form() -> tuple[str, str, str, bool]:
    """Full-width form with fields in a horizontal row."""
    sync_form_widgets()
    with st.container(border=True):
        st.markdown("#### Create a new blog")
        st.caption(
            "Tell us your topic and who you're writing for. "
            "We'll outline, draft, review, and polish automatically."
        )
        st.markdown("")

        col_topic, col_audience, col_tone = st.columns(3, gap="large")
        with col_topic:
            topic = st.text_input(
                "Topic",
                placeholder="e.g. How AI affects the environment",
                key="form_topic",
                help="What should the blog post be about?",
            )
        with col_audience:
            audience = st.text_input(
                "Audience",
                placeholder="e.g. School students, developers",
                key="form_audience",
                help="Who are you writing for?",
            )
        with col_tone:
            tone = st.selectbox(
                "Tone",
                TONE_OPTIONS,
                format_func=str.capitalize,
                key="form_tone",
                help="Writing style for the post",
            )

        st.markdown("")
        _, btn_col, _ = st.columns([1, 2, 1])
        with btn_col:
            generate = st.button(
                "✨ Generate blog",
                type="primary",
                use_container_width=True,
            )
    return topic, audience, tone, generate


def display_result(result: dict, topic: str):
    final = result.get("final_markdown") or result.get("draft", "")
    if not final:
        return

    with st.container(border=True):
        st.markdown("##### Final blog post")
        st.markdown(final)

    path = save_markdown(final, topic, st.session_state.saved_path)
    st.session_state.saved_path = str(path)
    persist_active_session()

    with st.container():
        score = result.get("review_score")
        revisions = result.get("revision_count", 0)
        m1, m2, m3 = st.columns(3)
        if score is not None:
            m1.metric("Review score", f"{score:.1f} / 10")
        m2.metric("Write attempts", revisions)
        m3.download_button(
            label="⬇️ Download",
            data=final,
            file_name=path.name,
            mime="text/markdown",
            use_container_width=True,
            key=f"download-{st.session_state.active_session_id}",
        )

        with st.expander("📋 Outline"):
            st.markdown(result.get("outline", "_No outline saved._"))
        with st.expander("📝 Draft before formatting"):
            st.markdown(result.get("draft", "_No draft saved._"))
        if result.get("review_feedback"):
            with st.expander("💬 Editor review notes"):
                st.markdown(result["review_feedback"])

        st.caption(f"Saved to `{path}`")


def run_workflow(topic: str, audience: str, tone: str) -> dict:
    initial_state = {
        "topic": topic,
        "audience": audience,
        "tone": tone,
        "revision_count": 0,
        "user_feedback": "",
    }

    progress = st.progress(0, text="Starting workflow...")
    status = st.empty()
    preview = st.empty()

    result = dict(initial_state)
    step_index = 0
    total_steps_estimate = 6

    for event in blog_graph.stream(initial_state, stream_mode="updates"):
        for node_name, update in event.items():
            result.update(update)
            step = update.get("current_step", node_name)
            label = STEP_LABELS.get(step, node_name)
            step_index += 1
            progress.progress(
                min(step_index / total_steps_estimate, 1.0),
                text=label,
            )
            status.info(f"**{label}**")

            if update.get("final_markdown"):
                preview.markdown(update["final_markdown"])
            elif update.get("draft"):
                preview.caption(
                    "_Draft in progress — final version comes after review & format._"
                )
                preview.markdown(update["draft"])
            elif update.get("outline"):
                preview.caption("_Building outline…_")
                preview.markdown(update["outline"])

            if update.get("review_score") is not None and update["review_score"] < PASS_SCORE:
                status.warning(
                    f"Score {update['review_score']:.1f}/10 — auto-rewriting draft "
                    f"(pass threshold is {PASS_SCORE})…"
                )

    progress.progress(1.0, text="Done!")
    status.success("Blog generation complete.")
    preview.empty()
    return result


def run_manual_rewrite(feedback: str) -> dict:
    base = dict(st.session_state.result)
    base["user_feedback"] = feedback.strip()
    base["review_feedback"] = ""
    base.pop("final_markdown", None)

    progress = st.progress(0, text="Rewriting with your feedback...")
    status = st.empty()
    result = dict(base)
    step_index = 0

    for event in rewrite_graph.stream(base, stream_mode="updates"):
        for node_name, update in event.items():
            result.update(update)
            step_index += 1
            label = STEP_LABELS.get(update.get("current_step", node_name), node_name)
            progress.progress(min(step_index / 4, 1.0), text=label)
            status.info(f"**{label}**")

            if update.get("review_score") is not None and update["review_score"] < PASS_SCORE:
                status.warning(
                    f"Auto-review score {update['review_score']:.1f}/10 — "
                    "running another write pass…"
                )

    progress.progress(1.0, text="Rewrite complete.")
    status.success("Updated blog ready.")
    result["user_feedback"] = ""
    return result


def render_sidebar():
    st.markdown("### Workspace")
    if st.button("＋ New blog", type="primary", use_container_width=True):
        start_new_chat()
        st.rerun()

    st.divider()
    st.markdown("#### Previous blogs")
    active_id = st.session_state.active_session_id
    sessions = [s for s in list_sessions() if s.get("result") is not None]

    if not sessions:
        st.caption("No history yet. Generate your first blog!")
    else:
        for session in sessions:
            sid = session["id"]
            is_active = sid == active_id
            label = format_session_label(session)
            if st.button(
                label,
                key=f"hist-{sid}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
                disabled=is_active,
            ):
                persist_active_session()
                loaded = get_session(sid)
                if loaded:
                    load_session_into_state(loaded)
                    st.rerun()

    st.divider()
    with st.expander("How it works", expanded=False):
        st.markdown(
            """
1. **Outline** — plan sections  
2. **Write** — full draft  
3. **Review** — AI scores 1–10  
4. **Rewrite** — auto if score &lt; 7  
5. **Format** — final polish  

Use **Request changes** under a post for manual edits.
            """
        )


def main():
    init_session_state()
    inject_styles()

    if not GROQ_API_KEY:
        st.error(
            "Missing `GROQ_API_KEY`. Copy `.env.example` to `.env` and add your Groq API key."
        )
        st.stop()

    with st.sidebar:
        render_sidebar()

    render_page_header()

    has_result = bool(st.session_state.result)
    generate = False

    if not has_result:
        topic, audience, tone, generate = render_compose_form()
    else:
        topic = st.session_state.blog_topic
        audience = st.session_state.blog_audience
        tone = st.session_state.blog_tone
        if st.session_state.blog_topic:
            st.markdown(f"## {st.session_state.blog_topic}")
            st.markdown(
                f'<p class="article-meta">Audience: {st.session_state.blog_audience or DEFAULT_AUDIENCE}'
                f" · Tone: {st.session_state.blog_tone.capitalize()}</p>",
                unsafe_allow_html=True,
            )

    if generate:
        if not topic.strip():
            st.warning("Please enter a topic.")
            st.stop()

        audience_val = audience.strip() or DEFAULT_AUDIENCE
        topic_val = topic.strip()
        tone_val = tone

        st.session_state.blog_topic = topic_val
        st.session_state.blog_audience = audience_val
        st.session_state.blog_tone = tone_val
        st.session_state.saved_path = None
        persist_active_session()

        with st.spinner("Running LangGraph workflow..."):
            try:
                result = run_workflow(topic_val, audience_val, tone_val)
                st.session_state.result = result
                persist_active_session()
            except Exception as exc:
                st.error(f"Generation failed: {exc}")
                st.stop()

        st.divider()
        display_result(st.session_state.result, topic_val)

    elif has_result:
        st.divider()
        display_result(
            st.session_state.result,
            st.session_state.blog_topic or "blog-post",
        )

    if st.session_state.result:
        rewrite_clicked = False
        user_notes = ""
        st.divider()
        with st.container(border=True):
            st.markdown("##### Request changes")
            st.caption("Runs write → review → format again with your notes.")
            notes_col, btn_col = st.columns([3, 1], gap="large")
            with notes_col:
                user_notes = st.text_area(
                    "Your feedback",
                    placeholder="e.g. Add a code example in section 2, shorten the intro",
                    height=100,
                    label_visibility="collapsed",
                )
            with btn_col:
                st.markdown("")
                st.markdown("")
                rewrite_clicked = st.button(
                    "🔄 Rewrite",
                    use_container_width=True,
                    type="secondary",
                )

        if rewrite_clicked:
            if not user_notes.strip():
                st.warning("Please enter what you want changed.")
            else:
                with st.spinner("Applying your feedback..."):
                    try:
                        updated = run_manual_rewrite(user_notes)
                        st.session_state.result = updated
                        persist_active_session()
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Rewrite failed: {exc}")


if __name__ == "__main__":
    main()
