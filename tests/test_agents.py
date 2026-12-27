import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document

from backend import agents


class AgentConfigurationTests(unittest.TestCase):
    def test_agent_generation_parameters(self):
        self.assertEqual(
            (
                agents.AGENTS["consultant"]["temperature"],
                agents.AGENTS["consultant"]["max_tokens"],
                agents.AGENTS["consultant"]["repeat_penalty"],
                agents.AGENTS["consultant"]["use_rag"],
            ),
            (0.1, 1024, 1.18, True),
        )
        self.assertEqual(
            (
                agents.AGENTS["writer"]["temperature"],
                agents.AGENTS["writer"]["max_tokens"],
                agents.AGENTS["writer"]["repeat_penalty"],
                agents.AGENTS["writer"]["use_rag"],
                agents.AGENTS["writer"]["postprocess"],
            ),
            (0.3, 2048, 1.18, True, "docx"),
        )
        self.assertEqual(
            (
                agents.AGENTS["analyst"]["temperature"],
                agents.AGENTS["analyst"]["max_tokens"],
                agents.AGENTS["analyst"]["repeat_penalty"],
                agents.AGENTS["analyst"]["use_rag"],
            ),
            (0.2, 2500, 1.18, True),
        )
        self.assertEqual(
            (
                agents.AGENTS["auto"]["temperature"],
                agents.AGENTS["auto"]["max_tokens"],
                agents.AGENTS["auto"]["repeat_penalty"],
            ),
            (0.0, 10, 1.18),
        )
        for agent_id in ("consultant", "writer", "analyst"):
            prompt = str(agents.AGENTS[agent_id]["system_prompt"])
            self.assertIn(
                "В предоставленных документах базы знаний нет точной информации",
                prompt,
            )
            self.assertIn("Не расшифровывай внутренние", prompt)
            self.assertIn("не дублируй абзацы", prompt)

    def test_general_questions_are_not_blocked_by_missing_knowledge_documents(self):
        rules = agents.KNOWLEDGE_GROUNDING_RULES
        self.assertIn("Для общих, теоретических и образовательных вопросов отвечай", rules)
        self.assertIn("даже если база знаний не содержит ответа", rules)
        self.assertIn("В предоставленных документах базы знаний нет точной информации", rules)
        self.assertIn("Не делай вывод об отсутствии информации по нерелевантным фрагментам", rules)

    def test_writer_prompt_preserves_user_language_and_consistent_numbering(self):
        prompt = str(agents.AGENTS["writer"]["system_prompt"])
        self.assertIn("язык последнего запроса пользователя", prompt)
        self.assertIn("Другие языки запрещены, кроме русского и английского", prompt)
        self.assertIn("одну последовательную нумерацию шагов 1, 2, 3, 4, 5", prompt)
        self.assertIn("Не подменяй общий запрос предметной областью LocalAIDesk", prompt)
        self.assertIn("пиши универсальную инструкцию для обычного рабочего места", prompt)

    def test_all_content_agents_follow_the_language_of_the_last_user_request(self):
        for agent_id in ("consultant", "writer", "analyst"):
            with self.subTest(agent=agent_id):
                self.assertIn(
                    "русском или английском",
                    str(agents.AGENTS[agent_id]["system_prompt"]),
                )

    def test_auto_routes_to_internal_specialist_without_calling_the_model(self):
        class FakeModel:
            def __init__(self):
                self.calls = []

            def stream_chat(self, messages, **parameters):
                self.calls.append((messages, parameters))
                yield "writer"

        model = FakeModel()
        selected = agents.resolve_agent_id(
            "auto",
            model,
            "Составь подробную рабочую инструкцию в Word.",
        )

        self.assertEqual(selected, "writer")
        self.assertEqual(model.calls, [])

    def test_auto_routes_analysis_to_analyst_without_calling_the_model(self):
        class FakeModel:
            def stream_chat(self, messages, **parameters):
                raise AssertionError("The router must not invoke the language model.")

        self.assertEqual(
            agents.resolve_agent_id("auto", FakeModel(), "Сравни два варианта и оцени риски."),
            "analyst",
        )

    def test_docx_postprocessor_creates_structured_file(self):
        with tempfile.TemporaryDirectory() as directory:
            generated_dir = Path(directory) / "data" / "generated"
            with patch.object(agents, "GENERATED_DIR", generated_dir):
                filename = agents.create_docx(
                    "# Порядок работы\n"
                    "## Шаги\n"
                    "1. Проверить данные\n"
                    "- Зафиксировать результат"
                )
                output_path = agents.resolve_generated_file(filename)

            document = Document(output_path)
            paragraph_text = [paragraph.text for paragraph in document.paragraphs]
            self.assertIn("Порядок работы", paragraph_text)
            self.assertIn("Шаги", paragraph_text)
            self.assertIn("Проверить данные", paragraph_text)
            self.assertIn("Зафиксировать результат", paragraph_text)
            self.assertRegex(filename, r"^generated-[a-f0-9]{32}\.docx$")

    def test_generated_file_resolution_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            generated_dir = Path(directory) / "data" / "generated"
            generated_dir.mkdir(parents=True)
            outside = Path(directory) / "outside.docx"
            outside.write_bytes(b"private")

            with patch.object(agents, "GENERATED_DIR", generated_dir):
                with self.assertRaises(ValueError):
                    agents.resolve_generated_file("../outside.docx")

    def test_generated_file_resolution_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            generated_dir = Path(directory) / "data" / "generated"
            generated_dir.mkdir(parents=True)
            outside = Path(directory) / "outside.docx"
            outside.write_bytes(b"private")
            link_name = "generated-" + "a" * 32 + ".docx"
            try:
                (generated_dir / link_name).symlink_to(outside)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"Symlink creation is unavailable for this Windows account: {error}")

            with patch.object(agents, "GENERATED_DIR", generated_dir):
                with self.assertRaises(ValueError):
                    agents.resolve_generated_file(link_name)
