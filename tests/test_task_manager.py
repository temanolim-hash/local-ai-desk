import json
import tempfile
import unittest
from pathlib import Path

from backend.task_manager import (
    SPECIALIST_CONTRACTS,
    TaskManager,
    execute_tool,
    extract_tool_call,
    parse_tool_call,
    tool_catalog,
    tool_instructions,
)


class TaskManagerTests(unittest.TestCase):
    def test_create_parent_and_child_and_complete_them(self):
        manager = TaskManager()
        parent = manager.create_task(
            title="Сравнение вариантов",
            objective="Сравнить два решения",
            specialist_id="analyst",
        )
        child = manager.create_task(
            title="Сбор фактов",
            objective="Собрать плюсы и минусы первого решения",
            specialist_id="consultant",
            parent_id=parent["task_id"],
        )

        self.assertEqual(child["parent_id"], parent["task_id"])
        self.assertEqual(manager.get(parent["task_id"])["child_ids"], [child["task_id"]])
        manager.update(child["task_id"], status="running", progress=35, stage="Сбор данных")
        completed = manager.update(
            child["task_id"], status="completed", progress=100,
            stage="Готово", result="Факты собраны",
        )
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["progress"], 100)
        with self.assertRaises(ValueError):
            manager.update(child["task_id"], status="running")

    def test_task_validation_and_unknown_parent(self):
        manager = TaskManager()
        with self.assertRaises(ValueError):
            manager.create_task(title="x", objective=" ", specialist_id="analyst")
        with self.assertRaises(ValueError):
            manager.create_task(title="x", objective="текст", specialist_id="root")
        with self.assertRaises(KeyError):
            manager.create_task(
                title="child", objective="текст", specialist_id="writer", parent_id="missing",
            )

    def test_contracts_and_tool_instructions_are_role_scoped(self):
        self.assertEqual(set(SPECIALIST_CONTRACTS), {"consultant", "writer", "analyst"})
        self.assertIn("tasks.delegate", {item["name"] for item in tool_catalog("analyst")})
        self.assertNotIn(
            "tasks.delegate",
            {item["name"] for item in tool_catalog("analyst", allow_delegation=False)},
        )
        instructions = tool_instructions("writer")
        self.assertIn("<tool_call>", instructions)
        self.assertIn("exactly the specialist_id explicitly requested", instructions)
        self.assertIn("Never silently substitute another specialist", instructions)
        self.assertIn("never simulate delegation", instructions)

    def test_tool_call_parser_accepts_envelope_or_standalone_json(self):
        call = {
            "name": "knowledge.search",
            "arguments": {"query": "регламент"},
        }
        encoded = "<tool_call>" + json.dumps(call, ensure_ascii=False) + "</tool_call>"
        self.assertEqual(parse_tool_call(encoded), call)
        self.assertEqual(parse_tool_call(json.dumps(call, ensure_ascii=False)), call)
        self.assertEqual(
            parse_tool_call('knowledge.search{"query":"проверка"}'),
            {"name": "knowledge.search", "arguments": {"query": "проверка"}},
        )
        self.assertEqual(
            parse_tool_call('tasks.delegate{"specialist_id":"analyst","objective":"проверка"}'),
            {
                "name": "tasks.delegate",
                "arguments": {"specialist_id": "analyst", "objective": "проверка"},
            },
        )
        self.assertIsNone(parse_tool_call("проза tasks.delegate{\"specialist_id\":\"analyst\"}"))
        self.assertIsNone(parse_tool_call("unknown.tool{\"x\":1}"))
        self.assertIsNone(parse_tool_call("plain text " + json.dumps(call, ensure_ascii=False)))
        self.assertIsNone(parse_tool_call("Вот вызов: " + encoded))
        self.assertIsNone(parse_tool_call("<tool_call>{broken}</tool_call>"))
        self.assertIsNone(parse_tool_call("<tool_call>" + "x" * 5000 + "</tool_call>"))

    def test_extractor_removes_xml_call_and_preserves_surrounding_prose(self):
        call = {"name": "knowledge.search", "arguments": {"query": "rules"}}
        encoded = "<tool_call>" + json.dumps(call) + "</tool_call>"
        result = extract_tool_call("Before. " + encoded + " After.")
        self.assertEqual(result.request, call)
        self.assertEqual(result.visible_text, "Before. After.")
        self.assertFalse(result.pending)
        self.assertFalse(result.error)

    def test_extractor_accepts_complete_json_when_xml_close_tag_is_omitted(self):
        call = {"name": "tasks.delegate", "arguments": {
            "specialist_id": "writer", "objective": "Draft"
        }}
        result = extract_tool_call("<tool_call>" + json.dumps(call))
        self.assertEqual(result.request, call)
        self.assertEqual(result.visible_text, "")

    def test_extractor_finds_standalone_json_inside_prose(self):
        call = {"name": "tasks.delegate", "arguments": {
            "specialist_id": "writer", "objective": "Draft"
        }}
        result = extract_tool_call("Starting delegation: " + json.dumps(call) + " Done.")
        self.assertEqual(result.request, call)
        self.assertEqual(result.visible_text, "Starting delegation:  Done.")

    def test_extractor_rejects_pseudocode_tool_call_inside_code_fence(self):
        fence = chr(96) * 3
        text = fence + "javascript\\ntasks.delegate({ action: 'check' });\\n" + fence
        result = extract_tool_call(text)
        self.assertTrue(result.error)
        self.assertIsNone(result.request)

    def test_extractor_rejects_multiple_calls_in_one_generation(self):
        first = {"name": "knowledge.search", "arguments": {"query": "one"}}
        second = {"name": "tasks.delegate", "arguments": {
            "specialist_id": "writer", "objective": "two"
        }}
        result = extract_tool_call(json.dumps(first) + " " + json.dumps(second))
        self.assertTrue(result.error)
        self.assertIsNone(result.request)

    def test_extractor_accepts_json_function_call_wrapper(self):
        result = extract_tool_call(
            'Before tasks.delegate({"specialist_id":"writer","objective":"Draft"}) After'
        )
        self.assertEqual(result.request, {
            "name": "tasks.delegate",
            "arguments": {"specialist_id": "writer", "objective": "Draft"},
        })
        self.assertEqual(result.visible_text, "Before  After")

    def test_extractor_recovers_named_tool_with_fenced_json_arguments(self):
        fence = chr(96) * 3
        nl = chr(10)
        text = (
            "Использую tasks.delegate" + nl
            + fence + "json" + nl
            + '{"specialist_id":"writer","objective":"Draft"}'
            + nl + fence + nl
            + "Дожидаюсь результата."
        )
        result = extract_tool_call(text)
        self.assertEqual(result.request, {
            "name": "tasks.delegate",
            "arguments": {"specialist_id": "writer", "objective": "Draft"},
        })
        self.assertNotIn(fence + "json", result.visible_text)

    def test_extractor_rejects_non_json_function_call_arguments(self):
        result = extract_tool_call(
            "tasks.delegate({ action: 'check', callback: () => true })"
        )
        self.assertTrue(result.error)
        self.assertIsNone(result.request)

    def test_extractor_handles_tool_name_prefix(self):
        result = extract_tool_call(
            'Starting: tasks.delegate{"specialist_id":"analyst","objective":"Check"} finished.'
        )
        self.assertEqual(result.request["name"], "tasks.delegate")
        self.assertEqual(result.request["arguments"]["specialist_id"], "analyst")
        self.assertEqual(result.visible_text, "Starting:  finished.")

    def test_extractor_marks_partial_xml_and_json_as_pending(self):
        self.assertTrue(extract_tool_call('<tool_call>{"name":"tasks.delegate"').pending)
        self.assertTrue(extract_tool_call('{"name":"tasks.delegate","arguments":').pending)
        self.assertTrue(extract_tool_call("ordinary text <tool_cal").pending)

    def test_extractor_reports_malformed_xml_without_returning_it_as_text(self):
        result = extract_tool_call("Before <tool_call>{broken}</tool_call> After")
        self.assertTrue(result.error)
        self.assertEqual(result.visible_text, "")

    def test_extractor_does_not_execute_examples_inside_code_fences(self):
        fence = chr(96) * 3
        example = fence + 'xml\n<tool_call>{"name":"tasks.delegate","arguments":{}}</tool_call>\n' + fence
        result = extract_tool_call(example)
        self.assertIsNone(result.request)
        self.assertEqual(result.visible_text, example)

    def test_tools_are_permission_checked_and_arguments_validated(self):
        with self.assertRaises(PermissionError):
            execute_tool("filesystem.read", {"path": "C:/secret"}, specialist_id="analyst")
        with self.assertRaises(PermissionError):
            execute_tool(
                "tasks.delegate",
                {"specialist_id": "writer", "objective": "Сделай документ"},
                specialist_id="analyst",
                allow_delegation=False,
            )
        with self.assertRaises(ValueError):
            execute_tool("knowledge.search", {"query": "x" * 501}, specialist_id="analyst")

    def test_knowledge_search_is_read_only_and_returns_grounded_sources(self):
        class FakeKnowledgeBase:
            def retrieve(self, query, *, limit):
                self.query = query
                self.limit = limit
                return [{"source": "procedure.md", "text": "Подтверждённый фрагмент"}]

        knowledge = FakeKnowledgeBase()
        result = json.loads(
            execute_tool(
                "knowledge.search", {"query": "процедура"},
                specialist_id="consultant", knowledge_base=knowledge,
            )
        )
        self.assertEqual(knowledge.query, "процедура")
        self.assertEqual(knowledge.limit, 5)
        self.assertEqual(result[0]["source"], "procedure.md")

    def test_document_reader_requires_exact_name_and_uses_knowledge_base(self):
        class FakeKnowledgeBase:
            def read_text(self, name):
                self.name = name
                return "Текст документа"

        knowledge = FakeKnowledgeBase()
        result = execute_tool(
            "knowledge.read_document", {"name": "rules.md"},
            specialist_id="writer", knowledge_base=knowledge,
        )
        self.assertEqual(result, "Текст документа")
        self.assertEqual(knowledge.name, "rules.md")
        with self.assertRaises(ValueError):
            execute_tool(
                "knowledge.read_document", {"name": "../rules.md"},
                specialist_id="writer", knowledge_base=knowledge,
            )

    def test_delegate_calls_only_explicit_callback(self):
        captured = []
        result = execute_tool(
            "tasks.delegate",
            {"specialist_id": "analyst", "objective": "Сопоставить результаты"},
            specialist_id="consultant",
            delegate=lambda specialist, objective: captured.append((specialist, objective)) or "Готово",
        )
        self.assertEqual(result, "Готово")
        self.assertEqual(captured, [("analyst", "Сопоставить результаты")])


    def test_persistence_recovers_running_tasks_as_interrupted(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            first = TaskManager(store)
            root = first.create_task(
                title="Восстановление",
                objective="Восстановить выполнение после перезапуска.",
                specialist_id="analyst",
                resume_payload={
                    "prompt": "Восстановить выполнение после перезапуска.",
                    "history": [{"role": "user", "content": "Восстановление"}],
                    "agent_id": "analyst",
                    "use_knowledge": False,
                },
            )
            first.update(root["task_id"], status="running", progress=42, stage="Анализ")
            second = TaskManager(store)
            restored = second.get(root["task_id"])
            self.assertEqual(restored["status"], "interrupted")
            self.assertEqual(restored["progress"], 42)
            self.assertEqual(restored["stage"], "Прервано перезапуском")
            self.assertTrue(restored["retry_available"])
            self.assertEqual(second.recovered_count, 1)
            retry = second.prepare_retry(root["task_id"])
            self.assertEqual(retry["request"]["agent_id"], "analyst")

    def test_retry_requires_explicit_action_and_claim_is_single_use(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            manager = TaskManager(store, max_retries=1)
            task = manager.create_task(
                title="Повтор", objective="Повтори анализ.", specialist_id="analyst",
                resume_payload={
                    "prompt": "Повтори анализ.",
                    "history": [{"role": "user", "content": "Повтори анализ."}],
                    "agent_id": "analyst",
                    "use_knowledge": True,
                },
            )
            manager.update(task["task_id"], status="running")
            restarted = TaskManager(store)
            self.assertEqual(restarted.get(task["task_id"])["status"], "interrupted")
            queued = restarted.prepare_retry(task["task_id"])
            self.assertEqual(queued["task"]["status"], "interrupted")
            self.assertEqual(queued["task"]["retry_count"], 0)
            self.assertTrue(queued["task"]["retry_available"])
            # Preparing is read-only; repeated preparation does not consume attempts.
            restarted.prepare_retry(task["task_id"])
            self.assertEqual(restarted.get(task["task_id"])["retry_count"], 0)
            self.assertTrue(queued["request"]["use_knowledge"])
            with self.assertRaises(ValueError):
                restarted.claim_retry(
                    task["task_id"], prompt="Другой запрос",
                    history=[{"role": "user", "content": "Повтори анализ."}],
                    specialist_id="analyst",
                )
            claimed = restarted.claim_retry(
                task["task_id"], prompt="Повтори анализ.",
                history=[{"role": "user", "content": "Повтори анализ."}],
                specialist_id="analyst",
            )
            self.assertEqual(claimed["status"], "running")
            self.assertEqual(claimed["retry_count"], 1)
            self.assertEqual(claimed["attempt_count"], 2)
            with self.assertRaises(ValueError):
                restarted.claim_retry(
                    task["task_id"], prompt="Повтори анализ.",
                    history=[{"role": "user", "content": "Повтори анализ."}],
                    specialist_id="analyst",
                )

    def test_tasks_with_attachments_are_recovered_but_not_automatically_retryable(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            manager = TaskManager(store)
            task = manager.create_task(
                title="Анализ вложений", objective="Проанализируй файл.",
                specialist_id="analyst",
                retry_block_reason="Нужно повторно прикрепить исходные файлы.",
            )
            manager.update(task["task_id"], status="running")
            restored = TaskManager(store)
            record = restored.get(task["task_id"])
            self.assertEqual(record["status"], "interrupted")
            self.assertFalse(record["retry_available"])
            with self.assertRaisesRegex(ValueError, "повторно прикрепить"):
                restored.prepare_retry(task["task_id"])

    def test_corrupt_store_is_quarantined_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            store.write_text("{broken", encoding="utf-8")
            manager = TaskManager(store)
            self.assertTrue(manager.load_error)
            self.assertEqual(manager.list_recent(), [])
            self.assertTrue(store.exists())
            self.assertTrue(list(Path(directory).glob("tasks.json.corrupt-*")))
            self.assertEqual(json.loads(store.read_text(encoding="utf-8"))["tasks"], [])

    def test_restart_after_retry_preparation_does_not_consume_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            manager = TaskManager(store, max_retries=1)
            task = manager.create_task(
                title="Прерванная подготовка",
                objective="Выполни после подтверждения.",
                specialist_id="analyst",
                resume_payload={
                    "prompt": "Выполни после подтверждения.",
                    "history": [],
                    "agent_id": "analyst",
                    "use_knowledge": False,
                },
            )
            manager.update(task["task_id"], status="running")
            manager = TaskManager(store)
            prepared = manager.prepare_retry(task["task_id"])
            self.assertEqual(prepared["task"]["retry_count"], 0)
            self.assertEqual(prepared["task"]["status"], "interrupted")

            restarted = TaskManager(store)
            restored = restarted.get(task["task_id"])
            self.assertEqual(restored["status"], "interrupted")
            self.assertEqual(restored["retry_count"], 0)
            self.assertTrue(restored["retry_available"])

            restarted.prepare_retry(task["task_id"])
            claimed = restarted.claim_retry(
                task["task_id"],
                prompt="Выполни после подтверждения.",
                history=[],
                specialist_id="analyst",
            )
            self.assertEqual(claimed["retry_count"], 1)
            self.assertEqual(claimed["attempt_count"], 2)

    def test_retry_limit_is_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Path(directory) / "tasks.json"
            manager = TaskManager(store, max_retries=1)
            task = manager.create_task(
                title="Повтор", objective="Повтори.", specialist_id="writer",
                resume_payload={
                    "prompt": "Повтори.", "history": [],
                    "agent_id": "writer", "use_knowledge": False,
                },
            )
            manager.update(task["task_id"], status="running")
            manager.update(task["task_id"], status="failed", error="ошибка")
            manager.prepare_retry(task["task_id"])
            manager.claim_retry(
                task["task_id"],
                prompt="Повтори.",
                history=[],
                specialist_id="writer",
            )
            manager.update(task["task_id"], status="failed", error="вторая ошибка")
            self.assertFalse(manager.get(task["task_id"])["retry_available"])
            with self.assertRaisesRegex(ValueError, "Лимит"):
                manager.prepare_retry(task["task_id"])


if __name__ == "__main__":
    unittest.main()
