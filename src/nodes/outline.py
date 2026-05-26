from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_llm
from src.prompts import OUTLINE_SYSTEM, OUTLINE_USER
from src.state import BlogState


def outline_node(state: BlogState) -> dict:
    llm = get_llm(temperature=0.5)
    messages = [
        SystemMessage(content=OUTLINE_SYSTEM),
        HumanMessage(
            content=OUTLINE_USER.format(
                topic=state["topic"],
                audience=state["audience"],
                tone=state["tone"],
            )
        ),
    ]
    response = llm.invoke(messages)
    return {
        "outline": response.content.strip(),
        "current_step": "outline",
    }
