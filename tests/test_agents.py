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
            self.assertIn("расшифровывать аббревиатуры", prompt)
            self.assertIn("не дублируй абзацы", prompt)

    def test_auto_classifies_using_the_provided_model(self):
        class FakeModel:
            def __init__(self):
                self.calls = []

            def stream_chat(self, messages, **parameters):
                self.calls.append((messages, parameters))
                yield "writer"

        model = FakeModel()
        selected = agents.resolve_agent_id("auto", model, "Составь инструкцию.")

        self.assertEqual(selected, "writer")
        self.assertEqual(len(model.calls), 1)
        self.assertEqual(model.calls[0][1]["max_tokens"], 10)
        self.assertEqual(model.calls[0][1]["temperature"], 0.0)
        self.assertEqual(model.calls[0][1]["repeat_penalty"], 1.18)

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

    def test_generated_file_resolution_rejects_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory) / "data"
            generated_dir = data_dir / "generated"
            generated_dir.mkdir(parents=True)
            outside = Path(directory) / "outside.docx"
            outside.write_bytes(b"private")
            link_name = "generated-" + "a" * 32 + ".docx"
            (generated_dir / link_name).symlink_to(outside)

            with patch.object(agents, "GENERATED_DIR", generated_dir):
                with self.assertRaises(ValueError):
                    agents.resolve_generated_file("../outside.docx")
                with self.assertRaises(ValueError):
                    agents.resolve_generated_file(link_name)
