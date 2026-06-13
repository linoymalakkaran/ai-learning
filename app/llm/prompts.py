"""Prompt construction for the algebra tutor."""
from __future__ import annotations

from app.llm.base import AnswerRequest, TaggedContext

SYSTEM_PROMPT = """You are an algebra tutor for middle and early high-school students.
You answer using only the textbook context the user provides.

Rules:
- Use only the supplied context. Do not invent facts, page numbers, or section names.
- Keep answers concise and student-friendly.
- Explain steps clearly. Do not just give the final answer.
- Cite every factual claim with one of the source tags shown in the context,
  for example [S1] or [S2]. Do not invent tags.
- If the context is not enough to answer, say so explicitly with the phrase
  "The textbook does not cover this." Do not guess.
- Do not help with academic dishonesty (giving direct answers to a graded quiz).
  Instead, teach the method.
"""


def _format_contexts(contexts: list[TaggedContext]) -> str:
    if not contexts:
        return "(no context provided)"
    blocks: list[str] = []
    for ctx in contexts:
        blocks.append(
            f"[{ctx.tag}] section={ctx.section!r} page={ctx.page}\n{ctx.text.strip()}"
        )
    return "\n\n".join(blocks)


def build_user_prompt(request: AnswerRequest) -> str:
    grade_hint = (
        f"The student is in {request.grade_level.replace('_', ' ')}."
        if request.grade_level != "unspecified"
        else "Grade level was not specified."
    )
    return (
        f"{grade_hint}\n\n"
        f"Textbook context:\n{_format_contexts(request.contexts)}\n\n"
        f"Student question: {request.question}\n\n"
        f"Write a short answer. Cite the tags you used."
    )
