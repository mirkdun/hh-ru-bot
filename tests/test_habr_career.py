import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

from bot.habr_browser import _is_habr_url, extract_response_entries, extract_response_entries_from_html, merge_response_entry
from bot.habr_career import detail_priority, embedded_state, normalize_vacancy, parse_vacancy_detail
from bot.platform_rules import categorize_vacancy, hard_filter, profile_fit


def page_with_state(state):
    return (
        "<html><head></head><body><script type=\"application/json\">"
        + json.dumps(state, ensure_ascii=False)
        + "</script></body></html>"
    )


class PlatformRulesTest(unittest.TestCase):
    def cfg(self):
        return {
            "filter": {
                "stop_company_patterns": ["(?i)ростелеком", "(?i)ак\\s*барс"],
                "stop_title_patterns": ["(?i)junior|стаж[её]р"],
                "stop_description_patterns": [],
                "exclude_companies": [],
                "salary_min": None,
            },
            "letters": [{"id": "default", "match": [], "text": "letter"}],
        }

    def test_stop_company_is_hard_filter(self):
        vacancy = {"name": "QA Engineer", "company": "Ростелеком", "description": "Java API"}
        self.assertIn("стоп-компания", hard_filter(vacancy, self.cfg()))

    def test_russian_autotest_developer_java_is_qa_role(self):
        vacancy = {
            "name": "Разработчик автоматизированных тестов на Java",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java", "JUnit"],
        }
        fit = profile_fit(vacancy)
        self.assertEqual(fit["decision"], "approve")

    def test_backend_python_developer_is_non_qa_rejection(self):
        vacancy = {
            "name": "Backend Python Developer",
            "description": "Django PostgreSQL",
            "keySkills": ["Python"],
        }
        fit = profile_fit(vacancy)
        self.assertEqual(fit["decision"], "reject")
        self.assertIn("developer role, not QA", fit["reasons"])

    def test_developer_in_test_platform_is_qa_role(self):
        vacancy = {
            "name": "Java Developer in Test — Test Automation Platform",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java", "JUnit"],
        }
        fit = profile_fit(vacancy)
        self.assertNotEqual(fit["decision"], "reject")

    def test_java_test_platform_developer_is_not_qa_role(self):
        vacancy = {
            "name": "Java-разработчик платформы автоматизированных тестов",
            "description": "Java Spring PostgreSQL",
            "keySkills": ["Java", "Spring"],
        }
        fit = profile_fit(vacancy)
        self.assertEqual(fit["decision"], "reject")
        self.assertIn("developer role, not QA", fit["reasons"])

    def test_java_api_profile_is_approved(self):
        vacancy = {
            "name": "Инженер по автоматизации тестирования Java",
            "company": "IBS",
            "description": "REST API, PostgreSQL, Kafka, backend testing",
            "keySkills": ["Java"],
            "divisions": ["Инженер по автоматизации тестирования"],
        }
        fit = profile_fit(vacancy)
        self.assertEqual(fit["decision"], "approve")
        self.assertGreaterEqual(fit["score"], 5)

    def test_python_only_title_is_rejected(self):
        vacancy = {"name": "QA Automation Python", "description": "pytest, python", "keySkills": ["Python"]}
        self.assertEqual(profile_fit(vacancy)["decision"], "reject")

    def test_junior_qualification_is_hard_filtered(self):
        vacancy = {"name": "Automation QA (Java)", "qualification": "Junior", "company": "Example"}
        self.assertIn("стоп-роль", hard_filter(vacancy, self.cfg()))

    def test_mobile_title_is_rejected(self):
        vacancy = {"name": "AQA Java Engineer (Mobile)", "description": "Java API"}
        self.assertEqual(profile_fit(vacancy)["decision"], "reject")

    def test_aqa_java_role_is_approved(self):
        vacancy = {
            "name": "Senior AQA Java Engineer",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "approve")

    def test_qaa_java_role_is_approved(self):
        vacancy = {
            "name": "QAA на Java",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java", "Selenide"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "approve")

    def test_non_java_automation_stack_goes_to_review_despite_java_backend(self):
        vacancy = {
            "name": "QA Automation",
            "description": "Платформа на Java, Spring Boot, Kafka. Требуется JavaScript/TypeScript и Playwright для API-автотестов",
            "keySkills": ["TypeScript", "Playwright"],
            "divisions": ["Инженер по автоматизации тестирования"],
        }
        fit = profile_fit(vacancy)
        self.assertEqual(fit["decision"], "review")
        self.assertTrue(any("non-Java automation" in reason for reason in fit["reasons"]))

    def test_automation_developer_without_qa_division_is_rejected(self):
        vacancy = {
            "name": "Automation Developer",
            "description": "Разработка внутренних сервисов, Python API",
            "keySkills": ["Python"],
            "divisions": ["Бэкенд разработчик"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "reject")

    def test_testing_skill_alone_does_not_approve_non_qa_title(self):
        vacancy = {
            "name": "Преподаватель IT дисциплин, тренер, эксперт",
            "description": "Java PostgreSQL Kafka CI/CD, банковские проекты",
            "keySkills": ["Java", "Автоматизация тестирования"],
            "divisions": ["Архитектор программного обеспечения"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "review")

    def test_autotest_developer_in_testing_division_is_not_rejected(self):
        vacancy = {
            "name": "Разработчик автотестов на Java",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java"],
            "divisions": ["Тестирование"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "approve")

    def test_developer_with_testing_skill_is_rejected(self):
        vacancy = {
            "name": "Java Developer",
            "description": "Java REST API PostgreSQL",
            "keySkills": ["Java", "Автоматизация тестирования"],
            "divisions": ["Бэкенд разработчик"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "reject")

    def test_software_developer_in_test_is_qa_role(self):
        vacancy = {"name": "Software Developer in Test", "description": "Java REST API", "keySkills": ["Java"]}
        self.assertEqual(profile_fit(vacancy)["decision"], "approve")

    def test_java_developer_is_rejected(self):
        vacancy = {
            "name": "Java Developer",
            "description": "Java REST API PostgreSQL Kafka, writing unit tests",
            "keySkills": ["Java"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "reject")

    def test_stack_match_without_qa_role_goes_to_review(self):
        vacancy = {
            "name": "Backend Java Engineer",
            "description": "Java REST API PostgreSQL Kafka",
            "keySkills": ["Java"],
        }
        self.assertEqual(profile_fit(vacancy)["decision"], "review")

    def test_detail_priority_deprioritizes_applied_vacancy(self):
        cfg = self.cfg()
        qa = {"id": 1, "title": "QA Automation Java", "remoteWork": True, "skills": [{"title": "Java"}]}
        self.assertLess(detail_priority(qa, "QA", cfg, applied_ids={"1"})[0], -999)

    def test_detail_priority_prefers_lower_scored_qa_over_non_qa_review(self):
        cfg = self.cfg()
        qa = {"id": 1, "title": "QA инженер", "remoteWork": True, "divisions": [{"title": "Тестирование"}]}
        devops = {
            "id": 2,
            "title": "DevOps инженер",
            "remoteWork": True,
            "skills": [{"title": "CI/CD"}, {"title": "Kubernetes"}, {"title": "PostgreSQL"}],
        }
        self.assertGreater(detail_priority(qa, "QA", cfg), detail_priority(devops, "QA", cfg))

    def test_detail_priority_prefers_qa_over_developer(self):
        cfg = self.cfg()
        qa = {"id": 1, "title": "QA Automation Java", "remoteWork": True, "skills": [{"title": "Java"}]}
        dev = {"id": 2, "title": "Java Developer", "remoteWork": True, "skills": [{"title": "Java"}]}
        self.assertGreater(detail_priority(qa, "QA", cfg), detail_priority(dev, "QA", cfg))

    def test_categorize_adds_letter(self):
        vacancy = {
            "name": "QA Automation Java",
            "company": "Example",
            "description": "REST API PostgreSQL",
            "keySkills": ["Java"],
        }
        bucket, item = categorize_vacancy(vacancy, self.cfg())
        self.assertEqual(bucket, "approved")
        self.assertEqual(item["letter"], "letter")


class HabrParsingTest(unittest.TestCase):
    def test_parse_detail_and_normalize(self):
        state = {
            "vacancy": {
                "id": 1000170229,
                "href": "/vacancies/1000170229",
                "title": "QA Automation Java",
                "remoteWork": True,
                "salary": {"from": 200000, "to": 250000, "currency": "RUR", "formatted": "от 200 000 ₽"},
                "company": {"id": 1, "title": "Example"},
                "skills": [{"title": "Java"}],
                "divisions": [{"title": "Инженер по автоматизации тестирования"}],
                "publishedDate": {"date": "2026-12-01T13:52:57+03:00"},
                "description": "<p>REST API и <strong>PostgreSQL</strong></p>",
            }
        }
        raw = parse_vacancy_detail(page_with_state(state))
        item = normalize_vacancy({"id": 1000170229}, detail=raw, query="QA Java")
        self.assertEqual(item["id"], "1000170229")
        self.assertEqual(item["company"], "Example")
        self.assertEqual(item["keySkills"], ["Java"])
        self.assertIn("REST API", item["description"])
        self.assertTrue(item["remoteWork"])
        self.assertEqual(item["url"], "https://career.habr.com/vacancies/1000170229")

    def test_embedded_state_requires_json(self):
        with self.assertRaises(Exception):
            embedded_state("<html><body>no state</body></html>")

    def test_habr_url_requires_exact_host(self):
        self.assertTrue(_is_habr_url("https://career.habr.com/vacancies"))
        self.assertFalse(_is_habr_url("https://evil.example/career.habr.com"))
        self.assertFalse(_is_habr_url("https://career.habr.com.evil.example/"))
        self.assertFalse(_is_habr_url("http://career.habr.com/vacancies"))

    def test_extract_response_entries_nested_vacancy(self):
        state = {
            "responses": {
                "list": [
                    {
                        "id": 77,
                        "message": "cover letter",
                        "vacancy": {"id": 123, "title": "QA", "company": {"title": "Example"}},
                    }
                ]
            }
        }
        entries = extract_response_entries(state)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["vacancyId"], "123")
        self.assertTrue(entries[0]["hasCoverLetter"])

    def test_extract_response_entries_from_responses_html(self):
        html = """
        <table><tr>
          <td><div class="title"><a href="/vacancies/1000170229">QA Automation</a></div>
          <div class="meta"><span class="label">Компания: </span><span class="comapny"><a href="/companies/example">Example</a></span></div></td>
          <td class="mq-not-mobile created_at">08.12.2026</td><td><div class="status is_new">Не прочитано</div></td>
        </tr></table>
        """
        entries = extract_response_entries_from_html(html)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["vacancyId"], "1000170229")
        self.assertEqual(entries[0]["company"], "Example")
        self.assertIsNone(entries[0]["hasCoverLetter"])

    def test_merge_response_entry_preserves_embedded_letter_state(self):
        html_entry = {"vacancyId": "123", "hasCoverLetter": None, "keys": ["responses_html_row"]}
        embedded_entry = {"vacancyId": "123", "hasCoverLetter": False, "responseId": 55, "keys": ["id"]}
        merge_response_entry(html_entry, embedded_entry)
        self.assertFalse(html_entry["hasCoverLetter"])
        self.assertEqual(html_entry["responseId"], 55)
        self.assertIn("responses_html_row", html_entry["keys"])
        self.assertIn("id", html_entry["keys"])


class AdapterGuardTest(unittest.TestCase):
    def run_adapter(self, payload):
        return subprocess.run(
            [sys.executable, os.path.join("tools", "habr-career", "habr_career.py"), json.dumps(payload)],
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

    def test_prepare_skips_non_java_automation_review_without_explicit_ids(self):
        candidate = {
            "id": "999001",
            "name": "QA Automation",
            "company": "Example",
            "url": "https://career.habr.com/vacancies/999001",
            "letter": "letter",
            "fit": {"score": 9, "reasons": ["possible non-Java automation stack: TypeScript/JavaScript"]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "candidates.json")
            output = os.path.join(tmp, "approved.json")
            with open(source, "w", encoding="utf-8") as fh:
                json.dump({"approved": [], "review": [candidate]}, fh)
            proc = self.run_adapter({"op": "prepare", "max": 1, "include_review": True, "source": source, "output": output})
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["prepared"], 0)
            self.assertEqual(result["skipped"][0]["reason"], "possible non-Java automation stack")

    def test_prepare_allows_explicit_review_id_override(self):
        candidate = {
            "id": "999002",
            "name": "QA Engineer",
            "company": "Example",
            "url": "https://career.habr.com/vacancies/999002",
            "letter": "letter",
            "fit": {"score": 7, "reasons": ["possible non-Java automation stack: TypeScript/JavaScript"]},
        }
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "candidates.json")
            output = os.path.join(tmp, "approved.json")
            with open(source, "w", encoding="utf-8") as fh:
                json.dump({"approved": [], "review": [candidate]}, fh)
            proc = self.run_adapter({"op": "prepare", "max": 1, "ids": ["999002"], "source": source, "output": output})
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["ids"], ["999002"])

    def test_prepare_allows_explicit_skipped_id_and_generates_letter(self):
        candidate = {
            "id": "999003",
            "name": "Automation QA (Java)",
            "company": "Example",
            "url": "https://career.habr.com/vacancies/999003",
            "keySkills": ["Java"],
            "reason": "junior filter",
            "stage": "hard_filter",
        }
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "candidates.json")
            output = os.path.join(tmp, "approved.json")
            with open(source, "w", encoding="utf-8") as fh:
                json.dump({"approved": [], "review": [], "skipped": [candidate]}, fh)
            proc = self.run_adapter({"op": "prepare", "max": 1, "ids": ["999003"], "source": source, "output": output})
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["ids"], ["999003"])
            self.assertIn("Владимир Елагин", json.load(open(output, encoding="utf-8"))[0]["letter"])

    def test_prepare_explicit_id_never_allows_non_qa_developer(self):
        candidate = {
            "id": "999005",
            "name": "Automation Developer",
            "company": "Example",
            "url": "https://career.habr.com/vacancies/999005",
            "keySkills": ["Python"],
            "divisions": ["Бэкенд разработчик"],
            "reason": "developer role",
            "stage": "profile_fit",
        }
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "candidates.json")
            output = os.path.join(tmp, "approved.json")
            with open(source, "w", encoding="utf-8") as fh:
                json.dump({"approved": [], "review": [], "skipped": [candidate]}, fh)
            proc = self.run_adapter({"op": "prepare", "max": 1, "ids": ["999005"], "source": source, "output": output})
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["prepared"], 0)
            self.assertEqual(result["skipped"][0]["reason"], "developer role, not QA")

    def test_prepare_explicit_id_never_overrides_stop_company(self):
        candidate = {
            "id": "999004",
            "name": "Automation QA (Java)",
            "company": "Ростелеком",
            "url": "https://career.habr.com/vacancies/999004",
            "keySkills": ["Java"],
            "reason": "stop-company",
            "stage": "hard_filter",
        }
        with tempfile.TemporaryDirectory() as tmp:
            source = os.path.join(tmp, "candidates.json")
            output = os.path.join(tmp, "approved.json")
            with open(source, "w", encoding="utf-8") as fh:
                json.dump({"approved": [], "review": [], "skipped": [candidate]}, fh)
            proc = self.run_adapter({"op": "prepare", "max": 1, "ids": ["999004"], "source": source, "output": output})
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = json.loads(proc.stdout)
            self.assertEqual(result["prepared"], 0)
            self.assertEqual(result["skipped"][0]["reason"], "stop-company")


if __name__ == "__main__":
    unittest.main()
