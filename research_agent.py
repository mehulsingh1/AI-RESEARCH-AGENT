import os
import json
import re
import markdown
from io import BytesIO
from typing import TypedDict, List
from xhtml2pdf import pisa
from langgraph.graph import StateGraph, END
from groq import Groq
from tavily import TavilyClient

# AGENT LOGIc

class ResearchAgent:
    def __init__(self, groq_key: str, tavily_key: str):
        self.groq_client = Groq(api_key=groq_key)
        self.tavily_client = TavilyClient(api_key=tavily_key)
        self.model = "llama-3.3-70b-versatile" 

    def _get_llm_response(self, messages):
        completion = self.groq_client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.4
        )
        return completion.choices[0].message.content

    def plan_research(self, topic: str):
        system_prompt = "You are a Research Planner. Return ONLY a JSON array of 3 specific search queries. Example: [\"query1\", \"query2\"]"
        response = self._get_llm_response([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Topic: {topic}"}
        ])
        try:
            clean = response.replace("```json", "").replace("```", "").strip()
            return json.loads(clean)
        except:
            return [f"{topic} news", f"{topic} analysis", f"{topic} facts"]

    def execute_search(self, queries: List[str]):
        context = ""
        print(f"Searching for: {queries}")
        for query in queries:
            try:
                results = self.tavily_client.search(query=query, search_depth="basic")
                for result in results.get('results', [])[:2]: 
                    context += f"\nSOURCE: {result['url']}\nTITLE: {result['title']}\nCONTENT: {result['content']}\n"
            except Exception as e:
                print(f"Error searching {query}: {e}")
        return context

    def write_report(self, topic: str, research_data: str):
        system_prompt = "You are a Senior Researcher. Write a comprehensive report in Markdown. Include a 'References' section table."
        user_prompt = f"Topic: {topic}\n\nRESEARCH DATA:\n{research_data}"
        return self._get_llm_response([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ])

# LANGGRAPH BUILDER

class AgentState(TypedDict):
    topic: str
    queries: List[str]
    research_data: str
    final_report: str
    status: str 

def build_graph(groq_key: str, tavily_key: str):
    agent = ResearchAgent(groq_key, tavily_key)

    def planner_node(state: AgentState):
        queries = agent.plan_research(state['topic'])
        return {"queries": queries, "status": f"📅 Planned: {queries}"}

    def researcher_node(state: AgentState):
        data = agent.execute_search(state['queries'])
        return {"research_data": data, "status": "🔍 Searching Web..."}

    def writer_node(state: AgentState):
        report = agent.write_report(state['topic'], state['research_data'])
        return {"final_report": report, "status": "✍️ Writing Report..."}

    workflow = StateGraph(AgentState)
    workflow.add_node("planner", planner_node)
    workflow.add_node("researcher", researcher_node)
    workflow.add_node("writer", writer_node)

    workflow.set_entry_point("planner")
    workflow.add_edge("planner", "researcher")
    workflow.add_edge("researcher", "writer")
    workflow.add_edge("writer", END)

    return workflow.compile()

   # THIS PART IS FROM AI  3. PDF & TEXT UTILS 

def preprocess_links(text):
    """Finds raw URLs in text and converts them to Markdown links."""
    url_pattern = r'(?<!\]\()(?<!href=")(https?://[^\s\|]+)'
    return re.sub(url_pattern, lambda m: f"[{m.group(1)}]({m.group(1)})", text)

def shorten_urls_in_html(html_content):
    """Truncates long URLs in HTML for cleaner PDF output."""
    def replace_link(match):
        full_tag = match.group(0)
        href = match.group(1)
        text = match.group(2)
        if len(text) > 40 and ("http" in text or "www" in text):
            short_text = text[:37] + "..."
            return f'<a href="{href}">{short_text}</a>'
        return full_tag
    return re.sub(r'<a href="([^"]+)">([^<]+)</a>', replace_link, html_content)

def create_pdf(markdown_content):
    """Generates a PDF from Markdown content."""
    # Convert Markdown -> HTML
    html_text = markdown.markdown(markdown_content, extensions=['tables'])
    html_text = shorten_urls_in_html(html_text)
    
    # Simple PDF CSS
    styled_html = f"""
    <html>
    <head>
        <style>
            @page {{ size: A4; margin: 2cm; }}
            body {{ font-family: Helvetica, Arial, sans-serif; font-size: 10pt; color: #333; }}
            h1 {{ color: #FF4B4B; border-bottom: 2px solid #FF4B4B; }}
            h2 {{ border-bottom: 1px solid #ddd; margin-top: 20px; }}
            table {{ width: 100%; border-collapse: collapse; margin: 10px 0; }}
            th, td {{ border: 1px solid #ccc; padding: 6px; }}
            th {{ background-color: #f2f2f2; }}
            a {{ color: #0066cc; }}
        </style>
    </head>
    <body>
        {html_text}
        <div style="text-align: center; color: #888; font-size: 8pt; margin-top: 20px;">
            Generated by Agentic Research Assistant
        </div>
    </body>
    </html>
    """
    
    pdf_file = BytesIO()
    pisa_status = pisa.CreatePDF(styled_html, dest=pdf_file)
    
    if pisa_status.err:
        return None
    return pdf_file.getvalue()
