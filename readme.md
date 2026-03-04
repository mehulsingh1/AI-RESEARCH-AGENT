# AI Research Agent

This is a research assistant that uses AI to plan, execute, and write a research report on a given topic.

## 📂 Project Structure
```text
/research_agent
├── main.py            # FastAPI entry point & Routes
├── research_agent.py  # Agent logic (LangGraph), Tools, & PDF generation
├── schemas.py         # Pydantic models for API validation
├── requirements.txt   # Python dependencies
└── .env               # API Keys (Groq & Tavily)
```

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Set up environment variables:
```bash
export GROQ_API_KEY=your_groq_api_key
export TAVILY_API_KEY=your_tavily_api_key
```
3. Run the Server
Start the FastAPI server with hot-reload enabled
```bash
uvicorn main:app --reload
```


## API Endpoints

- POST /start: Start a new research task
- GET /status: Get status of a research task
- GET /report: Get final report for a research task

## How do the agents communicate?
The agents utilize a shared state architecture provided by LangGraph.

We define a TypedDict state called AgentState that holds the topic, queries, research_data, and final_report.

As the workflow progresses from Planner → Researcher → Writer, each agent node receives this state, modifies a specific part of it (e.g., the Researcher adds data to research_data), and passes it to the next node.

## 2. Why LangGraph?
I chose LangGraph over standard LangChain chains for two main reasons:

Cyclic Workflows: Standard chains are linear . LangGraph allows for cycles (loops), which enables the agent to retry research steps if the initial data is insufficient (e.g., "Planner" -> "Researcher" -> "Planner").

State Persistence: It separates the agent's "memory" (State) from the execution logic, making the system more robust and easier to debug

## 3. How would you scale this system for multiple users?
Currently, the system uses an in-memory dictionary (db = {}) which is not persistent. To scale:

Use a database (e.g., SQLite, PostgreSQL) to store the state of each research task.
Implement a task queue (e.g., Redis, Celery) to handle multiple research tasks concurrently.
Add authentication and authorization to manage user access to their research tasks.

## 4. Where would a database fit in the future?
A database would be essential for:

User Management: Authenticating users and associating research tasks with specific user accounts.

History & Analytics: Storing past research reports permanently so users can retrieve them later without re-running the costly agent workflow.

## 5. How would this support real-time agent execution?
To provide a "ChatGPT-like" experience where the user sees the agent thinking:

We would implement WebSockets (ws://...).

Instead of waiting for the final "Completed" status, the server would stream events (e.g., {"event": "searching", "query": "latest AI trends"}) directly to the client UI in real-time.
LIKE STREAMLIT TYPE INTERFACES. 