# Blog Generator — Workflow & LangGraph Guide

This document explains how the **Blog Generator** mini-project works from user input to final markdown file, with emphasis on **LangGraph** concepts: **state**, **nodes**, and **edges**. Use it when walking a colleague through the codebase or presenting the architecture.

---

## Table of contents

1. [What the app does](#1-what-the-app-does)
2. [Tech stack](#2-tech-stack)
3. [Project layout](#3-project-layout)
4. [LangGraph fundamentals (in this project)](#4-langgraph-fundamentals-in-this-project)
5. [Shared state: `BlogState`](#5-shared-state-blogstate)
6. [Nodes: what each step does](#6-nodes-what-each-step-does)
7. [Edges: how execution flows](#7-edges-how-execution-flows)
8. [Two graphs: full generation vs manual rewrite](#8-two-graphs-full-generation-vs-manual-rewrite)
9. [End-to-end: input → output](#9-end-to-end-input--output)
10. [How the UI runs the graph](#10-how-the-ui-runs-the-graph)
11. [Prompts and LLM layer](#11-prompts-and-llm-layer)
12. [Session history (outside LangGraph)](#12-session-history-outside-langgraph)
13. [Configuration knobs](#13-configuration-knobs)
14. [Example run (step by step)](#14-example-run-step-by-step)
15. [Talking points for your presentation](#15-talking-points-for-your-presentation)

---

## 1. What the app does

The user provides:

- **Topic** — what the blog is about  
- **Audience** — who will read it  
- **Tone** — e.g. professional, conversational  

The system then runs an **agentic pipeline**:

1. Plan an outline  
2. Write a full draft  
3. Have an AI “editor” score and critique the draft  
4. **Automatically rewrite** if the score is too low (up to a limit)  
5. **Format** the accepted draft into publication-ready markdown  

The result is shown in Streamlit, saved under `outputs/`, and can be **manually rewritten** with user feedback via a second, shorter graph.

---

## 2. Tech stack

| Layer | Technology | Role |
|--------|------------|------|
| UI | **Streamlit** (`app.py`) | Forms, progress, history sidebar |
| Orchestration | **LangGraph** (`src/graph.py`) | State machine: nodes + edges |
| LLM calls | **LangChain** + **Groq** (`src/llm.py`) | `ChatGroq` with prompts |
| Persistence | JSON file (`data/blog_sessions.json`) | Chat/session history |
| Output files | `outputs/*.md` | Final blog markdown on disk |

LangGraph does **not** call Groq directly. Each **node** is a Python function that builds LangChain messages, calls `get_llm()`, and returns a **partial state update**.

---

## 3. Project layout

```text
Blog Generator/
├── app.py                 # Streamlit: forms, stream graph, display results
├── docs/
│   └── WORKFLOW_AND_LANGGRAPH.md   # This file
├── src/
│   ├── graph.py           # StateGraph definition, conditional routing
│   ├── state.py           # BlogState TypedDict
│   ├── config.py          # API keys, PASS_SCORE, MAX_REVISIONS
│   ├── llm.py             # Groq client factory
│   ├── prompts.py         # System/user prompt templates
│   ├── history.py         # Session CRUD (JSON)
│   └── nodes/
│       ├── outline.py     # outline_node
│       ├── writer.py      # writer_node
│       ├── reviewer.py    # reviewer_node
│       └── formatter.py   # formatter_node
├── data/
│   └── blog_sessions.json # Saved sessions
└── outputs/               # Generated .md files
```

---

## 4. LangGraph fundamentals (in this project)

LangGraph models your workflow as a **directed graph** where:

- **State** — one shared object passed through the run  
- **Nodes** — units of work that **read** state and **return updates**  
- **Edges** — rules for which node runs next  
- **Compile** — turns the graph definition into a runnable app  
- **Stream** — run the graph and emit events after each node (used for UI progress)

### 4.1 StateGraph

In `src/graph.py`:

```python
workflow = StateGraph(BlogState)
```

`StateGraph` is LangGraph’s builder for graphs whose state is a **TypedDict** (`BlogState`). Every node receives the **current merged state** and returns a **dictionary of fields to update**.

LangGraph **merges** each node’s return value into the existing state (shallow merge on keys). Nodes do not need to return the full state—only what changed.

### 4.2 Nodes

Nodes are registered by name:

```python
workflow.add_node("outline", outline_node)
workflow.add_node("write", writer_node)
# ...
```

A node function signature:

```python
def outline_node(state: BlogState) -> dict:
    # ... call LLM ...
    return {"outline": "...", "current_step": "outline"}
```

Important properties:

- **Pure contract**: input `state`, output `dict` of updates  
- **No side effects required** in the graph itself (file save happens in `app.py` after the graph finishes)  
- **Same node can run multiple times** (e.g. `write` in a rewrite loop)

### 4.3 Edges

**Normal (fixed) edges** — always go to the same next node:

```python
workflow.add_edge(START, "outline")
workflow.add_edge("outline", "write")
workflow.add_edge("write", "review")
workflow.add_edge("format", END)
```

- `START` — LangGraph entry (virtual node)  
- `END` — terminal node; run completes  

**Conditional edges** — next node depends on **state** via a routing function:

```python
workflow.add_conditional_edges(
    "review",
    should_rewrite,
    {"rewrite": "write", "finish": "format"},
)
```

After `review` runs, LangGraph calls `should_rewrite(state)`. It must return a **key** that maps to the next node:

| Return value | Next node |
|--------------|-----------|
| `"rewrite"`  | `write`   |
| `"finish"`   | `format`  |

This is how the **automatic quality loop** is implemented without hard-coding loops in Python.

### 4.4 Compile and invoke

```python
blog_graph = workflow.compile()
```

`compile()` produces a runnable graph object. The app uses:

```python
for event in blog_graph.stream(initial_state, stream_mode="updates"):
    ...
```

- **`stream`** — yields one event per node completion (good for progress bars)  
- **`stream_mode="updates"`** — each event is `{node_name: {partial state update}}`  

You could also use `blog_graph.invoke(initial_state)` for a single final state with no streaming.

### 4.5 Mental model diagram

```mermaid
flowchart LR
    subgraph LangGraph
        S[(BlogState)]
        N[Node function]
        S --> N
        N -->|partial dict| S
    end
    E[Edges] -->|pick next node| N
```

Each step: **read state → node runs → merge updates → edge chooses next node**.

---

## 5. Shared state: `BlogState`

Defined in `src/state.py` as a `TypedDict` with `total=False` (all keys optional for typing flexibility).

| Field | Set by | Purpose |
|-------|--------|---------|
| `topic` | User / `app.py` initial state | Blog subject |
| `audience` | User / initial state | Target readers |
| `tone` | User / initial state | Writing style |
| `outline` | `outline_node` | Markdown outline from planner |
| `draft` | `writer_node` | Full post body (updated on each write) |
| `review_feedback` | `reviewer_node` | Editor bullets for rewrites |
| `user_feedback` | User via “Request changes” | Manual rewrite instructions |
| `review_score` | `reviewer_node` | Float 1–10 (parsed from LLM text) |
| `revision_count` | `writer_node` | How many times `write` has run |
| `final_markdown` | `formatter_node` | Polished output |
| `current_step` | All nodes | UI label (`outline`, `write`, `review`, `finish`) |

### How state evolves (typical first run)

```text
Initial (app.py):
  topic, audience, tone, revision_count=0, user_feedback=""

After outline:
  + outline, current_step="outline"

After write (1st time):
  + draft, revision_count=1, current_step="write"

After review:
  + review_score, review_feedback, current_step="review"

If rewrite loop:
  write again → draft updated, revision_count=2
  review again → new score/feedback
  ... until finish branch ...

After format:
  + final_markdown, current_step="finish"
```

The **rewrite loop** reuses the same keys: `draft`, `review_score`, `review_feedback`, `revision_count`. The writer reads `review_feedback` on automatic rewrites and `user_feedback` on manual rewrites.

---

## 6. Nodes: what each step does

### 6.1 `outline_node` (`src/nodes/outline.py`)

| | |
|--|--|
| **Input from state** | `topic`, `audience`, `tone` |
| **LLM temperature** | 0.5 (more structured planning) |
| **Output** | `outline`, `current_step="outline"` |

Calls Groq with `OUTLINE_SYSTEM` / `OUTLINE_USER` from `src/prompts.py`. Asks for H1 title, 4–6 H2 sections with bullets, conclusion section—all markdown.

### 6.2 `writer_node` (`src/nodes/writer.py`)

| | |
|--|--|
| **Input from state** | `topic`, `audience`, `tone`, `outline`, optional `review_feedback` or `user_feedback` |
| **LLM temperature** | 0.7 (more creative prose) |
| **Output** | `draft`, `revision_count` (incremented), `current_step="write"` |

**Revision logic:**

1. If `user_feedback` is set → inject `USER_REVISION_NOTES` (manual rewrite from UI).  
2. Else if `revision_count > 1` and `review_feedback` exists → inject `WRITER_REVISION_NOTES` (automatic rewrite after low score).  
3. Else → first draft from outline only.

`revision_count` is incremented **every time** this node runs, including the first write. That count is used by `should_rewrite` to cap automatic loops.

### 6.3 `reviewer_node` (`src/nodes/reviewer.py`)

| | |
|--|--|
| **Input from state** | `topic`, `audience`, `tone`, `draft` |
| **LLM temperature** | 0.3 (consistent scoring) |
| **Output** | `review_score`, `review_feedback`, `current_step="review"` |

The LLM must respond in a fixed format:

```text
SCORE: <number 1-10>
FEEDBACK:
<bullet points>
```

`_parse_score` and `_parse_feedback` use regex on the raw response. If parsing fails, score defaults to **5.0** (likely triggers a rewrite).

### 6.4 `formatter_node` (`src/nodes/formatter.py`)

| | |
|--|--|
| **Input from state** | `draft` |
| **LLM temperature** | 0.3 |
| **Output** | `final_markdown`, `current_step="finish"` |

Polishes markdown, consistent headings, optional HTML comment meta description. Does **not** re-plan or re-score; it only beautifies the accepted draft.

---

## 7. Edges: how execution flows

### 7.1 Main graph (`blog_graph`)

```mermaid
flowchart TD
    START([START]) --> outline[outline]
    outline --> write[write]
    write --> review[review]
    review -->|should_rewrite| decision{score / revisions?}
    decision -->|rewrite| write
    decision -->|finish| format[format]
    format --> END([END])
```

Edge list in code:

| From | To | Type |
|------|-----|------|
| `START` | `outline` | fixed |
| `outline` | `write` | fixed |
| `write` | `review` | fixed |
| `review` | `write` or `format` | **conditional** (`should_rewrite`) |
| `format` | `END` | fixed |

### 7.2 Routing function: `should_rewrite`

```python
def should_rewrite(state: BlogState) -> Literal["rewrite", "finish"]:
    score = state.get("review_score", 0.0)
    revisions = state.get("revision_count", 0)

    if score >= PASS_SCORE:      # default 7.0
        return "finish"
    if revisions >= MAX_REVISIONS:  # default 3
        return "finish"
    return "rewrite"
```

| Condition | Route | Meaning |
|-----------|--------|---------|
| `review_score >= 7` | `finish` → `format` | Good enough |
| `revision_count >= 3` | `finish` → `format` | Stop looping even if score low |
| Otherwise | `rewrite` → `write` | Try again with `review_feedback` |

So the loop is: **write → review → (maybe write again) → … → format**.

Maximum **write** attempts in one full run: **3** (then forced to format with whatever draft you have).

### 7.3 Rewrite graph (`rewrite_graph`)

Used when the user clicks **Request changes** with notes. Skips outline (outline is kept from the previous run).

```mermaid
flowchart TD
    START([START]) --> write[write]
    write --> review[review]
    review -->|should_rewrite| decision{score / revisions?}
    decision -->|rewrite| write
    decision -->|finish| format[format]
    format --> END([END])
```

Same conditional logic; starts at `write` with existing `outline` + new `user_feedback`.

---

## 8. Two graphs: full generation vs manual rewrite

| | `blog_graph` | `rewrite_graph` |
|--|--------------|-----------------|
| **Built in** | `build_graph()` | `build_rewrite_graph()` |
| **Nodes** | outline, write, review, format | write, review, format |
| **Entry** | `START → outline` | `START → write` |
| **Use case** | First-time “Generate blog” | “Request changes” with user text |
| **Imported in** | `app.run_workflow()` | `app.run_manual_rewrite()` |

Both share the same `BlogState`, node functions, and `should_rewrite` router.

---

## 9. End-to-end: input → output

### Path A — New blog (full graph)

```text
┌─────────────────────────────────────────────────────────────────┐
│ 1. USER (Streamlit form)                                        │
│    topic, audience, tone → "Generate blog"                      │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ 2. app.run_workflow() builds initial_state                      │
│    { topic, audience, tone, revision_count: 0, user_feedback } │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ 3. blog_graph.stream(initial_state)                             │
│    LangGraph executes nodes per edges                           │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ 4. Merged result dict in app (outline, draft, score, final…)    │
│    st.session_state.result = result                             │
└────────────────────────────┬────────────────────────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│ 5. display_result()                                             │
│    • Show final_markdown (or draft fallback)                    │
│    • save_markdown() → outputs/<slug>-<timestamp>.md            │
│    • persist session → data/blog_sessions.json                  │
│    • Download button, expanders for outline/draft/review        │
└─────────────────────────────────────────────────────────────────┘
```

### Path B — Manual rewrite

```text
User enters feedback → "Rewrite"
  → run_manual_rewrite(feedback)
  → base = previous result + user_feedback, clear final_markdown
  → rewrite_graph.stream(base)
  → updated result saved and page reruns
```

After manual rewrite, `user_feedback` is cleared in the returned result so it does not keep re-applying the same notes.

---

## 10. How the UI runs the graph

Relevant code: `app.py` → `run_workflow()` and `run_manual_rewrite()`.

### Initial state (generation)

```python
initial_state = {
    "topic": topic,
    "audience": audience,
    "tone": tone,
    "revision_count": 0,
    "user_feedback": "",
}
```

### Streaming loop

```python
for event in blog_graph.stream(initial_state, stream_mode="updates"):
    for node_name, update in event.items():
        result.update(update)
        # progress bar + status from update["current_step"]
        # preview outline / draft / final_markdown when present
```

Each `event` looks like:

```python
{"outline": {"outline": "...", "current_step": "outline"}}
{"write": {"draft": "...", "revision_count": 1, "current_step": "write"}}
{"review": {"review_score": 6.5, "review_feedback": "...", "current_step": "review"}}
# possibly another write + review pair
{"format": {"final_markdown": "...", "current_step": "finish"}}
```

The UI maps `current_step` to human labels via `STEP_LABELS`. If `review_score < PASS_SCORE`, it shows a warning that an auto-rewrite is coming.

**LangGraph is only invoked inside these two functions**; the rest of `app.py` is Streamlit UX and JSON session storage.

---

## 11. Prompts and LLM layer

### `src/llm.py`

- `get_llm(temperature)` → `ChatGroq` using `GROQ_API_KEY` and `GROQ_MODEL` from `.env` / `config.py`.  
- Raises if API key missing (app shows error before generation).

### `src/prompts.py`

Centralizes all system/user templates. Nodes only `.format()` placeholders—keeps graph code thin and prompts easy to tune.

### Temperature strategy

| Node | Temperature | Why |
|------|-------------|-----|
| Outline | 0.5 | Stable structure |
| Writer | 0.7 | Engaging prose |
| Reviewer | 0.3 | Consistent scores |
| Formatter | 0.3 | Light-touch edits |

---

## 12. Session history (outside LangGraph)

`src/history.py` stores sessions in `data/blog_sessions.json`:

- Each session: `id`, `title`, `topic`, `audience`, `tone`, `result` (full graph output dict), `saved_path`, timestamps.  
- **＋ New blog** creates a new session; sidebar loads past sessions with a saved `result`.  
- This is **application state**, not LangGraph checkpointing. The graph itself is **stateless between runs**—each `stream()` starts from the dict you pass in.

LangGraph also supports **checkpointers** for durable graph state; this project does not use them, by design (simpler learning demo).

---

## 13. Configuration knobs

In `src/config.py`:

| Constant | Default | Effect |
|----------|---------|--------|
| `PASS_SCORE` | `7.0` | Minimum review score to skip rewrite loop |
| `MAX_REVISIONS` | `3` | Max `write` runs before forcing `format` |
| `GROQ_MODEL` | env or `llama-3.3-70b-versatile` | Model ID |
| `OUTPUTS_DIR` | `outputs/` | Where `.md` files are written |

Change `PASS_SCORE` / `MAX_REVISIONS` to make the editor stricter or looser without editing graph topology.

---

## 14. Example run (step by step)

**User input:**  
Topic: “How AI affects the environment”, Audience: “students”, Tone: “educational”

| Step | Node | State after merge (highlights) |
|------|------|--------------------------------|
| 1 | `outline` | `outline` = markdown plan with H1/H2 |
| 2 | `write` | `draft` = ~800–1200 words, `revision_count=1` |
| 3 | `review` | `review_score=6.0`, `review_feedback` = bullets |
| 4 | Router | `6 < 7` and `revision_count < 3` → **rewrite** |
| 5 | `write` | `draft` revised using feedback, `revision_count=2` |
| 6 | `review` | `review_score=7.5` |
| 7 | Router | `7.5 >= 7` → **finish** |
| 8 | `format` | `final_markdown` = polished post |
| 9 | `app.py` | Save file, show metrics, download |

If the score never reached 7 but `revision_count` hit 3 after step 5–6, step 7 would still go to **finish** and format the last draft.

---

## 15. Talking points for your presentation

1. **Why LangGraph?**  
   The pipeline is naturally a **state machine** with a **conditional loop** (review → maybe write again). LangGraph makes that explicit in `graph.py` instead of nested `while` loops in the UI.

2. **Separation of concerns**  
   - **Graph** = orchestration only  
   - **Nodes** = one LLM responsibility each  
   - **Prompts** = copy and instructions  
   - **app.py** = I/O, streaming UX, file save  

3. **State is the API between nodes**  
   Adding a new field (e.g. `keywords`) means: extend `BlogState`, set it in a node, read it in a downstream node—no need to change function signatures across the codebase if you pass via state.

4. **Conditional edges = business rules**  
   `should_rewrite` encodes “quality gate + safety cap” in one place. Easy to explain to non-coders: “If score is good or we tried three times, publish; else rewrite.”

5. **Two graphs, one pattern**  
   Manual rewrite reuses the same write/review/format loop without redoing outline—same nodes, different entry edge.

6. **Streaming for UX**  
   `stream_mode="updates"` maps 1:1 to progress steps your colleague sees in the UI.

7. **What this demo does *not* include (optional extensions)**  
   - Human-in-the-loop **interrupt** inside the graph  
   - Parallel nodes (e.g. SEO + fact-check at once)  
   - LangGraph **checkpointing** / resume  
   - Tool-calling agents (search, RAG)  

---

## Quick reference — graph definition

```python
# src/graph.py (conceptual)

workflow = StateGraph(BlogState)
workflow.add_node("outline", outline_node)
workflow.add_node("write", writer_node)
workflow.add_node("review", reviewer_node)
workflow.add_node("format", formatter_node)

workflow.add_edge(START, "outline")
workflow.add_edge("outline", "write")
workflow.add_edge("write", "review")
workflow.add_conditional_edges("review", should_rewrite, {
    "rewrite": "write",
    "finish": "format",
})
workflow.add_edge("format", END)

blog_graph = workflow.compile()
```

---

## Related files to open while explaining

| Concept | File |
|---------|------|
| State schema | `src/state.py` |
| Graph + edges | `src/graph.py` |
| Node implementations | `src/nodes/*.py` |
| Prompts | `src/prompts.py` |
| UI entry + streaming | `app.py` (`run_workflow`, `run_manual_rewrite`) |

For setup and run instructions, see the root [README.md](../README.md).
