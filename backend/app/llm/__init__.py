"""LLM integration package (Anthropic Claude, with deterministic fallback)."""
from .client import LLMClient, get_llm

__all__ = ["LLMClient", "get_llm"]
