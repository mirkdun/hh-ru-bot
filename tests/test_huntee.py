import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import yaml

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

from bot.huntee import collect_vacancies, detail_priority, normalize_application, normalize_vacancy
from bot.huntee_browser import _is_huntee_url, respond_vacancy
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
            "match_score": 91.5,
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
        self.assertEqual(item["matchScore"], 92)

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

        nested = normalize_application({"id": "app2", "vacancy": {"id": "vac2", "title": "QA", "company_name": "Nested"}, "status": "new"})
        self.assertEqual(nested["company"], "Nested")
        self.assertEqual(nested["title"], "QA")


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

    def test_detail_priority_deprioritizes_applied_vacancies(self):
        raw = {"id": "vac1", "job_title": "QA Automation Java", "work_format": ["remote"], "description": "Java API"}
        normal = detail_priority(raw, "QA", self.cfg())
        applied = detail_priority(raw, "QA", self.cfg(), applied_ids={"vac1"})
        self.assertGreater(normal[0], applied[0])
        self.assertEqual(applied[0], -1000)

    def test_detail_limit_prefers_stronger_vacancy(self):
        class TwoVacancies:
            def api(self, method, path, params=None, body=None):
                if path == "/vacancies/candidates/list":
                    return {
                        "status": 200,
                        "ok": True,
                        "data": {
                            "total": 2,
                            "items": [
                                {"id": "weak", "job_title": "Junior QA", "work_format": ["remote"], "company": {"name": "Weak"}},
                                {"id": "strong", "job_title": "QA Automation Java", "work_format": ["remote"], "company": {"name": "Strong"}, "tags": ["Java"]},
                            ],
                        },
                    }
                if path.startswith("/vacancies/candidates/"):
                    return {"status": 200, "ok": True, "data": {"description": "Java API testing", "requirements": "Java PostgreSQL"}}
                return {"status": 404, "ok": False, "data": None}

        cfg = self.cfg()
        cfg["platforms"]["huntee"]["search"]["detail_pause_seconds"] = 0
        cfg["platforms"]["huntee"]["search"]["search_pause_seconds"] = 0
        result = collect_vacancies(TwoVacancies(), cfg, detail_limit=1)
        self.assertEqual(result["unique_vacancies"], 2)
        self.assertEqual(len(result["approved"]), 1)
        self.assertEqual(result["approved"][0]["id"], "strong")

    def test_detail_budget_skips_only_uncached_vacancies(self):
        class InlinePlusRemoteDetail:
            def api(self, method, path, params=None, body=None):
                if path == "/vacancies/candidates/list":
                    return {
                        "status": 200,
                        "ok": True,
                        "data": {
                            "total": 3,
                            "items": [
                                {"id": "remote-detail", "job_title": "Senior QA Automation Java", "work_format": ["remote"], "company": {"name": "Remote"}, "tags": ["Java"]},
                                {"id": "uncached-after-limit", "job_title": "Senior QA Automation Java", "work_format": ["remote"], "company": {"name": "Uncached"}, "tags": ["Java"]},
                                {
                                    "id": "inline",
                                    "job_title": "QA Engineer",
                                    "work_format": ["remote"],
                                    "description": "Manual testing",
                                    "requirements": "Test documentation",
                                    "company": {"name": "Inline"},
                                },
                            ],
                        },
                    }
                if path.startswith("/vacancies/candidates/"):
                    return {"status": 200, "ok": True, "data": {"description": "Java API testing", "requirements": "Java PostgreSQL"}}
                return {"status": 404, "ok": False, "data": None}

        cfg = self.cfg()
        cfg["platforms"]["huntee"]["search"]["detail_pause_seconds"] = 0
        cfg["platforms"]["huntee"]["search"]["search_pause_seconds"] = 0
        result = collect_vacancies(InlinePlusRemoteDetail(), cfg, detail_limit=1)
        self.assertEqual([item["id"] for item in result["approved"]], ["remote-detail"])
        self.assertEqual([item["id"] for item in result["review"]], ["inline"])
        all_ids = {item["id"] for bucket in ("approved", "review", "skipped") for item in result[bucket]}
        self.assertNotIn("uncached-after-limit", all_ids)


class HunteeAdapterLogicTest(unittest.TestCase):
    def test_match_score_is_used_only_for_same_resume(self):
        item = {"resume_id": "resume-1", "match_score": 91}
        self.assertEqual(huntee_adapter._match_score_for_resume(item, "resume-1"), 91)
        self.assertIsNone(huntee_adapter._match_score_for_resume(item, "resume-2"))
        self.assertIsNone(huntee_adapter._match_score_for_resume({"match_score": 91}, "resume-1"))

    def test_empty_company_stop_pattern_still_applies(self):
        cfg = {"filter": {"stop_company_patterns": ["^$"], "stop_title_patterns": [], "stop_description_patterns": []}}
        self.assertIn("стоп-компания", hard_filter({"name": "QA", "company": ""}, cfg))

    def test_respond_maps_status_409_to_already_without_error_code(self):
        class AlreadySession:
            def api(self, method, path, params=None, body=None):
                return {"status": 409, "ok": False, "data": None, "textTail": "conflict"}

        result = respond_vacancy(AlreadySession(), "vac1", "letter", "resume1")
        self.assertEqual(result["status"], "already")

    def test_respond_maps_429_to_rate_limited(self):
        class RateLimitedSession:
            def api(self, method, path, params=None, body=None):
                return {"status": 429, "ok": False, "data": {"code": "TOO_MANY_REQUESTS"}, "textTail": "rate limit already exceeded"}

        result = respond_vacancy(RateLimitedSession(), "vac1", "letter", "resume1")
        self.assertEqual(result["status"], "rate_limited")

    def test_respond_rounds_fractional_match_score_like_frontend(self):
        class CaptureSession:
            def api(self, method, path, params=None, body=None):
                self.body = body
                return {"status": 200, "ok": True, "data": {"id": "app1"}, "textTail": ""}

        session = CaptureSession()
        respond_vacancy(session, "vac1", "letter", "resume1", match_score=91.5)
        self.assertEqual(session.body["match_score"], 92)
        self.assertIsInstance(session.body["match_score"], int)

    def test_respond_timeout_is_uncertain_and_counts_against_batch_limit(self):
        class TimeoutSession:
            def api(self, method, path, params=None, body=None):
                return {"status": None, "ok": False, "data": None, "error": "TimeoutError: The operation was aborted", "textTail": ""}

        result = respond_vacancy(TimeoutSession(), "vac1", "letter", "resume1")
        self.assertEqual(result["status"], "uncertain")

        class TimeoutBatchSession:
            def is_logged_in(self):
                return True

            def close(self):
                pass

            def api(self, method, path, params=None, body=None):
                if path == "/applications/last-resume":
                    return {"status": 404, "ok": False, "data": None, "textTail": ""}
                if path == "/profiles/candidate/resumes":
                    return {"status": 200, "ok": True, "data": [{"id": "resume1"}], "textTail": ""}
                return {"status": None, "ok": False, "data": None, "error": "TimeoutError: The operation was aborted", "textTail": ""}

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as fh:
            json.dump([
                {"id": "vac1", "letter": "letter", "name": "QA 1"},
                {"id": "vac2", "letter": "letter", "name": "QA 2"},
            ], fh)
            approved_path = fh.name
        try:
            stdout = io.StringIO()
            with tempfile.TemporaryDirectory() as outdir, unittest.mock.patch.object(huntee_adapter, "OUT_DIR", outdir), unittest.mock.patch.object(huntee_adapter, "HunteeSession", return_value=TimeoutBatchSession()), unittest.mock.patch.object(huntee_adapter.time, "sleep"), contextlib.redirect_stdout(stdout):
                huntee_adapter.op_respond({"confirm": True, "approved": approved_path, "max": 1})
            payload = json.loads(stdout.getvalue())
        finally:
            os.unlink(approved_path)
        self.assertEqual(payload["created"], 1)
        self.assertEqual(payload["sent"], 0)
        self.assertEqual(len(payload["results"]), 1)
        self.assertEqual(payload["results"][0]["result"], "uncertain")

    def test_configured_letters_fit_huntee_limit(self):
        with open(os.path.join(REPO_ROOT, "config.yaml"), encoding="utf-8") as fh:
            cfg = yaml.safe_load(fh)
        for letter in cfg["letters"]:
            self.assertLessEqual(len(letter["text"]), huntee_adapter.MAX_COVER_LETTER_CHARS, letter["id"])

    def test_validate_approved_rejects_overlong_huntee_letter(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as fh:
            json.dump([{"id": "vac1", "letter": "x" * 501}], fh)
            path = fh.name
        try:
            validated, error = huntee_adapter._validate_approved(path)
        finally:
            os.unlink(path)
        self.assertIsNone(validated)
        self.assertIn("500-char limit", error)

    def test_prepare_company_limit_ignores_case_and_whitespace(self):
        candidates = {
            "approved": [
                {"id": f"vac{index}", "name": "QA", "company": company, "letter": "letter", "fit": {"score": 10}}
                for index, company in enumerate(["Example", "example", " EXAMPLE  ", "Example"], 1)
            ]
        }
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False) as fh:
            json.dump(candidates, fh)
            source = fh.name
        output = source + ".out"
        try:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                huntee_adapter.op_prepare({"max": 4, "source": source, "output": output})
            payload = json.loads(stdout.getvalue())
        finally:
            os.unlink(source)
            if os.path.exists(output):
                os.unlink(output)
        self.assertEqual(payload["prepared"], 3)
        self.assertEqual(payload["skipped"][0]["reason"], "company limit 3")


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

    def test_collect_rejects_string_queries(self):
        proc = self.run_adapter({"op": "collect", "queries": "QA"})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("queries", proc.stdout)

    def test_numeric_guards_reject_bools(self):
        for payload in ({"op": "collect", "max_pages": True}, {"op": "prepare", "max": True}, {"op": "audit", "max_pages": True}):
            proc = self.run_adapter(payload)
            self.assertEqual(proc.returncode, 1, payload)
            self.assertIn("invalid arguments", proc.stdout)


if __name__ == "__main__":
    unittest.main()
