"""RAG / Evidence Layer (plan.md §6).

Real retrieval over a document corpus using a TF-IDF vector index (scikit-learn), then
optional LLM grounding that summarises the retrieved passages with citations. If the
LLM is unavailable, a deterministic extractive summary is returned instead — so every
answer is always grounded and cited, never fabricated.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..llm import get_llm

CORPUS_DIR = Path(__file__).resolve().parent.parent / "data" / "corpus"


@dataclass
class Citation:
    doc: str
    score: float
    excerpt: str


@dataclass
class GroundedAnswer:
    query: str
    answer: str
    grounded_by: str          # "llm" | "extractive"
    citations: list[Citation]

    def to_dict(self) -> dict:
        return {
            "query": self.query,
            "answer": self.answer,
            "grounded_by": self.grounded_by,
            "citations": [c.__dict__ for c in self.citations],
        }


class RagIndex:
    def __init__(self, corpus_dir: Path = CORPUS_DIR) -> None:
        self.corpus_dir = corpus_dir
        self.doc_names: list[str] = []
        self.doc_texts: list[str] = []
        self._vectorizer: TfidfVectorizer | None = None
        self._matrix = None
        self._load()

    def _load(self) -> None:
        docs = sorted(self.corpus_dir.glob("*.md"))
        self.doc_names = [d.stem for d in docs]
        self.doc_texts = [d.read_text(encoding="utf-8") for d in docs]
        if self.doc_texts:
            self._vectorizer = TfidfVectorizer(stop_words="english")
            self._matrix = self._vectorizer.fit_transform(self.doc_texts)

    def retrieve(self, query: str, k: int = 3) -> list[Citation]:
        if not self.doc_texts or self._vectorizer is None:
            return []
        qv = self._vectorizer.transform([query])
        sims = cosine_similarity(qv, self._matrix)[0]
        ranked = sorted(enumerate(sims), key=lambda t: t[1], reverse=True)[:k]
        out = []
        for idx, score in ranked:
            if score <= 0:
                continue
            excerpt = self._best_excerpt(self.doc_texts[idx], query)
            out.append(Citation(doc=self.doc_names[idx], score=round(float(score), 3), excerpt=excerpt))
        return out

    @staticmethod
    def _best_excerpt(text: str, query: str, window: int = 2) -> str:
        """Return the most query-relevant few sentences from a document."""
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip() and not p.startswith("#")]
        if not paragraphs:
            return text[:280]
        terms = {t.lower() for t in query.split() if len(t) > 3}
        best = max(paragraphs, key=lambda p: sum(p.lower().count(t) for t in terms))
        return best[:400]

    def answer(self, query: str, k: int = 3) -> GroundedAnswer:
        citations = self.retrieve(query, k)
        if not citations:
            return GroundedAnswer(query, "No supporting evidence found in the corpus.",
                                  "extractive", [])

        context = "\n\n".join(f"[{c.doc}] {c.excerpt}" for c in citations)
        fallback = self._extractive_summary(citations)
        prompt = (
            f"Question: {query}\n\n"
            f"Use ONLY the sources below. Answer in 2-4 sentences and cite sources "
            f"inline as [source_name]. Do not add facts beyond the sources.\n\n{context}"
        )
        llm = get_llm()
        text = llm.complete(prompt, fallback=fallback, max_tokens=400)
        grounded_by = "llm" if (llm.available and text != fallback) else "extractive"
        return GroundedAnswer(query, text, grounded_by, citations)

    @staticmethod
    def _extractive_summary(citations: list[Citation]) -> str:
        lead = citations[0]
        cites = ", ".join(f"[{c.doc}]" for c in citations)
        return f"{lead.excerpt} (Sources: {cites})"


_index: RagIndex | None = None


def get_index() -> RagIndex:
    global _index
    if _index is None:
        _index = RagIndex()
    return _index
