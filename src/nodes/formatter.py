from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_llm
from src.prompts import FORMATTER_SYSTEM, FORMATTER_USER
from src.state import BlogState


def formatter_node(state: BlogState) -> dict:
    llm = get_llm(temperature=0.3)
    messages = [
        SystemMessage(content=FORMATTER_SYSTEM),
        HumanMessage(content=FORMATTER_USER.format(draft=state.get("draft", ""))),
    ]
    response = llm.invoke(messages)
    return {
        "final_markdown": response.content.strip(),
        "current_step": "finish",
    }
