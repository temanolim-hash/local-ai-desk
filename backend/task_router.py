"""Lightweight task routing and no-model fast responses for LocalAIDesk."""
from __future__ import annotations

import ast
from dataclasses import dataclass
import operator
import re
from typing import Any


@dataclass(frozen=True)
class TaskRoute:
    """A deterministic execution plan; it never invokes a language model."""

    execution: str
    specialist_id: str
    reason: str
    fast_response: str | None = None
    use_knowledge: bool = False


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _evaluate_arithmetic(node: ast.AST) -> int | float:
    if isinstance(node, ast.Expression):
        return _evaluate_arithmetic(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        if isinstance(node.value, bool):
            raise ValueError("Boolean values are not numeric input.")
        if abs(node.value) > 1_000_000_000_000:
            raise ValueError("Number is too large.")
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate_arithmetic(node.left)
        right = _evaluate_arithmetic(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ZeroDivisionError("Division by zero.")
        result = _BINARY_OPERATORS[type(node.op)](left, right)
        if abs(result) > 1_000_000_000_000:
            raise ValueError("Result is too large.")
        return result
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        return _UNARY_OPERATORS[type(node.op)](_evaluate_arithmetic(node.operand))
    raise ValueError("Unsupported arithmetic expression.")


def _calculator_response(prompt: str) -> str | None:
    candidate = prompt.strip().casefold()
    candidate = re.sub(r"^(?:сколько(?: будет)?|посчитай|вычисли)\s+", "", candidate)
    candidate = candidate.rstrip(" ?!.")

    if not candidate or len(candidate) > 80:
        return None
    candidate = candidate.replace("×", "*").replace("÷", "/").replace(",", ".")
    if not re.fullmatch(r"[0-9\s()+*/.\-]+", candidate):
        return None

    try:
        tree = ast.parse(candidate, mode="eval")
        result = _evaluate_arithmetic(tree)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError):
        return None

    if isinstance(result, float) and not result.is_integer():
        formatted = f"{result:.10g}".replace(".", ",")
    else:
        formatted = str(int(result))
    return f"Результат: **{formatted}**"


def fast_response(prompt: str) -> str | None:
    """Return a deterministic response for tiny requests; otherwise None."""
    text = re.sub(r"\s+", " ", prompt.strip().casefold())
    normalized = text.strip(" \t\r\n.,!?;:")

    greetings = {
        "привет", "здравствуй", "здравствуйте", "доброе утро",
        "добрый день", "добрый вечер", "хай", "hello", "hi",
    }
    thanks = {
        "спасибо", "большое спасибо", "благодарю", "спс",
        "thanks", "thank you",
    }
    farewells = {"пока", "до свидания", "до встречи", "bye"}

    if normalized in greetings:
        return "Привет! Я LocalAIDesk. Чем займёмся?"
    if normalized in thanks:
        return "Пожалуйста! Обращайся."
    if normalized in farewells:
        return "До встречи!"
    if normalized in {"что ты умеешь", "помощь", "что умеешь", "help"}:
        return (
            "Я могу отвечать на вопросы, работать с локальной базой знаний и "
            "прикреплёнными файлами, анализировать информацию, готовить документы "
            "Word и помогать с задачами разработки. Для простых команд использую "
            "быстрый обработчик; для сложных подключаю основную локальную модель."
        )

    return _calculator_response(prompt)


def choose_specialist(prompt: str, *, has_attachments: bool = False) -> str:
    """Choose an internal specialist profile without spending model tokens."""
    text = prompt.casefold()

    writer_terms = (
        "инструкц", "чек-лист", "чеклист", "регламент", "docx",
        "оформи документ", "составь документ", "рабочее письмо",
        "служебная записка", "отчёт", "отчет", "шаблон документа",
    )
    analyst_terms = (
        "проанализ", "сравни", "сопостав", "найди противореч",
        "оцени риски", "разбери подробно", "глубокий анализ",
        "сделай выводы", "сравнительный анализ",
    )

    if any(term in text for term in writer_terms):
        return "writer"
    if any(term in text for term in analyst_terms):
        return "analyst"
    if has_attachments and any(word in text for word in ("сравни", "проанализ", "проверь")):
        return "analyst"
    return "consultant"


_KNOWLEDGE_REQUEST_MARKERS = (
    "в базе знаний", "по базе знаний", "найди в базе", "поищи в базе",
    "в загруженных документах", "по загруженным документам",
    "по документам компании", "по нашей документации",
    "согласно нашему регламенту", "по нашему регламенту",
    "по внутреннему регламенту", "наша инструкция", "наш регламент",
    "внутренний процесс", "внутренние правила", "как у нас",
    "у нас в компании",
)
_DOMAIN_KNOWLEDGE_MARKERS = (
    "честный знак", "гис мт", "gtin", "упд", "эдо", "уцэп",
    "data matrix", "маркировк", "суз",
)


def should_use_knowledge(prompt: str) -> bool:
    """Enable RAG only for positive requests about internal facts or documents."""
    text = " ".join(prompt.casefold().split())
    negative_phrases = (
        "не упоминай", "не упоминать", "не добавляй", "не добавлять",
        "не включай", "не включать", "не используй", "не использовать",
        "не пиши", "не писать", "не затрагивай", "не затрагивать",
        "не рассматривай", "не рассматривать", "не ищи", "не искать",
        "не пользуйся", "не пользоваться", "без упоминания",
        "без рассмотрения", "без обсуждения",
    )
    for phrase in negative_phrases:
        while phrase in text:
            start = text.find(phrase)
            boundaries = [
                position
                for punctuation in ".!?;"
                if (position := text.find(punctuation, start)) >= 0
            ]
            end = min(boundaries) if boundaries else len(text)
            text = text[:start] + " " + text[end + 1:]
    text = " ".join(text.split())
    return (
        any(marker in text for marker in _KNOWLEDGE_REQUEST_MARKERS)
        or any(marker in text for marker in _DOMAIN_KNOWLEDGE_MARKERS)
    )



def route_task(
    prompt: str,
    *,
    history: list[dict[str, Any]] | None = None,
    attachments: list[dict[str, Any]] | None = None,
) -> TaskRoute:
    """Plan a task without calling the primary model."""
    history = history or []
    attachments = attachments or []
    # Exact stateless intents (greetings, thanks, help and arithmetic) remain
    # context-independent even inside an existing conversation. Attachments,
    # however, always require the primary model so they are not silently ignored.
    if not attachments:
        reply = fast_response(prompt)
        if reply is not None:
            return TaskRoute(
                execution="fast",
                specialist_id="fast",
                reason="deterministic_small_request",
                fast_response=reply,
            )

    specialist = choose_specialist(prompt, has_attachments=bool(attachments))
    return TaskRoute(
        execution="primary",
        specialist_id=specialist,
        reason="requires_language_model",
        use_knowledge=should_use_knowledge(prompt),
    )
