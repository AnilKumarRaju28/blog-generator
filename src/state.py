from typing import TypedDict


class BlogState(TypedDict, total=False):
    """Shared state passed between LangGraph nodes."""

    topic: str
    audience: str
    tone: str
    outline: str
    draft: str
    review_feedback: str
    user_feedback: str
    review_score: float
    revision_count: int
    final_markdown: str
    current_step: str
