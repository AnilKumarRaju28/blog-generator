from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_llm
from src.prompts import (
    USER_REVISION_NOTES,
    WRITER_REVISION_NOTES,
    WRITER_SYSTEM,
    WRITER_USER,
)
from src.state import BlogState


def writer_node(state: BlogState) -> dict:
    revision_count = state.get("revision_count", 0) + 1
    review_feedback = state.get("review_feedback", "")
    user_feedback = state.get("user_feedback", "")

    revision_notes = ""
    if user_feedback:
        revision_notes = USER_REVISION_NOTES.format(feedback=user_feedback)
    elif revision_count > 1 and review_feedback:
        revision_notes = WRITER_REVISION_NOTES.format(feedback=review_feedback)

    llm = get_llm(temperature=0.7)
    messages = [
        SystemMessage(content=WRITER_SYSTEM),
        HumanMessage(
            content=WRITER_USER.format(
                topic=state["topic"],
                audience=state["audience"],
                tone=state["tone"],
                outline=state.get("outline", ""),
                revision_notes=revision_notes,
            )
        ),
    ]
    response = llm.invoke(messages)
    return {
        "draft": response.content.strip(),
        "current_step": "write",
        "revision_count": revision_count,
    }
