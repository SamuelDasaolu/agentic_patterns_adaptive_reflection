# Adaptive Reflection Agent with Quality Metrics

This project implements an "Adaptive Reflection" agent using LangGraph and Google's Gemini 2.0 Flash model. Unlike standard reflection agents that rely on text feedback, this agent uses structured numerical scoring to decide whether a draft needs refinement.

## Features
- **Structured Critique:** Uses Pydantic to enforce numerical scoring (1-5) for Clarity, Completeness, and Accuracy.
- **Adaptive Logic:** The agent only loops back for refinement if any score falls below the threshold (4/5).
- **Gemini 2.0 Powered:** Utilizes the `gemini-2.0-flash` model for high-speed generation and evaluation.

## Setup

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt