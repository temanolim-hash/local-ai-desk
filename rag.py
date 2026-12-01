from __future__ import annotations

import io
import json
import logging
import mimetypes
import os
import re
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile


SUPPORTED_SUFFIXES = {".txt", ".md", ".csv", ".json"}
MAX_KNOWLEDGE_FILES = 100
MAX_UPLOAD_FILE_BYTES = 50 * 1024 * 1024
MAX_CHAT_ATTACHMENT_CHARS = 8_000
MAX_KNOWLEDGE_BYTES = 100 * 1024 * 1024
MAX_KNOWLEDGE_CHUNKS = 55_000
DEFAULT_CHUNK_SIZE = 2000
logger = logging.getLogger("rag")


class KnowledgeBaseLimitError(ValueError):
    """Raised when the document collection would exceed configured limits."""


def _format_size_limit(size_bytes: int) -> str:
    megabyte = 1024 * 1024
    if size_bytes >= megabyte:
        return f"{size_bytes / megabyte:g} МБ"
    return f"{size_bytes} байт"


class LocalKnowledgeBase:
    """Small lexical RAG index backed by local text files."""

    def __init__(
        self,
        directory: Path,
        *,
        max_files: int = MAX_KNOWLEDGE_FILES,
        max_total_bytes: int = MAX_KNOWLEDGE_BYTES,
        max_chunks: int = MAX_KNOWLEDGE_CHUNKS,
    ) -> None:
        if max_files < 1 or max_total_bytes < 1 or max_chunks < 1:
            raise ValueError("Лимиты базы знаний должны быть положительными.")
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = directory.resolve(strict=False)
        originals_directory = self.directory / ".originals"
        if originals_directory.is_symlink():
            raise ValueError("Символическая ссылка для оригиналов базы запрещена.")
        if not originals_directory.resolve(strict=False).is_relative_to(self.directory):
            raise ValueError("Хранилище оригиналов выходит за пределы базы знаний.")
        originals_directory.mkdir(exist_ok=True)
        self.originals_directory = originals_directory.resolve(strict=False)
        self.max_files = max_files
        self.max_total_bytes = max_total_bytes
        self.max_chunks = max_chunks

    def _safe_path(self, name: str) -> Path:
        safe_name = Path(name).name.strip()
        if not safe_name:
            raise ValueError("Имя документа не задано.")
        base_dir = self.directory.resolve(strict=False)
        try:
            target = (base_dir / safe_name).resolve(strict=False)
        except (OSError, RuntimeError) as error:
            raise ValueError("Не удалось безопасно разрешить путь документа.") from error
        if not target.is_relative_to(base_dir):
            raise ValueError("Путь документа выходит за пределы папки knowledge/.")
        if (base_dir / safe_name).is_symlink():
            raise ValueError("Символические ссылки в базе знаний запрещены.")
        return target

    def _document_paths(self) -> list[Path]:
        paths: list[Path] = []
        for entry in sorted(
            self.directory.iterdir(),
            key=lambda item: item.name.lower(),
        ):
            if entry.suffix.lower() not in SUPPORTED_SUFFIXES:
                continue
            try:
                path = self._safe_path(entry.name)
            except ValueError as error:
                logger.warning("Пропущен документ %s: %s", entry.name, error)
                continue
            if path.is_file():
                paths.append(path)
        return paths

    def _original_path(self, document_name: str, suffix: str) -> Path:
        if suffix not in {".docx", ".xlsx"}:
            raise ValueError("Недопустимый формат оригинала.")
        safe_name = Path(document_name).name
        candidate = self.originals_directory / f"{safe_name}{suffix}"
        try:
            resolved = candidate.resolve(strict=False)
        except (OSError, RuntimeError) as error:
            raise ValueError("Не удалось безопасно разрешить путь оригинала.") from error
        if not resolved.is_relative_to(self.originals_directory) or candidate.is_symlink():
            raise ValueError("Путь оригинала выходит за пределы базы знаний.")
        return resolved

    def _find_original(self, document_name: str) -> Path | None:
        for suffix in (".docx", ".xlsx"):
            path = self._original_path(document_name, suffix)
            if path.is_file():
                return path
        return None

    def _validate_file_limits(self, paths: list[Path]) -> int:
        if len(paths) > self.max_files:
            raise KnowledgeBaseLimitError(
                f"Превышен лимит числа файлов в базе знаний ({self.max_files})."
            )
        total_bytes = 0
        for path in paths:
            try:
                total_bytes += path.stat().st_size
                original_path = self._find_original(path.name)
                if original_path is not None:
                    total_bytes += original_path.stat().st_size
            except OSError as error:
                logger.warning("Не удалось проверить %s: %s", path.name, error)
                raise KnowledgeBaseLimitError(
                    f"Не удалось проверить размер документа {path.name}."
                ) from error
        if total_bytes > self.max_total_bytes:
            raise KnowledgeBaseLimitError(
                "Общий размер базы знаний превышает лимит "
                f"{_format_size_limit(self.max_total_bytes)}."
            )
        return total_bytes

    def _ensure_capacity(
        self,
        target_path: Path,
        content: str,
        previous_path: Path | None = None,
        additional_bytes: int = 0,
    ) -> None:
        paths = self._document_paths()
        replaced_paths = {target_path}
        if previous_path is not None:
            replaced_paths.add(previous_path)
        retained_paths = [path for path in paths if path not in replaced_paths]
        retained_bytes = self._validate_file_limits(retained_paths)
        next_count = len(retained_paths) + 1
        if next_count > self.max_files:
            raise KnowledgeBaseLimitError(
                f"Превышен лимит числа файлов в базе знаний ({self.max_files})."
            )
        content_bytes = len(content.encode("utf-8"))
        next_bytes = retained_bytes + content_bytes + additional_bytes
        if next_bytes > self.max_total_bytes:
            raise KnowledgeBaseLimitError(
                "Общий размер базы знаний превысит лимит "
                f"{_format_size_limit(self.max_total_bytes)}."
            )
        total_chunks = self._count_chunks(content, DEFAULT_CHUNK_SIZE)
        if total_chunks > self.max_chunks:
            raise KnowledgeBaseLimitError(
                "Превышен лимит числа фрагментов индекса "
                f"({self.max_chunks})."
            )
        for path in retained_paths:
            try:
                existing_content = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError) as error:
                logger.warning(
                    "Не удалось индексировать документ %s: %s",
                    path.name,
                    error,
                )
                continue
            total_chunks += self._count_chunks(existing_content, DEFAULT_CHUNK_SIZE)
            if total_chunks > self.max_chunks:
                raise KnowledgeBaseLimitError(
                    "Превышен лимит числа фрагментов индекса "
                    f"({self.max_chunks})."
                )
        if total_chunks > self.max_chunks:
            raise KnowledgeBaseLimitError(
                "Превышен лимит числа фрагментов индекса "
                f"({self.max_chunks})."
            )

    def documents(self) -> list[dict[str, object]]:
        paths = self._document_paths()
        self._validate_file_limits(paths)
        items: list[dict[str, object]] = []
        for path in paths:
            indexed_stat = path.stat()
            original_path = self._find_original(path.name)
            if original_path is not None:
                original_stat = original_path.stat()
                display_name = f"{path.stem}{original_path.suffix}"
                source_bytes = original_stat.st_size
                added_timestamp = original_stat.st_mtime
            else:
                display_name = path.name
                source_bytes = indexed_stat.st_size
                added_timestamp = indexed_stat.st_mtime
            items.append({
                "name": path.name,
                "display_name": display_name,
                "type": Path(display_name).suffix.removeprefix(".").upper(),
                "bytes": indexed_stat.st_size + (
                    source_bytes if original_path is not None else 0
                ),
                "source_bytes": source_bytes,
                "indexed_bytes": indexed_stat.st_size,
                "added_at": datetime.fromtimestamp(
                    added_timestamp,
                    timezone.utc,
                ).isoformat(timespec="seconds"),
            })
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
        path = self._safe_path(safe_name)
        previous_name = safe_name if path.is_file() else None
        return self.save_text(safe_name, content, previous_name=previous_name)

    def import_file(self, name: str, data: bytes) -> str:
        safe_name = Path(name).name.strip()
        suffix = Path(safe_name).suffix.lower()
        if not safe_name or suffix not in {".txt", ".docx", ".xlsx"}:
            raise ValueError("Поддерживаются только TXT, DOCX и XLSX-файлы.")
        if len(data) > MAX_UPLOAD_FILE_BYTES:
            raise KnowledgeBaseLimitError("Файл должен быть не больше 50 МБ.")

        try:
            if suffix == ".txt":
                content = data.decode("utf-8-sig")
                stored_name = safe_name
            else:
                content = self._extract_office_text(data, suffix)
                stored_name = f"{Path(safe_name).stem}.txt"
                content = f"Источник: {safe_name}\n\n{content}"
        except (UnicodeDecodeError, ValueError) as error:
            logger.warning("Не удалось обработать файл %s: %s", safe_name, error)
            if suffix == ".txt" and isinstance(error, UnicodeDecodeError):
                raise ValueError("TXT-файл должен быть в кодировке UTF-8.") from error
            raise

        return self.save_text(
            stored_name,
            content,
            source_name=safe_name if suffix in {".docx", ".xlsx"} else None,
            source_data=data if suffix in {".docx", ".xlsx"} else None,
            max_content_bytes=MAX_UPLOAD_FILE_BYTES,
        )

    @staticmethod
    def extract_attachment_text(
        name: str,
        data: bytes,
        *,
        max_characters: int = MAX_CHAT_ATTACHMENT_CHARS,
    ) -> tuple[str, bool]:
        safe_name = Path(name).name.strip()
        suffix = Path(safe_name).suffix.lower()
        if not safe_name or suffix not in {".txt", ".docx", ".xlsx"}:
            raise ValueError("Для чата поддерживаются только TXT, DOCX и XLSX.")
        if len(data) > MAX_UPLOAD_FILE_BYTES:
            raise KnowledgeBaseLimitError("Файл должен быть не больше 50 МБ.")
        if max_characters < 1:
            raise ValueError("Лимит текста вложения должен быть положительным.")
        if suffix == ".txt":
            text = data.decode("utf-8-sig")
        else:
            text = LocalKnowledgeBase._extract_office_text(data, suffix)
        if not text.strip():
            raise ValueError("В файле не найден текст.")
        was_truncated = len(text) > max_characters
        return text[:max_characters], was_truncated

    @staticmethod
    def _extract_office_text(data: bytes, suffix: str) -> str:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                if sum(entry.file_size for entry in entries) > 10_000_000:
                    raise ValueError("Распакованный файл должен быть не больше 10 МБ.")
                if suffix == ".docx":
                    root = ET.fromstring(archive.read("word/document.xml"))
                    paragraphs = [
                        "".join(node.itertext()).strip()
                        for node in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p")
                    ]
                    content = "\n".join(text for text in paragraphs if text)
                else:
                    content = LocalKnowledgeBase._extract_spreadsheet_text(archive)
        except ValueError:
            raise
        except (
            AttributeError,
            IndexError,
            KeyError,
            OSError,
            ET.ParseError,
            zipfile.BadZipFile,
        ) as error:
            raise ValueError("Не удалось прочитать содержимое файла.") from error

        if not content.strip():
            raise ValueError("В файле не найден текст.")
        return content

    @staticmethod
    def _extract_spreadsheet_text(archive: zipfile.ZipFile) -> str:
        namespace = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        shared_strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared_strings = [
                "".join(item.itertext())
                for item in root.findall("main:si", namespace)
            ]

        sheets: list[str] = []
        worksheet_names = [
            name
            for name in archive.namelist()
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml")
        ]
        worksheet_names.sort(
            key=lambda name: int(re.search(r"sheet(\d+)\.xml$", name).group(1))
        )
        for sheet_number, worksheet_name in enumerate(worksheet_names, start=1):
            rows: list[str] = []
            root = ET.fromstring(archive.read(worksheet_name))
            for row in root.findall(".//main:sheetData/main:row", namespace):
                values = []
                for cell in row.findall("main:c", namespace):
                    cell_type = cell.get("t")
                    value = cell.find("main:v", namespace)
                    if cell_type == "inlineStr":
                        text = "".join(cell.find("main:is", namespace).itertext())
                    elif value is None or value.text is None:
                        text = ""
                    elif cell_type == "s":
                        text = shared_strings[int(value.text)]
                    else:
                        text = value.text
                    values.append(text)
                if any(values):
                    rows.append("\t".join(values))
            if rows:
                sheets.append(f"Лист {sheet_number}:\n" + "\n".join(rows))
        return "\n\n".join(sheets)

    def read_text(self, name: str) -> str:
        path = self._safe_path(name)
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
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
        source_name: str | None = None,
        source_data: bytes | None = None,
        max_content_bytes: int = 2_000_000,
    ) -> str:
        safe_name = Path(name).name.strip()
        if not safe_name:
            raise ValueError("Имя документа не задано.")

        previous_path = None
        previous_original = None
        previous_stat = None
        if previous_name is not None:
            safe_previous_name = Path(previous_name).name.strip()
            previous_path = self._safe_path(safe_previous_name)
            previous_suffix = previous_path.suffix
            if previous_path.suffix.lower() not in SUPPORTED_SUFFIXES:
                raise ValueError("Недопустимое имя исходного документа.")
            if not previous_path.is_file():
                raise FileNotFoundError("Документ для редактирования не найден.")
            previous_stat = previous_path.stat()
            previous_original = self._find_original(previous_path.name)
            if not Path(safe_name).suffix:
                safe_name = f"{safe_name}{previous_suffix}"
        elif not Path(safe_name).suffix:
            safe_name = f"{safe_name}.md"

        source_suffix = None
        if source_name is not None:
            if source_data is None:
                raise ValueError("Для оригинального файла нужны исходные данные.")
            source_suffix = Path(Path(source_name).name).suffix.lower()
            if source_suffix not in {".docx", ".xlsx"}:
                raise ValueError("В исходном виде сохраняются только DOCX и XLSX.")
        elif source_data is not None:
            raise ValueError("Не задано имя исходного файла.")

        suffix = Path(safe_name).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            raise ValueError("Поддерживаются только TXT, MD, CSV и JSON-файлы.")
        if len(content.encode("utf-8")) > max_content_bytes:
            raise ValueError(
                f"Документ должен быть не больше "
                f"{_format_size_limit(max_content_bytes)}."
            )
        if not content.strip():
            raise ValueError("Документ пуст.")

        target_path = self._safe_path(safe_name)
        if target_path.exists() and target_path != previous_path:
            raise ValueError("Документ с таким именем уже существует.")
        if source_suffix is None and previous_original is not None:
            source_suffix = previous_original.suffix
        target_original = (
            self._original_path(safe_name, source_suffix)
            if source_suffix is not None
            else None
        )
        if (
            target_original is not None
            and target_original.exists()
            and target_original != previous_original
        ):
            raise ValueError("Оригинал с таким именем уже существует.")
        additional_bytes = (
            len(source_data)
            if source_data is not None
            else previous_original.stat().st_size
            if previous_original is not None
            else 0
        )
        self._ensure_capacity(
            target_path,
            content,
            previous_path,
            additional_bytes=additional_bytes,
        )
        target_path.write_text(content, encoding="utf-8")
        if source_data is not None and target_original is not None:
            target_original.write_bytes(source_data)
        elif previous_original is not None and target_original is not None:
            if previous_original != target_original:
                previous_original.replace(target_original)
        if previous_path is not None and previous_path != target_path:
            previous_path.unlink()
        if previous_stat is not None and previous_original is None:
            os.utime(
                target_path,
                ns=(previous_stat.st_atime_ns, previous_stat.st_mtime_ns),
            )
        return safe_name

    def delete(self, name: str) -> bool:
        path = self._safe_path(name)
        if path.is_file():
            original_path = self._find_original(path.name)
            path.unlink()
            if original_path is not None:
                original_path.unlink()
            return True
        return False

    def download_file(self, name: str) -> tuple[str, bytes, str]:
        path = self._safe_path(name)
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError("Недопустимое имя документа.")
        if not path.is_file():
            raise FileNotFoundError("Документ не найден.")
        original_path = self._find_original(path.name)
        download_path = original_path or path
        download_name = (
            f"{path.stem}{original_path.suffix}"
            if original_path is not None
            else path.name
        )
        content_type = mimetypes.guess_type(download_name)[0] or "application/octet-stream"
        return download_name, download_path.read_bytes(), content_type

    def download_selected(self, names: list[str]) -> tuple[str, bytes, str]:
        if not names or len(names) > self.max_files:
            raise ValueError("Выберите от одного до максимального числа файлов.")
        if len(set(names)) != len(names):
            raise ValueError("Список файлов содержит повторы.")
        if len(names) == 1:
            return self.download_file(names[0])

        archive_buffer = io.BytesIO()
        used_names: set[str] = set()
        with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in names:
                download_name, data, _ = self.download_file(name)
                archive_name = self._unique_archive_name(download_name, used_names)
                archive.writestr(archive_name, data)
        return "selected-files.zip", archive_buffer.getvalue(), "application/zip"

    def backup_archive(self) -> bytes:
        documents = self.documents()
        used_names: set[str] = set()
        archive_buffer = io.BytesIO()
        manifest = []
        with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for document in documents:
                name = str(document["name"])
                download_name, data, _ = self.download_file(name)
                original_entry = self._unique_archive_name(
                    f"files/{download_name}",
                    used_names,
                )
                archive.writestr(original_entry, data)
                index_entry = None
                if download_name != name:
                    index_entry = self._unique_archive_name(
                        f"index/{name}",
                        used_names,
                    )
                    archive.writestr(index_entry, self.read_text(name).encode("utf-8"))
                manifest.append({
                    "name": download_name,
                    "index": index_entry,
                    "type": document["type"],
                    "bytes": document["bytes"],
                    "added_at": document["added_at"],
                })
            archive.writestr(
                "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2),
            )
        return archive_buffer.getvalue()

    @staticmethod
    def _unique_archive_name(name: str, used_names: set[str]) -> str:
        path = Path(name)
        safe_name = path.name
        parent = "" if path.parent == Path(".") else f"{path.parent.as_posix()}/"
        candidate = f"{parent}{safe_name}"
        index = 2
        while candidate in used_names:
            candidate = f"{parent}{path.stem} ({index}){path.suffix}"
            index += 1
        used_names.add(candidate)
        return candidate

    def retrieve(
        self,
        query: str,
        limit: int = 5,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
    ) -> list[dict[str, str]]:
        terms = self._terms(query)
        if not terms:
            return []

        paths = self._document_paths()
        self._validate_file_limits(paths)
        minimum_matches = min(2, len(terms))
        scored: list[tuple[int, str, str]] = []
        total_chunks = 0
        for path in paths:
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError) as error:
                logger.warning(
                    "Не удалось индексировать документ %s: %s",
                    path.name,
                    error,
                )
                continue
            chunk_count = self._count_chunks(text, chunk_size)
            total_chunks += chunk_count
            if total_chunks > self.max_chunks:
                raise KnowledgeBaseLimitError(
                    "Превышен лимит числа фрагментов индекса "
                    f"({self.max_chunks})."
                )
            original_path = self._find_original(path.name)
            source_name = (
                f"{path.stem}{original_path.suffix}"
                if original_path is not None
                else path.name
            )
            sheet_markers = list(re.finditer(r"(?m)^Лист (\d+):[ \t]*$", text))
            if original_path is not None and original_path.suffix == ".xlsx" and sheet_markers:
                segments = [
                    (
                        f"{source_name}, лист {marker.group(1)}",
                        text[marker.end():(
                            sheet_markers[index + 1].start()
                            if index + 1 < len(sheet_markers)
                            else len(text)
                        )],
                    )
                    for index, marker in enumerate(sheet_markers)
                ]
            else:
                segments = [(source_name, text)]
            for source, segment in segments:
                for chunk in self._chunks(segment, chunk_size):
                    chunk_terms = set(self._terms(chunk))
                    matches = sum(term in chunk_terms for term in terms)
                    if matches < minimum_matches:
                        continue
                    score = sum(3 if term in chunk_terms else 0 for term in terms)
                    for term in terms:
                        if term in chunk.lower():
                            score += 1
                    if score:
                        scored.append((score, source, chunk))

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
        if chunk_size < 1:
            raise ValueError("Размер текстового фрагмента должен быть положительным.")
        normalized = " ".join(text.split())
        if not normalized:
            return []
        return [normalized[index:index + chunk_size]
                for index in range(0, len(normalized), chunk_size)]

    @staticmethod
    def _count_chunks(text: str, chunk_size: int) -> int:
        if chunk_size < 1:
            raise ValueError("Размер текстового фрагмента должен быть положительным.")
        normalized_length = len(" ".join(text.split()))
        return (normalized_length + chunk_size - 1) // chunk_size
