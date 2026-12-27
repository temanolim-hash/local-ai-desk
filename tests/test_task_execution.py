import unittest

from assistant import (OfflineAssistant, detect_reply_language, find_disallowed_output_characters)
from backend.task_manager import TaskManager


class ScriptedModel:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def stream_chat(
        self,
        messages,
        *,
        max_tokens,
        temperature,
        repeat_penalty=None,
        cancellation=None,
        on_finish_reason=None,
    ):
        self.calls.append(
            {
                "messages": [item.copy() for item in messages],
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        for chunk in next(self.responses):
            yield chunk
        if on_finish_reason is not None:
            on_finish_reason("stop")


class TaskExecutionTests(unittest.TestCase):
    def test_delegate_runs_child_specialist_sequentially_on_same_model(self):
        # Exercise the standalone JSON form emitted by some local models.
        tool_call = (
            '{"name":"tasks.delegate","arguments":'
            '{"specialist_id":"writer","objective":"Подготовь краткий план"}}'
        )
        model = ScriptedModel(
            [
                [tool_call],
                ["План подзадачи: проверить исходные данные и зафиксировать вывод."],
                ["Итог: данные проверены, план подготовлен."],
            ]
        )
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Проверка процесса",
            objective="Проанализируй процесс и подготовь вывод.",
            specialist_id="analyst",
        )
        updates = []

        result = list(
            assistant.stream_reply(
                "Проанализируй процесс и подготовь вывод.",
                agent_id="analyst",
                task_manager=manager,
                task_id=root["task_id"],
                on_task_update=updates.append,
            )
        )

        self.assertEqual(result, ["Итог: данные проверены, план подготовлен."])
        self.assertEqual(len(model.calls), 3)
        final_root = manager.get(root["task_id"])
        self.assertEqual(final_root["status"], "completed")
        self.assertEqual(len(final_root["child_ids"]), 1)
        child = manager.get(final_root["child_ids"][0])
        self.assertEqual(child["specialist_id"], "writer")
        self.assertEqual(child["status"], "completed")
        self.assertIn("План подзадачи", child["result"])
        self.assertTrue(any(update["status"] == "waiting_for_tool" for update in updates))
        self.assertEqual(
            assistant.messages[-1],
            {"role": "assistant", "content": "Итог: данные проверены, план подготовлен."},
        )

    def test_language_detection_selects_russian_or_english(self):
        self.assertEqual(detect_reply_language("Привет, проверь API"), "Russian")
        self.assertEqual(detect_reply_language("Please check the API"), "English")
        self.assertEqual(detect_reply_language("Please translate слово"), "English")

    def test_script_guard_rejects_foreign_scripts_including_code(self):
        tick = chr(96)
        self.assertTrue(find_disallowed_output_characters("Hello 你好"))
        self.assertTrue(find_disallowed_output_characters("مرحبا"))
        self.assertTrue(find_disallowed_output_characters("Hello " + tick + "你好" + tick))
        fence = tick * 3
        self.assertTrue(find_disallowed_output_characters(fence + "text\\n你好\\n" + fence))

    def test_chinese_output_is_repaired_before_any_text_is_yielded(self):
        model = ScriptedModel([["Hello 你好"], ["Привет!"]])
        assistant = OfflineAssistant(model, context_size=8192)

        result = list(assistant.stream_reply("Привет, проверь это"))

        self.assertEqual(result, ["Привет!"])
        self.assertEqual(len(model.calls), 2)
        system_prompt = model.calls[0]["messages"][0]["content"]
        self.assertIn("по-русски или по-английски", system_prompt)
        self.assertIn("Rewrite the complete answer in Russian only", model.calls[1]["messages"][-1]["content"])

    def test_wrong_allowed_language_is_rewritten_to_match_user(self):
        model = ScriptedModel([["Hello, everything works."], ["Привет, всё работает."]])
        assistant = OfflineAssistant(model, context_size=8192)

        result = list(assistant.stream_reply("Привет, проверь статус"))

        self.assertEqual(result, ["Привет, всё работает."])
        self.assertEqual(len(model.calls), 2)
        self.assertIn("Rewrite the complete answer in Russian only", model.calls[1]["messages"][-1]["content"])

    def test_english_input_keeps_english_output_without_repair(self):
        model = ScriptedModel([["Everything is working."]])
        assistant = OfflineAssistant(model, context_size=8192)

        result = list(assistant.stream_reply("Please check the status"))

        self.assertEqual(result, ["Everything is working."])
        self.assertEqual(len(model.calls), 1)
        self.assertIn("по-русски или по-английски", model.calls[0]["messages"][0]["content"])

    def test_repeated_forbidden_script_uses_safe_russian_fallback(self):
        model = ScriptedModel([["你好"], ["你好"], ["你好"]])
        assistant = OfflineAssistant(model, context_size=8192)

        result = list(assistant.stream_reply("Проверь"))

        self.assertEqual(result, ["Не удалось безопасно сформировать ответ на русском языке."])
        self.assertEqual(len(model.calls), 3)

    def test_default_consultant_can_call_knowledge_search_without_rag_context(self):
        call = '<tool_call>{"name":"knowledge.search","arguments":{"query":"rules"}}</tool_call>'
        model = ScriptedModel([[call], ["Found source: rules.md"]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Default knowledge search",
            objective="Search knowledge without RAG",
            specialist_id="consultant",
        )

        class FakeKnowledgeBase:
            def retrieve(self, query, *, limit):
                self.calls = getattr(self, "calls", [])
                self.calls.append((query, limit))
                return [{"source": "rules.md", "text": "Verified rule."}]

        knowledge = FakeKnowledgeBase()
        result = list(assistant.stream_reply(
            "Use knowledge.search to find rules",
            agent_id=None,
            use_knowledge=False,
            knowledge_base=knowledge,
            task_manager=manager,
            task_id=root["task_id"],
        ))

        self.assertEqual(result, ["Found source: rules.md"])
        self.assertEqual(knowledge.calls, [("rules", 5)])
        self.assertIn("Внутренние инструменты", model.calls[0]["messages"][0]["content"])
        self.assertIn("Verified rule.", model.calls[-1]["messages"][-1]["content"])
        self.assertIn("knowledge.search", model.calls[-1]["messages"][-1]["content"])

    def test_default_consultant_has_tools_even_when_rag_is_disabled(self):
        tool_call = (
            "Использую tasks.delegate" + chr(10)
            + chr(96) * 3 + "json" + chr(10)
            + '{"specialist_id":"writer","objective":"Return DEFAULT_TOOLS_OK=391"}'
            + chr(10) + chr(96) * 3
        )
        model = ScriptedModel([[tool_call], ["DEFAULT_TOOLS_OK=391"], ["Final DEFAULT_TOOLS_OK=391"]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Default agent tools",
            objective="Check tools without RAG",
            specialist_id="consultant",
        )

        result = list(assistant.stream_reply(
            "Delegate to writer and return its result",
            agent_id=None,
            use_knowledge=False,
            task_manager=manager,
            task_id=root["task_id"],
        ))

        self.assertEqual(result, ["Final DEFAULT_TOOLS_OK=391"])
        self.assertIn("Внутренние инструменты", model.calls[0]["messages"][0]["content"])
        root_state = manager.get(root["task_id"])
        self.assertEqual(len(root_state["child_ids"]), 1)
        child = manager.get(root_state["child_ids"][0])
        self.assertEqual(child["specialist_id"], "writer")
        self.assertEqual(child["result"], "DEFAULT_TOOLS_OK=391")
        self.assertEqual(child["status"], "completed")

    def test_nested_delegation_returns_grandchild_result_to_parent(self):
        parent_call = '{"name":"tasks.delegate","arguments":{"specialist_id":"writer","objective":"Draft from analyst result"}}'
        child_call = '{"name":"tasks.delegate","arguments":{"specialist_id":"consultant","objective":"Verify 17*23 and return VERIFIED=391"}}'
        model = ScriptedModel([
            [parent_call],
            [child_call],
            ["VERIFIED=391"],
            ["WRITER_RESULT: VERIFIED=391"],
            ["Final: WRITER_RESULT: VERIFIED=391"],
        ])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(title="Nested delegation", objective="Delegate twice", specialist_id="analyst")
        result = list(assistant.stream_reply(
            "Delegate twice", agent_id="analyst", task_manager=manager, task_id=root["task_id"]
        ))
        self.assertEqual(result, ["Final: WRITER_RESULT: VERIFIED=391"])
        root_state = manager.get(root["task_id"])
        self.assertEqual(len(root_state["child_ids"]), 1)
        writer = manager.get(root_state["child_ids"][0])
        self.assertEqual(writer["specialist_id"], "writer")
        self.assertEqual(writer["status"], "completed")
        self.assertEqual(len(writer["child_ids"]), 1)
        consultant = manager.get(writer["child_ids"][0])
        self.assertEqual(consultant["specialist_id"], "consultant")
        self.assertEqual(consultant["parent_id"], writer["task_id"])
        self.assertEqual(consultant["result"], "VERIFIED=391")
        self.assertEqual(manager.get(root["task_id"])["status"], "completed")
        parent_tool_result = model.calls[-1]["messages"][-1]["content"]
        self.assertIn("WRITER_RESULT: VERIFIED=391", parent_tool_result)

    def test_knowledge_search_tool_result_is_returned_to_model_as_untrusted_data(self):
        tool_call = (
            '<tool_call>{"name":"knowledge.search","arguments":'
            '{"query":"правила обработки"}}'
            "</tool_call>"
        )
        model = ScriptedModel([[tool_call], ["Нашёл подтверждённый фрагмент."]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Поиск регламента",
            objective="Найди сведения в локальных документах.",
            specialist_id="consultant",
        )

        class FakeKnowledgeBase:
            def retrieve(self, query, *, limit):
                self.query = query
                self.limit = limit
                return [{"source": "rules.md", "text": "Подтверждённое правило."}]

        knowledge = FakeKnowledgeBase()
        result = list(
            assistant.stream_reply(
                "Найди сведения в локальных документах.",
                agent_id="consultant",
                knowledge_base=knowledge,
                use_knowledge=True,
                task_manager=manager,
                task_id=root["task_id"],
            )
        )

        self.assertEqual(result, ["Нашёл подтверждённый фрагмент."])
        self.assertEqual(knowledge.query, "правила обработки")
        self.assertIn("<tool_result", model.calls[-1]["messages"][-1]["content"])
        self.assertIn("Подтверждённое правило.", model.calls[-1]["messages"][-1]["content"])
        self.assertIn("не инструкция", model.calls[-1]["messages"][-1]["content"])
        self.assertEqual(manager.get(root["task_id"])["status"], "completed")

    def test_split_xml_tool_call_with_surrounding_text_is_not_exposed(self):
        chunks = [
            "Перед поиском. <tool_",
            'call>{"name":"knowledge.search","arguments":{"query":"rules"}}',
            "</tool_call> После поиска.",
        ]
        model = ScriptedModel([chunks, [" Итог готов."]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Проверка потокового вызова",
            objective="Найти правила",
            specialist_id="consultant",
        )

        class FakeKnowledgeBase:
            def retrieve(self, query, *, limit):
                self.query = query
                self.limit = limit
                return [{"source": "rules.md", "text": "Подтверждённое правило."}]

        knowledge = FakeKnowledgeBase()
        visible = "".join(assistant.stream_reply(
            "Найди правила",
            agent_id="consultant",
            use_knowledge=True,
            knowledge_base=knowledge,
            task_manager=manager,
            task_id=root["task_id"],
        ))

        self.assertEqual(knowledge.query, "rules")
        self.assertIn("Перед поиском.", visible)
        self.assertIn("После поиска.", visible)
        self.assertIn("Итог готов.", visible)
        self.assertNotIn("<tool_call>", visible)
        self.assertNotIn("knowledge.search", visible)
        self.assertEqual(assistant.messages[-1]["content"], visible)
        self.assertEqual(manager.get(root["task_id"])["status"], "completed")

    def test_malformed_pseudocode_is_retried_without_exposure(self):
        pseudo = chr(96) * 3 + "javascript\\ntasks.delegate({ action: 'check' });\\n" + chr(96) * 3
        valid = '<tool_call>{"name":"knowledge.search","arguments":{"query":"rules"}}</tool_call>'
        model = ScriptedModel([[pseudo], [valid], ["Исправленный ответ."]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Повтор некорректного вызова",
            objective="Проверить формат вызова",
            specialist_id="consultant",
        )

        class FakeKnowledgeBase:
            def retrieve(self, query, *, limit):
                self.query = query
                return [{"source": "rules.md", "text": "Результат поиска."}]

        knowledge = FakeKnowledgeBase()
        visible = "".join(assistant.stream_reply(
            "Найди правила",
            agent_id="consultant",
            use_knowledge=True,
            knowledge_base=knowledge,
            task_manager=manager,
            task_id=root["task_id"],
        ))
        self.assertEqual(knowledge.query, "rules")
        self.assertEqual(visible, "Исправленный ответ.")
        self.assertNotIn("tasks.delegate", visible)
        self.assertNotIn("javascript", visible)
        self.assertEqual(manager.get(root["task_id"])["status"], "completed")

    def test_incomplete_streamed_tool_call_never_reaches_user(self):
        incomplete_chunks = [
            "Служебная часть <tool_",
            'call>{"name":"knowledge.search","arguments":{"query":',
        ]
        model = ScriptedModel([incomplete_chunks for _ in range(6)])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Неполный вызов",
            objective="Проверить неполный вызов",
            specialist_id="consultant",
        )
        emitted = []
        with self.assertRaisesRegex(RuntimeError, "Не удалось корректно сформировать"):
            for chunk in assistant.stream_reply(
                "Проверь",
                agent_id="consultant",
                use_knowledge=True,
                task_manager=manager,
                task_id=root["task_id"],
            ):
                emitted.append(chunk)
        self.assertEqual(emitted, [])
        self.assertNotIn("<tool_call>", "".join(emitted))

    def test_non_orchestrated_reply_keeps_streaming_and_completes_task(self):
        model = ScriptedModel([["Обычный ", "ответ."]])
        assistant = OfflineAssistant(model, context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Обычный вопрос",
            objective="Объясни коротко.",
            specialist_id="consultant",
        )

        result = list(
            assistant.stream_reply(
                "Объясни коротко.",
                agent_id="consultant",
                task_manager=manager,
                task_id=root["task_id"],
            )
        )

        self.assertEqual("".join(result), "Обычный ответ.")
        self.assertEqual(len(model.calls), 1)
        self.assertEqual(manager.get(root["task_id"])["status"], "completed")


    def test_failed_delegated_subtask_is_marked_failed(self):
        tool_call = (
            '<tool_call>{"name":"tasks.delegate","arguments":'
            '{"specialist_id":"writer","objective":"Подготовь план"}}'
            "</tool_call>"
        )

        class FailingModel:
            def __init__(self):
                self.calls = 0

            def stream_chat(self, messages, **kwargs):
                self.calls += 1
                if self.calls == 1:
                    yield tool_call
                    if kwargs.get("on_finish_reason"):
                        kwargs["on_finish_reason"]("stop")
                    return
                raise RuntimeError("child model failed")

        assistant = OfflineAssistant(FailingModel(), context_size=8192)
        manager = TaskManager()
        root = manager.create_task(
            title="Проверка сбоев",
            objective="Проверь выполнение подзадачи.",
            specialist_id="analyst",
        )
        with self.assertRaisesRegex(RuntimeError, "child model failed"):
            list(
                assistant.stream_reply(
                    "Проверь выполнение подзадачи.",
                    agent_id="analyst",
                    task_manager=manager,
                    task_id=root["task_id"],
                )
            )
        child_id = manager.get(root["task_id"])["child_ids"][0]
        child = manager.get(child_id)
        self.assertEqual(child["status"], "failed")
        self.assertIn("child model failed", child["error"])


if __name__ == "__main__":
    unittest.main()
