import unittest

import alpha_agent


class AgentPlanTests(unittest.TestCase):
    def test_accepts_respond_plan(self):
        plan = alpha_agent.parse_plan('{"action":"respond"}')
        self.assertEqual(plan, alpha_agent.AgentPlan("respond"))

    def test_accepts_bounded_web_search_plan(self):
        plan = alpha_agent.parse_plan(
            '{"action":"search_web","query":"  وضعیت فناوری  "}'
        )
        self.assertEqual(plan, alpha_agent.AgentPlan("search_web", "وضعیت فناوری"))

    def test_rejects_unknown_action_and_extra_fields(self):
        self.assertIsNone(alpha_agent.parse_plan('{"action":"shell"}'))
        self.assertIsNone(alpha_agent.parse_plan(
            '{"action":"search_web","query":"x","command":"rm -rf /"}'
        ))

    def test_executes_at_most_one_allowlisted_tool(self):
        calls = []
        outputs = iter([
            '{"action":"search_web","query":"آب و هوا"}',
            "نتیجه بررسی شد."
        ])

        def generate(prompt):
            calls.append(prompt)
            return next(outputs)

        searched = []
        def search(query):
            searched.append(query)
            return "نتایج عمومی"

        answer = alpha_agent.run_agent(
            "هدف کاربر", "زمینه", generate, search
        )
        self.assertEqual(searched, ["آب و هوا"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(answer, "نتیجه بررسی شد.")

    def test_invalid_plan_falls_back_to_direct_generation(self):
        calls = []
        def generate(prompt):
            calls.append(prompt)
            return "پاسخ نهایی"

        answer = alpha_agent.run_agent("هدف", "زمینه", generate)
        self.assertEqual(answer, "پاسخ نهایی")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
