import os
import operator
from typing import Annotated, List, TypedDict, Literal, Optional, Any
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

# Load environment variables
load_dotenv()

if not os.getenv("GOOGLE_API_KEY"):
    raise ValueError("GOOGLE_API_KEY not found in .env file")

# --- Configuration ---
MAX_ITERATIONS = 3
SCORE_THRESHOLD = 4

# Initialize Gemini 2.0
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    temperature=0.7
)

# --- Data Structures ---

class QualityMetrics(BaseModel):
    """Structured quality metrics for the critique."""
    clarity: int = Field(description="Score from 1-5 for clarity of the text")
    completeness: int = Field(description="Score from 1-5 for completeness of the content")
    accuracy: int = Field(description="Score from 1-5 for factual accuracy")
    explanation: str = Field(description="Constructive feedback explaining the scores")

class AgentState(TypedDict):
    """The state of the reflection agent."""
    task: str
    draft: str
    critique: Optional[str]
    scores: Optional[QualityMetrics]
    iteration_count: int
    # history will accumulate a list of dictionaries (draft + scores)
    history: Annotated[List[dict], operator.add] 
    final_output: str

# --- Nodes ---

def generator_node(state: AgentState) -> dict:
    """Generates the initial draft or refines it based on critique."""
    task = state["task"]
    draft = state.get("draft", "")
    scores = state.get("scores")
    iteration = state["iteration_count"]

    if iteration == 0:
        print(f"\n✍️  Generator: Creating initial draft...")
        prompt = f"""You are an expert writer. 
        Task: {task}
        
        Write a clear, complete, and accurate response. 
        Output ONLY the text response. Do not add preamble."""
        
        response = llm.invoke([HumanMessage(content=prompt)])
        return {"draft": response.content, "iteration_count": iteration + 1}
    
    else:
        print(f"\n✍️  Generator: Refining draft (Iteration {iteration})...")
        prompt = f"""You are an expert editor. Your goal is to improve the draft based on the critique scores.
        
        Original Task: {task}
        Current Draft: {draft}
        
        Critique Scores (Threshold is {SCORE_THRESHOLD}/5):
        - Explanation: {scores.explanation}
        - Clarity: {scores.clarity}/5
        - Completeness: {scores.completeness}/5
        - Accuracy: {scores.accuracy}/5
        
        INSTRUCTIONS:
        1. Rewrite the draft to improve the low scores.
        2. Output ONLY the revised text.
        3. Do NOT provide options.
        4. Do NOT include explanations or meta-commentary like "Here is the revised draft"."""
        
        response = llm.invoke([HumanMessage(content=prompt)])
        return {"draft": response.content, "iteration_count": iteration + 1}

def critic_node(state: AgentState) -> dict:
    """Evaluates the draft and produces structured scores."""
    draft = state["draft"]
    task = state["task"]
    iteration = state["iteration_count"]
    
    print("\n⚖️  Critic: Evaluating draft quality...")
    
    structured_llm = llm.with_structured_output(QualityMetrics)
    
    prompt = f"""Evaluate the following text based on the original task.
    
    Task: {task}
    
    Draft Text:
    {draft}
    
    Score the text from 1 to 5 on Clarity, Completeness, and Accuracy.
    Provide constructive feedback in the explanation field."""
    
    metrics: QualityMetrics = structured_llm.invoke([HumanMessage(content=prompt)])
    
    print(f"    - Clarity: {metrics.clarity}/5")
    print(f"    - Completeness: {metrics.completeness}/5")
    print(f"    - Accuracy: {metrics.accuracy}/5")
    
    # Save this step to history
    step_record = {
        "iteration": iteration,
        "draft": draft,
        "scores": metrics.model_dump()
    }
    
    return {
        "scores": metrics,
        "critique": metrics.explanation,
        "history": [step_record] # operator.add will append this to the list
    }

# --- Conditional Logic ---

def should_continue(state: AgentState) -> Literal["generator", "finalizer"]:
    """Decides whether to refine or finish based on scores."""
    scores = state["scores"]
    iteration = state["iteration_count"]
    
    if iteration >= MAX_ITERATIONS:
        print(f"\n⚠️  Max iterations ({MAX_ITERATIONS}) reached. Stopping.")
        return "finalizer"
    
    if (scores.clarity >= SCORE_THRESHOLD and 
        scores.completeness >= SCORE_THRESHOLD and 
        scores.accuracy >= SCORE_THRESHOLD):
        print("\n✅  Quality threshold met! Approved.")
        return "finalizer"
    
    print("\n🔄  Scores below threshold. Sending back to Generator.")
    return "generator"

def finalizer_node(state: AgentState) -> dict:
    """Finalizes the state."""
    return {"final_output": state["draft"]}

# --- Graph Construction ---

builder = StateGraph(AgentState)

builder.add_node("generator", generator_node)
builder.add_node("critic", critic_node)
builder.add_node("finalizer", finalizer_node)

builder.add_edge(START, "generator")
builder.add_edge("generator", "critic")

builder.add_conditional_edges(
    "critic",
    should_continue,
    {
        "generator": "generator",
        "finalizer": "finalizer"
    }
)

builder.add_edge("finalizer", END)

graph = builder.compile()

# --- Main Execution ---

if __name__ == "__main__":
    user_task = "Write a very short, vague sentence about Python."
    
    print(f"🚀 Starting Adaptive Reflection Agent")
    print(f"🎯 Threshold: All scores must be >= {SCORE_THRESHOLD}")
    print("-" * 50)
    
    initial_state = {
        "task": user_task,
        "iteration_count": 0,
        "draft": "",
        "critique": "",
        "scores": None,
        "history": [],
        "final_output": ""
    }
    
    result = graph.invoke(initial_state)
    
    print("\n" + "=" * 50)
    print("📜 REFINEMENT HISTORY")
    print("=" * 50)
    
    for step in result["history"]:
        iter_num = step['iteration']
        s = step['scores']
        print(f"\n--- Iteration {iter_num} ---")
        print(f"Draft: \"{step['draft']}\"")
        print(f"Scores: Clarity={s['clarity']}, Completeness={s['completeness']}, Accuracy={s['accuracy']}")
        print(f"Feedback: {s['explanation']}")

    print("\n" + "=" * 50)
    print("🏁 FINAL OUTPUT")
    print("=" * 50)
    print(result["final_output"])