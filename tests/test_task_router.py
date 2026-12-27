import unittest

from backend.task_router import route_task


class TaskRouterTests(unittest.TestCase):
    def test_greeting_uses_fast_path(self):
        route = route_task("Привет")
        self.assertEqual(route.execution, "fast")
        self.assertEqual(route.specialist_id, "fast")
        self.assertIn("Чем займёмся", route.fast_response)

    def test_thanks_uses_fast_path(self):
        route = route_task("Большое спасибо!")
        self.assertEqual(route.execution, "fast")
        self.assertEqual(route.fast_response, "Пожалуйста! Обращайся.")

    def test_calculator_uses_safe_fast_path(self):
        route = route_task("Сколько будет 12 * (8 + 2)?")
        self.assertEqual(route.execution, "fast")
        self.assertEqual(route.fast_response, "Результат: **120**")

    def test_division_by_zero_falls_back_to_primary(self):
        route = route_task("Сколько будет 10 / 0?")
        self.assertEqual(route.execution, "primary")

    def test_general_question_uses_primary_model(self):
        route = route_task("Объясни, чем локальная модель отличается от облачной.")
        self.assertEqual(route.execution, "primary")
        self.assertEqual(route.specialist_id, "consultant")

    def test_general_request_does_not_enable_knowledge_base(self):
        route = route_task("Составь универсальный офисный чек-лист.")
        self.assertFalse(route.use_knowledge)

    def test_explicit_knowledge_request_enables_rag(self):
        route = route_task("Найди в базе знаний наш регламент по работе с документами.")
        self.assertTrue(route.use_knowledge)

    def test_internal_domain_question_enables_rag(self):
        route = route_task("Объясни, что в наших материалах сказано про GTIN.")
        self.assertTrue(route.use_knowledge)

    def test_negative_domain_mentions_do_not_enable_rag(self):
        route = route_task(
            "Составь чек-лист. Не упоминай маркировку, Data Matrix, GTIN, "
            "ГИС МТ, ЭДО и не добавляй отраслевые требования."
        )
        self.assertFalse(route.use_knowledge)

    def test_explicit_negative_instruction_to_skip_knowledge_base(self):
        route = route_task("Не ищи в базе знаний; дай общий ответ.")
        self.assertFalse(route.use_knowledge)

    def test_writer_is_selected_internally(self):
        route = route_task("Составь универсальную инструкцию в Word.")
        self.assertEqual(route.execution, "primary")
        self.assertEqual(route.specialist_id, "writer")

    def test_analyst_is_selected_internally(self):
        route = route_task("Сравни два решения и проанализируй риски.")
        self.assertEqual(route.specialist_id, "analyst")

    def test_exact_small_intents_remain_fast_inside_existing_history(self):
        route = route_task(
            "Спасибо",
            history=[{"role": "user", "content": "Привет"}],
        )
        self.assertEqual(route.execution, "fast")
        self.assertEqual(route.fast_response, "Пожалуйста! Обращайся.")

    def test_context_dependent_request_uses_primary_with_history(self):
        route = route_task(
            "А теперь сравни это с облачным вариантом.",
            history=[{"role": "user", "content": "Мы обсуждали локальную модель."}],
        )
        self.assertEqual(route.execution, "primary")

    def test_attachments_disable_fast_path(self):
        route = route_task(
            "Привет",
            attachments=[{"name": "note.txt", "content": "text"}],
        )
        self.assertEqual(route.execution, "primary")


if __name__ == "__main__":
    unittest.main()
