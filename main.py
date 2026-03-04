import uuid
import os
import traceback
from fastapi import FastAPI, BackgroundTasks, HTTPException, Response
from dotenv import load_dotenv
from schemas import ResearchRequest, TaskStatus
from research_agent import build_graph, create_pdf, preprocess_links

load_dotenv()

app = FastAPI(title="Agentic Research API")
db = {}

def run_research_task(task_id: str, topic: str):
    """This function runs the actual AI agent in the background."""
    print(f"\n--- [DEBUG] Starting Worker for Task ID: {task_id} ---")
    print(f"--- [DEBUG] Topic: {topic} ---")

    try:
        db[task_id]["status"] = "running"
        
        groq_key = os.getenv("GROQ_API_KEY")
        tavily_key = os.getenv("TAVILY_API_KEY")
        
        if not groq_key or not tavily_key:
            print("--- [ERROR] API Keys missing in .env file! ---")
            raise ValueError("Missing API Keys")

        
        print("--- [DEBUG] Building LangGraph... ---")
        graph = build_graph(groq_key, tavily_key)
        
        initial_state = {
            "topic": topic, 
            "queries": [], 
            "research_data": "", 
            "final_report": "", 
            "status": "Starting..."
        }
        
        print("--- [DEBUG] Invoking Agent Workflow... (Please wait 30-60s) ---")
        result = graph.invoke(initial_state)
        print("--- [DEBUG] Agent execution finished. Processing results... ---")
        
        
        final_content = result.get("final_report", "")
        if not final_content:
            print("--- [WARNING] The final report came back empty. Check LLM response. ---")
        
        db[task_id]["content"] = final_content
        db[task_id]["status"] = "completed"
        
        print(f"--- [SUCCESS] Task {task_id} marked as COMPLETED. ---")
        
    except Exception as e:
        print(f"--- [ERROR] Task Failed: {e} ---")
        traceback.print_exc() 
        db[task_id]["status"] = "failed"
        db[task_id]["content"] = str(e)

@app.post("/research", status_code=201)
async def create_task(request: ResearchRequest):
    task_id = str(uuid.uuid4())
    db[task_id] = {
        "task_id": task_id,
        "topic": request.topic,
        "status": "created",
        "content": None
    }
    print(f"--- [API] New Task Created: {task_id} ---")
    return {"task_id": task_id, "status": "created"}


@app.post("/research/{task_id}/run")
async def run_task(task_id: str, background_tasks: BackgroundTasks):
    if task_id not in db:
        raise HTTPException(status_code=404, detail="Task not found")
    
 
    background_tasks.add_task(run_research_task, task_id, db[task_id]["topic"])
    print(f"--- [API] Task {task_id} queued for background execution ---")
    
    return {"task_id": task_id, "status": "running"}


@app.get("/research/{task_id}", response_model=TaskStatus)
async def get_task(task_id: str):
    if task_id not in db:
        raise HTTPException(status_code=404, detail="Task not found")
    return db[task_id]


@app.get("/research/{task_id}/pdf")
async def get_pdf(task_id: str):
 
    if task_id not in db:
        raise HTTPException(status_code=404, detail="Task not found")
    if db[task_id]["status"] != "completed":
        raise HTTPException(status_code=400, detail="Report not ready yet")
    
    
    report_md = db[task_id]["content"]
    
    
    try:
        processed_md = preprocess_links(report_md)
        pdf_bytes = create_pdf(processed_md)
        
        if not pdf_bytes:
            raise HTTPException(status_code=500, detail="PDF Generation Failed")
            
      
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=research_{task_id}.pdf"}
        )
    except NameError:
        raise HTTPException(status_code=501, detail="PDF functions not found in research_agent.py")
    except Exception as e:
        print(f"--- [ERROR] PDF Gen Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))