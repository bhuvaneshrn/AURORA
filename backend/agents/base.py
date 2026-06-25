"""
Base Agent Configuration
------------------------
Shared ADK setup used by all AURORA agents.
"""

import os
from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm


def get_model():
    """
    Returns the LLM model for agents.
    Uses Gemini 2.0 Flash via Google ADK (free tier available).
    Falls back to a lightweight model if key not set.
    """
    api_key = os.getenv("GOOGLE_API_KEY", "")
    if api_key:
        return "gemini-2.0-flash"
    # Fallback: still works but will use ADK's default
    return "gemini-2.0-flash"


# Shared model string
MODEL = get_model()

# Agent execution config
AGENT_CONFIG = {
    "model": MODEL,
}
