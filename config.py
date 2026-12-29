"""Central configuration. Values come from environment variables or the local .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# --- Databases ---
PG_DSN = os.getenv("PG_DSN", "postgresql://postgres@127.0.0.1:55432/repair_service")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27055/")
MONGO_DB = os.getenv("MONGO_DB", "repair_service")

# --- LLM (any OpenAI-compatible endpoint; the demo uses NVIDIA NIM) ---
LLM_API_KEY = os.getenv("NVIDIA_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://integrate.api.nvidia.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "45"))
USE_LLM = os.getenv("USE_LLM", "1") != "0" and bool(LLM_API_KEY)

# --- Agent rules ---
COMPANY_NAME = "QuickFix Home Appliances"
AGENT_NAME = "Priya"
MAX_INVALID_INPUTS = 2          # wrong keys / unclear replies before a human handoff
MAX_RINGS = 3                   # rings before a call counts as "no answer"
RETRY_CALL_TIME = "18:00"       # retry time for no-answer calls
RAG_THRESHOLD = float(os.getenv("RAG_THRESHOLD", "0.45"))
RAG_TOP_K = 3

# Daily visit windows. Each technician can take one visit per window.
SLOTS = [
    ("09:00", "11:00"),
    ("11:00", "13:00"),
    ("14:00", "16:00"),
    ("16:00", "18:00"),
]
SLOT_STARTS = [s[0] for s in SLOTS]

# --- Paths ---
DATA_DIR = ROOT / "data"
PROMPTS_DIR = ROOT / "prompts"
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"

# --- LangSmith tracing (enabled when LANGSMITH_API_KEY is set) ---
LANGSMITH_TRACING = os.getenv("LANGSMITH_TRACING", "false").lower() == "true"
LANGSMITH_PROJECT = os.getenv("LANGSMITH_PROJECT", "voice-ai-agent")
