"""Deterministic decision engines (plan.md §1, §3, §4, §5).

These are pure functions over seed/domain data — no I/O, no randomness — so every
number is auditable and unit-testable. The LLM/agents layer wraps prose around these
outputs but never alters the quantitative results (governance requirement).
"""
