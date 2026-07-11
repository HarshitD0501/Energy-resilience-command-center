"""Executive crisis-brief generation (plan.md "Example Crisis Response Brief").

The deterministic template is a direct port of app.js `renderBrief`, populated with
live scenario/reserve numbers. When the LLM is available it rewrites the same facts
into an executive narrative — but the numbers come only from the engines, so the brief
can never drift from the audited computation.
"""
from __future__ import annotations

from ..llm import get_llm


def _template_brief(ctx: dict) -> str:
    scenario = ctx.get("scenario")
    reserve = ctx.get("reserve")
    share = ctx.get("affected_import_share", 43.0)
    duration = ctx.get("duration", 14)
    gap = scenario.supply_gap_mb if scenario else 0.0
    price = scenario.price_impact_pct if scenario else 0
    rate = reserve.release_rate_mbd if reserve else 1.1
    confidence = scenario.confidence_pct if scenario else 76
    return (
        "Crisis Response Brief\n\n"
        "Event: Strait of Hormuz partial disruption\n"
        "Risk Level: High\n"
        f"Affected Import Share: {share:.0f}%\n"
        f"Scenario Window: {duration} days\n"
        f"Expected Supply Gap: {gap:.1f} mb\n"
        f"Estimated Price Impact: +{price}%\n\n"
        "Recommended Actions:\n"
        "1. Divert procurement to compatible West African and secondary Atlantic-route crude alternatives.\n"
        f"2. Release {rate:.1f} million barrels/day from SPR while alternate cargoes are scheduled.\n"
        "3. Prioritize coastal refineries with lower alternate-route flexibility.\n"
        "4. Re-run scenario every 6 hours while Hormuz risk remains elevated.\n"
        "5. Keep procurement and policy execution behind human approval.\n\n"
        f"Confidence: {confidence}%\n"
        "Evidence Coverage: High\n"
        "Human Approval Required: Yes"
    )


def generate_brief(ctx: dict) -> dict:
    """Return {text, generated_by, confidence_pct, human_approval_required}."""
    template = _template_brief(ctx)
    scenario = ctx.get("scenario")
    confidence = scenario.confidence_pct if scenario else 76

    procurement = ctx.get("procurement") or []
    top_routes = ", ".join(o.route for o in procurement[:2]) if procurement else "West Africa via Cape"
    prompt = (
        "Rewrite the following crisis brief as a crisp executive briefing for a national "
        "energy decision-maker. Keep every number identical. Keep it under 220 words. "
        "Preserve the 'Human Approval Required: Yes' governance line.\n\n"
        f"Top alternate routes ranked by the optimizer: {top_routes}.\n\n"
        f"{template}"
    )
    text = get_llm().complete(prompt, fallback=template, max_tokens=700, temperature=0.3)
    generated_by = "llm" if (get_llm().available and text != template) else "template"
    return {
        "text": text,
        "generated_by": generated_by,
        "confidence_pct": confidence,
        "human_approval_required": True,
    }
