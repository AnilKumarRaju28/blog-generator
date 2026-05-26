from langchain_groq import ChatGroq

from src.config import GROQ_API_KEY, GROQ_MODEL


def get_llm(temperature: float = 0.7) -> ChatGroq:
    if not GROQ_API_KEY:
        raise ValueError(
            "GROQ_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return ChatGroq(
        model=GROQ_MODEL,
        api_key=GROQ_API_KEY,
        temperature=temperature,
    )
