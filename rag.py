from __future__ import annotations

import json
import re
from pathlib import Path


SUPPORTED_SUFFIXES = {".txt", ".md", ".csv", ".json"}


class LocalKnowledgeBase:
    """Small lexical RAG index backed by local text files."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)

    def documents(self) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        for path in sorted(self.directory.iterdir(), key=lambda item: item.name.lower()):
            if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
                items.append({"name": path.name, "bytes": path.stat().st_size})
        return items

    def add_text(self, name: str, content: str) -> str:
        safe_name = Path(name).name.strip()
        if not safe_name:
            raise ValueError("Имя документа не задано.")
        if Path(safe_name).suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError("Поддерживаются только TXT, MD, CSV и JSON-файлы.")
        if len(content.encode("utf-8")) > 2_000_000:
            raise ValueError("Документ должен быть не больше 2 МБ.")
        if not content.strip():
            raise ValueError("Документ пуст.")
        (self.directory / safe_name).write_text(content, encoding="utf-8")
        return safe_name

    def read_text(self, name: str) -> str:
        safe_name = Path(name).name.strip()
        path = self.directory / safe_name
        if not safe_name or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError("Недопустимое имя документа.")
        if not path.is_file():
            raise FileNotFoundError("Документ не найден.")
        return path.read_text(encoding="utf-8")

    def save_text(
        self,
        name: str,
        content: str,
        *,
        previous_name: str | None = None,
    ) -> str:
        safe_name = Path(name).name.strip()
        if not safe_name:
            raise ValueError("Имя документа не задано.")

        previous_path = None
        if previous_name is not None:
            safe_previous_name = Path(previous_name).name.strip()
            previous_path = self.directory / safe_previous_name
            previous_suffix = previous_path.suffix
            if previous_path.suffix.lower() not in SUPPORTED_SUFFIXES:
                raise ValueError("Недопустимое имя исходного документа.")
            if not previous_path.is_file():
                raise FileNotFoundError("Документ для редактирования не найден.")
            if not Path(safe_name).suffix:
                safe_name = f"{safe_name}{previous_suffix}"
        elif not Path(safe_name).suffix:
            safe_name = f"{safe_name}.md"

        suffix = Path(safe_name).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            raise ValueError("Поддерживаются только TXT, MD, CSV и JSON-файлы.")
        if len(content.encode("utf-8")) > 2_000_000:
            raise ValueError("Документ должен быть не больше 2 МБ.")
        if not content.strip():
            raise ValueError("Документ пуст.")

        target_path = self.directory / safe_name
        if target_path.exists() and target_path != previous_path:
            raise ValueError("Документ с таким именем уже существует.")
        target_path.write_text(content, encoding="utf-8")
        if previous_path is not None and previous_path != target_path:
            previous_path.unlink()
        return safe_name

    def delete(self, name: str) -> bool:
        safe_name = Path(name).name
        path = self.directory / safe_name
        if path.is_file() and path.parent == self.directory:
            path.unlink()
            return True
        return False

    def retrieve(self, query: str, limit: int = 5, chunk_size: int = 900) -> list[dict[str, str]]:
        terms = self._terms(query)
        if not terms:
            return []

        minimum_matches = min(2, len(terms))
        scored: list[tuple[int, str, str]] = []
        for path in sorted(self.directory.iterdir(), key=lambda item: item.name.lower()):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            chunks = self._chunks(text, chunk_size)
            for index, chunk in enumerate(chunks):
                chunk_terms = set(self._terms(chunk))
                matches = sum(term in chunk_terms for term in terms)
                if matches < minimum_matches:
                    continue
                score = sum(3 if term in chunk_terms else 0 for term in terms)
                for term in terms:
                    if term in chunk.lower():
                        score += 1
                if score:
                    scored.append((score, path.name, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {"source": name, "text": chunk}
            for score, name, chunk in scored[:limit]
            if score > 0
        ]

    @staticmethod
    def _terms(text: str) -> list[str]:
        tokens = re.findall(r"[^\W\d_]{2,}", text.lower(), flags=re.UNICODE)
        return list(dict.fromkeys(tokens))

    @staticmethod
    def _chunks(text: str, chunk_size: int) -> list[str]:
        normalized = " ".join(text.split())
        if not normalized:
            return []
        return [normalized[index:index + chunk_size]
                for index in range(0, len(normalized), chunk_size)]
