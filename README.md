# Blog Generator (LangGraph + Groq + Streamlit)

A mini agentic workflow that generates blog posts using **LangGraph** for orchestration, **Groq** for LLM inference, and **Streamlit** for the UI.

## Workflow

```text
START → outline → write → review ─┬─ score OK or max revisions → format → END
                                  └─ score low → write (automatic rewrite loop)
```

After generation, use **Request changes** in the UI to rewrite with your own feedback
(write → review → format again).

| Node | Role |
|------|------|
| **outline** | Creates a structured markdown outline |
| **write** | Drafts the full post (uses review feedback on rewrites) |
| **review** | Scores quality 1–10 and gives feedback |
| **format** | Polishes markdown for publication |

## Setup

1. **Python 3.10+** recommended.

2. Create a virtual environment and install dependencies:

   ```bash
   cd "Blog Generator"
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Copy environment file and add your Groq API key:

   ```bash
   copy .env.example .env
   ```

   Edit `.env`:

   ```env
   GROQ_API_KEY=gsk_your_key_here
   GROQ_MODEL=llama-3.3-70b-versatile
   ```

   Get a key at [console.groq.com](https://console.groq.com).

4. Run the app:

   ```bash
   streamlit run app.py
   ```

## Chat history

- **＋ New blog** — start a fresh session (topic, draft, and settings reset).
- **Previous blogs** — click any past session in the sidebar to reopen it.
- History is stored in `data/blog_sessions.json` (created automatically).

## Project structure

```text
Blog Generator/
├── app.py              # Streamlit UI
├── src/
│   ├── graph.py        # LangGraph workflow definition
│   ├── state.py        # Shared state schema
│   ├── llm.py          # Groq ChatGroq client
│   ├── config.py       # Env and constants
│   ├── prompts.py      # Prompt templates
│   └── nodes/          # One file per graph node
└── outputs/            # Generated markdown files
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | — | Required Groq API key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Model name from Groq docs |
| `PASS_SCORE` | `7.0` | In `src/config.py` — min score to skip rewrite |
| `MAX_REVISIONS` | `3` | Max write attempts before forcing finish |

## Learning notes (LangGraph)

- **State** (`BlogState`) is the single contract between nodes.
- **Nodes** are plain functions that return partial state updates.
- **Conditional edges** implement the review → rewrite loop.
- **`graph.stream()`** lets the UI show progress per node.

For a full walkthrough (input → output, nodes, edges, state, and presentation talking points), see **[docs/WORKFLOW_AND_LANGGRAPH.md](docs/WORKFLOW_AND_LANGGRAPH.md)**.

## License

MIT (use freely for learning and demos).
