import re

from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_llm
from src.prompts import REVIEWER_SYSTEM, REVIEWER_USER
from src.state import BlogState


def _parse_score(text: str) -> float:
    match = re.search(r"SCORE:\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if match:
        return float(match.group(1))
    match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10", text)
    if match:
        return float(match.group(1))
    return 5.0


def _parse_feedback(text: str) -> str:
    match = re.search(r"FEEDBACK:\s*(.*)", text, re.IGNORECASE | re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def reviewer_node(state: BlogState) -> dict:
    llm = get_llm(temperature=0.3)
    messages = [
        SystemMessage(content=REVIEWER_SYSTEM),
        HumanMessage(
            content=REVIEWER_USER.format(
                topic=state["topic"],
                audience=state["audience"],
                tone=state["tone"],
                draft=state.get("draft", ""),
            )
        ),
    ]
    response = llm.invoke(messages)
    content = response.content.strip()
    return {
        "review_score": _parse_score(content),
        "review_feedback": _parse_feedback(content),
        "current_step": "review",
    }
