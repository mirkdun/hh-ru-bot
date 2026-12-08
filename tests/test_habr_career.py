import json
import os
import subprocess
import sys
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO_ROOT)

from bot.habr_browser import _is_habr_url, extract_response_entries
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
        self.assertIn("non-Java automation", fit["reasons"][0])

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


if __name__ == "__main__":
    unittest.main()
