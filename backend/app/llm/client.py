"""Thin Anthropic Claude wrapper with a hard guarantee of graceful degradation.

Design rule (governance): the LLM only ever produces *prose* — narratives, extraction,
citations, the executive brief. It never computes the quantitative outputs. Every call
site passes a deterministic `fallback` string that is returned verbatim when the key is
missing, the SDK is absent, or the API call fails. So the platform is fully functional
offline; the LLM strictly *enhances* output when available.
"""
from __future__ import annotations

import logging

from ..config import get_settings

log = logging.getLogger("energy.llm")

# Some credentials (e.g. a Claude Code client token rather than a raw Anthropic API
# key) return a restriction notice as a normal 200 text response instead of raising.
# We must never let that leak into a brief — detect it and fall back permanently.
_DENIAL_MARKERS = (
    "access denied",
    "restricted to authorized use",
    "official claude code client",
    "unauthorized client",
)


def _looks_like_denial(text: str) -> bool:
    low = text.lower()
    return any(marker in low for marker in _DENIAL_MARKERS)


class LLMClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = None
        self.available = False
        if self.settings.llm_active:
            try:
                import anthropic

                self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
                self.available = True
            except Exception as exc:  # SDK missing / bad key format
                log.warning("LLM unavailable, using deterministic fallback: %s", exc)

    def complete(self, prompt: str, *, fallback: str, system: str = "",
                 max_tokens: int = 900, temperature: float = 0.2) -> str:
        """Return an LLM completion, or `fallback` if the LLM can't be reached."""
        if not self.available or self._client is None:
            return fallback
        try:
            msg = self._client.messages.create(
                model=self.settings.llm_model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system or "You are an energy supply-chain risk analyst. Be concise, factual, and grounded strictly in the provided context.",
                messages=[{"role": "user", "content": prompt}],
            )
            parts = [block.text for block in msg.content if getattr(block, "type", "") == "text"]
            text = "\n".join(parts).strip()
            if not text or _looks_like_denial(text):
                # Credential is not usable for direct API calls — disable permanently
                # so we don't waste further round-trips, and return the safe fallback.
                if _looks_like_denial(text):
                    log.warning("LLM credential restricted (not a raw API key); "
                                "disabling LLM and using deterministic fallbacks.")
                    self.available = False
                return fallback
            return text
        except Exception as exc:
            log.warning("LLM call failed, using fallback: %s", exc)
            return fallback


_instance: LLMClient | None = None


def get_llm() -> LLMClient:
    global _instance
    if _instance is None:
        _instance = LLMClient()
    return _instance
