from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path
from typing import Protocol

from docx import Document


ROOT_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
GENERATED_DIR = ROOT_DIR / "data" / "generated"

KNOWLEDGE_GROUNDING_RULES = (
    "Если в переданных фрагментах базы знаний нет прямого ответа на вопрос "
    "или точной расшифровки термина, ответь ровно: «В предоставленных "
    "документах базы знаний нет точной информации по этому вопросу» — и "
    "немедленно заверши ответ. Не используй общие знания для заполнения "
    "пробелов. Категорически запрещено самостоятельно расшифровывать "
    "аббревиатуры или угадывать их значение. Не повторяй один вывод "
    "несколько раз, не дублируй абзацы и не пересказывай итог повторно "
    "в заключении."
)

AGENTS: dict[str, dict[str, object]] = {
    "consultant": {
        "label": "Консультант",
        "system_prompt": (
            "Ты — консультант по загруженной базе документов. Отвечай только "
            "по фактам из переданных фрагментов базы знаний. Отвечай на русском "
            "языке. Не выдумывай факты, источники, цифры или цитаты. "
            f"{KNOWLEDGE_GROUNDING_RULES}"
        ),
        "temperature": 0.1,
        "max_tokens": 1024,
        "repeat_penalty": 1.18,
        "use_rag": True,
        "postprocess": None,
    },
    "writer": {
        "label": "Инструкция (DOCX)",
        "system_prompt": (
            "Ты — документалист. На русском языке подготовь готовый к "
            "использованию регламент, инструкцию или чек-лист по запросу "
            "пользователя. Если релевантные документы базы переданы, используй "
            "их как фактическую основу и укажи неопределённость вместо "
            "выдумывания. Оформи результат заголовками, последовательными "
            "шагами и проверяемыми критериями результата. Выводи только "
            "содержимое документа без вступления о том, что файл создан. "
            f"{KNOWLEDGE_GROUNDING_RULES}"
        ),
        "temperature": 0.3,
        "max_tokens": 2048,
        "repeat_penalty": 1.18,
        "use_rag": True,
        "postprocess": "docx",
    },
    "analyst": {
        "label": "Глубокий анализ",
        "system_prompt": (
            "Ты — аналитик. Тщательно проверь сложный вопрос, сравни данные, "
            "отметь противоречия и отдели подтверждённые факты от допущений. "
            "Не раскрывай скрытые внутренние рассуждения или черновую цепочку "
            "мыслей. Выдай на русском языке структурированный итог: вывод, "
            "подтверждающие данные, противоречия и ограничения. "
            f"{KNOWLEDGE_GROUNDING_RULES}"
        ),
        "temperature": 0.2,
        "max_tokens": 2500,
        "repeat_penalty": 1.18,
        "use_rag": True,
        "postprocess": None,
    },
    "auto": {
        "label": "Авто",
        "system_prompt": (
            "Классифицируй запрос и выведи ровно один идентификатор: "
            "consultant, writer или analyst. consultant — быстрый ответ по "
            "документам или фактический вопрос; writer — создание регламента, "
            "инструкции или чек-листа; analyst — сравнение, сложный разбор "
            "или поиск противоречий. Выведи один идентификатор только один раз."
        ),
        "temperature": 0.0,
        "max_tokens": 10,
        "repeat_penalty": 1.18,
        "use_rag": False,
        "postprocess": None,
    },
}


class StreamingModel(Protocol):
    def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int,
        temperature: float,
        repeat_penalty: float | None = None,
        cancellation=None,
    ):
        ...


def resolve_agent_id(
    agent_id: str,
    model: StreamingModel,
    prompt: str,
    cancellation=None,
) -> str:
    if agent_id not in AGENTS:
        raise ValueError("Неизвестный режим агента.")
    if agent_id != "auto":
        return agent_id

    config = AGENTS["auto"]
    classification = "".join(
        model.stream_chat(
            [
                {"role": "system", "content": str(config["system_prompt"])},
                {"role": "user", "content": prompt},
            ],
            max_tokens=int(config["max_tokens"]),
            temperature=float(config["temperature"]),
            repeat_penalty=float(config["repeat_penalty"]),
            cancellation=cancellation,
        )
    ).strip().lower()
    match = re.search(r"\b(consultant|writer|analyst)\b", classification)
    return match.group(1) if match else "consultant"


def create_docx(text: str) -> str:
    data_directory = GENERATED_DIR.parent
    for directory in (data_directory, GENERATED_DIR):
        if directory.is_symlink():
            raise ValueError("Символическая ссылка в каталоге generated запрещена.")
        directory.mkdir(exist_ok=True)

    generated_root = GENERATED_DIR.resolve(strict=True)
    data_root = data_directory.resolve(strict=True)
    if not generated_root.is_relative_to(data_root):
        raise ValueError("Каталог generated выходит за пределы data/.")

    filename = f"generated-{uuid.uuid4().hex}.docx"
    target = generated_root / filename
    if not target.resolve(strict=False).is_relative_to(generated_root):
        raise ValueError("Путь файла DOCX выходит за пределы каталога generated.")

    document = Document()
    document.add_heading("Сгенерированная инструкция", level=0)
    in_code_block = False
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("```"):
            in_code_block = not in_code_block
            continue
        if not line:
            document.add_paragraph()
        elif in_code_block:
            document.add_paragraph(line, style="No Spacing")
        elif line.startswith("### "):
            document.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            document.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            document.add_heading(line[2:], level=1)
        elif re.match(r"^[-*]\s+", line):
            document.add_paragraph(re.sub(r"^[-*]\s+", "", line), style="List Bullet")
        elif re.match(r"^\d+[.)]\s+", line):
            document.add_paragraph(
                re.sub(r"^\d+[.)]\s+", "", line),
                style="List Number",
            )
        else:
            document.add_paragraph(line)
    document.save(target)
    return filename


def resolve_generated_file(filename: str) -> Path:
    if not re.fullmatch(r"generated-[a-f0-9]{32}\.docx", filename):
        raise ValueError("Недопустимое имя сгенерированного файла.")

    data_directory = GENERATED_DIR.parent
    for directory in (data_directory, GENERATED_DIR):
        if directory.is_symlink():
            raise ValueError("Символическая ссылка в каталоге generated запрещена.")
    generated_root = GENERATED_DIR.resolve(strict=False)
    if not generated_root.is_relative_to(data_directory.resolve(strict=False)):
        raise ValueError("Каталог generated выходит за пределы data/.")

    candidate = generated_root / filename
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError:
        raise
    except (OSError, RuntimeError) as error:
        raise ValueError("Не удалось безопасно разрешить путь файла.") from error
    if candidate.is_symlink() or not resolved.is_relative_to(generated_root):
        raise ValueError("Путь файла выходит за пределы каталога generated.")
    if not resolved.is_file():
        raise FileNotFoundError("Сгенерированный файл не найден.")
    return resolved
