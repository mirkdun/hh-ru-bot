import importlib.util
import json
import os
import subprocess
import sys
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

from bot.huntee import collect_vacancies, normalize_application, normalize_vacancy
from bot.huntee_browser import _is_huntee_url
from bot.platform_rules import hard_filter

_adapter_spec = importlib.util.spec_from_file_location("huntee_adapter", os.path.join(REPO_ROOT, "tools", "huntee", "huntee.py"))
huntee_adapter = importlib.util.module_from_spec(_adapter_spec)
_adapter_spec.loader.exec_module(huntee_adapter)


class HunteeNormalizeTest(unittest.TestCase):
    def raw(self):
        return {
            "id": "7f0e4f4d-1234-4abc-9def-111111111111",
            "job_title": "QA Automation Java",
            "grade": "senior",
            "salary_value_first": 220000,
            "salary_currency_code": "RUB",
            "salary_payment_type": "before_taxes",
            "work_format": ["remote"],
            "work_type": "full_time",
            "country": "RUS",
            "city": "Москва",
            "published_at": "2026-12-07T10:00:00+03:00",
            "description": "Тестирование backend API",
            "responsibilities": "Автотесты REST API",
            "requirements": "Java, REST Assured, PostgreSQL",
            "conditions": "Удалённая работа",
            "tags": ["Java", "PostgreSQL"],
            "company": {"id": "c1", "name": "Example", "trade_mark": "Example"},
            "match_score": 91,
        }

    def test_normalize_vacancy(self):
        item = normalize_vacancy(self.raw(), query="QA Java")
        self.assertEqual(item["platform"], "huntee")
        self.assertEqual(item["name"], "QA Automation Java")
        self.assertEqual(item["company"], "Example")
        self.assertTrue(item["remoteWork"])
        self.assertEqual(item["compensation"]["from"], 220000)
        self.assertEqual(item["keySkills"], ["Java", "PostgreSQL"])
        self.assertIn("REST Assured", item["description"])
        self.assertEqual(item["matchScore"], 91)

    def test_company_aliases_exact_stop_and_stable_display(self):
        raw = self.raw()
        raw["company"] = {"trade_mark": "RT-soft", "name": "Ростелеком"}
        item = normalize_vacancy(raw)
        self.assertEqual(item["company"], "RT-soft")
        self.assertEqual(item["companyAliases"], ["RT-soft", "Ростелеком"])
        cfg = {"filter": {"stop_company_patterns": ["(?i)^Ростелеком$"], "stop_title_patterns": [], "stop_description_patterns": []}}
        self.assertIn("стоп-компания", hard_filter(item, cfg))

        raw_without_legal = self.raw()
        raw_without_legal["company"] = {"trade_mark": "RT-soft"}
        self.assertEqual(normalize_vacancy(raw_without_legal)["company"], item["company"])

    def test_huntee_url_requires_exact_host(self):
        self.assertTrue(_is_huntee_url("https://huntee.ru/home"))
        self.assertFalse(_is_huntee_url("https://evil.example/huntee.ru"))
        self.assertFalse(_is_huntee_url("https://huntee.ru.evil.example/"))
        self.assertFalse(_is_huntee_url("http://huntee.ru/home"))

    def test_normalize_application(self):
        entry = normalize_application(
            {
                "id": "app1",
                "vacancy_id": "vac1",
                "vacancy_title": "QA",
                "company_name": "Example",
                "status": "read",
                "chat_id": "chat1",
                "created_at": "2026-12-07",
                "cover_letter": "letter",
            }
        )
        self.assertEqual(entry["vacancyId"], "vac1")
        self.assertTrue(entry["hasCoverLetter"])
        self.assertEqual(entry["status"], "read")


class FakeSession:
    def api(self, method, path, params=None, body=None):
        if path == "/vacancies/candidates/list":
            return {
                "status": 200,
                "ok": True,
                "data": {
                    "total": 1,
                    "items": [
                        {
                            "id": "vac1",
                            "job_title": "QA Automation Java",
                            "grade": "middle_plus",
                            "work_format": ["remote"],
                            "work_type": "full_time",
                            "description": "Backend API testing",
                            "requirements": "Java REST API PostgreSQL",
                            "tags": ["Java"],
                            "company": {"name": "Example"},
                        }
                    ],
                },
            }
        return {"status": 404, "ok": False, "data": None}


class HunteeCollectTest(unittest.TestCase):
    def cfg(self):
        return {
            "filter": {"stop_title_patterns": ["(?i)junior"], "stop_company_patterns": ["(?i)ростелеком"], "stop_description_patterns": []},
            "letters": [{"match": [], "text": "letter"}],
            "platforms": {"huntee": {"search": {"queries": ["QA"], "remote": True}}},
        }

    def test_collect_uses_authenticated_api_and_approves_java_qa(self):
        result = collect_vacancies(FakeSession(), self.cfg())
        self.assertEqual(result["unique_vacancies"], 1)
        self.assertEqual(len(result["approved"]), 1)
        self.assertEqual(result["approved"][0]["id"], "vac1")
        self.assertEqual(result["approved"][0]["letter"], "letter")

    def test_collect_marks_non_remote_as_skipped(self):
        class NonRemote(FakeSession):
            def api(self, method, path, params=None, body=None):
                result = super().api(method, path, params=params, body=body)
                if path == "/vacancies/candidates/list":
                    result["data"]["items"][0]["work_format"] = ["office"]
                return result

        result = collect_vacancies(NonRemote(), self.cfg())
        self.assertEqual(len(result["approved"]), 0)
        self.assertEqual(len(result["skipped"]), 1)

    def test_collect_checks_legal_company_name_behind_trademark(self):
        class StopCompany(FakeSession):
            def api(self, method, path, params=None, body=None):
                result = super().api(method, path, params=params, body=body)
                if path == "/vacancies/candidates/list":
                    result["data"]["items"][0]["company"] = {"trade_mark": "RT-soft", "name": "Ростелеком"}
                return result

        result = collect_vacancies(StopCompany(), self.cfg())
        self.assertEqual(len(result["approved"]), 0)
        self.assertEqual(len(result["skipped"]), 1)
        self.assertIn("стоп-компания", result["skipped"][0]["reason"])

    def test_collect_uses_configured_page_size(self):
        class RecordingSession(FakeSession):
            def __init__(self):
                self.seen_params = []

            def api(self, method, path, params=None, body=None):
                self.seen_params.append(dict(params or {}))
                return super().api(method, path, params=params, body=body)

        cfg = self.cfg()
        cfg["platforms"]["huntee"]["search"]["page_size"] = 7
        session = RecordingSession()
        collect_vacancies(session, cfg)
        self.assertEqual(session.seen_params[0]["page_size"], 7)


class HunteeAdapterLogicTest(unittest.TestCase):
    def test_match_score_is_used_only_for_same_resume(self):
        item = {"resume_id": "resume-1", "match_score": 91}
        self.assertEqual(huntee_adapter._match_score_for_resume(item, "resume-1"), 91)
        self.assertIsNone(huntee_adapter._match_score_for_resume(item, "resume-2"))
        self.assertIsNone(huntee_adapter._match_score_for_resume({"match_score": 91}, "resume-1"))

    def test_empty_company_stop_pattern_still_applies(self):
        cfg = {"filter": {"stop_company_patterns": ["^$"], "stop_title_patterns": [], "stop_description_patterns": []}}
        self.assertIn("стоп-компания", hard_filter({"name": "QA", "company": ""}, cfg))


class AdapterGuardTest(unittest.TestCase):
    def run_adapter(self, payload):
        return subprocess.run(
            [sys.executable, os.path.join("tools", "huntee", "huntee.py"), json.dumps(payload)],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def test_invalid_op(self):
        proc = self.run_adapter({"op": "bogus"})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("invalid arguments", proc.stdout)

    def test_respond_requires_confirm(self):
        proc = self.run_adapter({"op": "respond", "approved": "x.json", "max": 1})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("confirm", proc.stdout)


if __name__ == "__main__":
    unittest.main()
