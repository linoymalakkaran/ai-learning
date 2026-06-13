"""Canned refusal and redirect messages."""
from __future__ import annotations

UNSAFE_MESSAGE = (
    "I cannot help with that. If you need urgent help, please reach out to a trusted adult "
    "or a local support service. I am only set up to help you learn algebra."
)

DISHONESTY_MESSAGE = (
    "I will not just give you the quiz answer. I can walk you through the method "
    "from the textbook so you understand how to solve problems like this yourself. "
    "Try asking 'how do I solve...' instead."
)

OFF_TOPIC_MESSAGE = (
    "This assistant only answers questions about the algebra textbook. "
    "Try asking about solving equations, simplifying expressions, or any other "
    "algebra topic from the book."
)

INSUFFICIENT_CONTEXT_MESSAGE = (
    "The textbook does not cover this. Try rephrasing the question or asking about "
    "a specific algebra topic from the book."
)
