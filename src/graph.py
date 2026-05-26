from typing import Literal

from langgraph.graph import END, START, StateGraph

from src.config import MAX_REVISIONS, PASS_SCORE
from src.nodes import formatter_node, outline_node, reviewer_node, writer_node
from src.state import BlogState


def should_rewrite(state: BlogState) -> Literal["rewrite", "finish"]:
    score = state.get("review_score", 0.0)
    revisions = state.get("revision_count", 0)

    if score >= PASS_SCORE:
        return "finish"
    if revisions >= MAX_REVISIONS:
        return "finish"
    return "rewrite"


def build_graph():
    workflow = StateGraph(BlogState)

    workflow.add_node("outline", outline_node)
    workflow.add_node("write", writer_node)
    workflow.add_node("review", reviewer_node)
    workflow.add_node("format", formatter_node)

    workflow.add_edge(START, "outline")
    workflow.add_edge("outline", "write")
    workflow.add_edge("write", "review")
    workflow.add_conditional_edges(
        "review",
        should_rewrite,
        {"rewrite": "write", "finish": "format"},
    )
    workflow.add_edge("format", END)

    return workflow.compile()


blog_graph = build_graph()


def build_rewrite_graph():
    """Rewrite path: write → review → (optional loop) → format."""
    workflow = StateGraph(BlogState)

    workflow.add_node("write", writer_node)
    workflow.add_node("review", reviewer_node)
    workflow.add_node("format", formatter_node)

    workflow.add_edge(START, "write")
    workflow.add_edge("write", "review")
    workflow.add_conditional_edges(
        "review",
        should_rewrite,
        {"rewrite": "write", "finish": "format"},
    )
    workflow.add_edge("format", END)

    return workflow.compile()


rewrite_graph = build_rewrite_graph()
