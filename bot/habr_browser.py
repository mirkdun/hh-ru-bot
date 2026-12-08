"""Операции Habr Career в авторизованной вкладке Chrome через существующую CDP-сессию."""
import json
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

CDP_URL = "http://localhost:29229"
HABR_HOME = "https://career.habr.com/vacancies"
RESPONSES_URL = "https://career.habr.com/responses"
API_FRONTEND = "/api/frontend"
API_FRONTEND_V1 = "/api/frontend_v1"


class HabrBrowserError(RuntimeError):
    pass


def _is_habr_url(url):
    try:
        parsed = urlparse(url or "")
    except Exception:
        return False
    return parsed.scheme == "https" and parsed.hostname == "career.habr.com"


def _load_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise HabrBrowserError(f"playwright unavailable: {exc}") from exc
    return sync_playwright


class HabrSession:
    def __init__(self):
        sync_playwright = _load_playwright()
        self._pw = sync_playwright().start()
        try:
            self.browser = self._pw.chromium.connect_over_cdp(CDP_URL)
            self.context = self.browser.contexts[0]
            self.page = self._get_habr_page()
        except Exception:
            self.close()
            raise

    def _get_habr_page(self):
        for pg in self.context.pages:
            if _is_habr_url(pg.url):
                return pg
        page = self.context.new_page()
        page.goto(HABR_HOME, wait_until="domcontentloaded", timeout=30000)
        return page

    def is_logged_in(self):
        try:
            if not _is_habr_url(self.page.url):
                self.page.goto(HABR_HOME, wait_until="domcontentloaded", timeout=30000)
            return bool(self.page.evaluate("() => !!(window.app && window.app.isUserLoggedIn)"))
        except Exception:
            return False

    def api(self, method, path, fields=None, timeout_ms=20000):
        """Same-origin вызов frontend API внутри авторизованной вкладки Habr Career."""
        fields = fields or {}
        if not _is_habr_url(self.page.url):
            return {"status": None, "ok": False, "error": "not a career.habr.com tab", "data": None, "textTail": ""}
        try:
            return self.page.evaluate(
                """async ({method, path, fields}) => {
                    const token = document.querySelector('meta[name="csrf-token"]')?.content || '';
                    const init = {
                      method,
                      credentials: 'same-origin',
                      headers: {'Accept': 'application/json', 'X-CSRF-Token': token}
                    };
                    if (!['GET', 'HEAD'].includes(method.toUpperCase())) {
                      const fd = new FormData();
                      for (const [key, value] of Object.entries(fields || {})) {
                        if (value !== undefined && value !== null) fd.append(key, String(value));
                      }
                      init.body = fd;
                    }
                    const response = await fetch(path, init);
                    const text = await response.text();
                    let data = null;
                    try { data = JSON.parse(text); } catch (_) {}
                    return {status: response.status, ok: response.ok, url: response.url, data, textTail: text.slice(-1200)};
                }""",
                {"method": method.upper(), "path": path, "fields": fields},
            )
        except Exception as exc:
            return {"status": None, "ok": False, "error": str(exc), "data": None, "textTail": ""}

    def fetch_html(self, path):
        if not _is_habr_url(self.page.url):
            return {"status": None, "url": "", "html": "", "error": "not a career.habr.com tab"}
        try:
            return self.page.evaluate(
                """async (path) => {
                    const r = await fetch(path, {credentials: 'same-origin', headers: {'Accept': 'text/html'}});
                    return {status: r.status, url: r.url, html: await r.text()};
                }""",
                path,
            )
        except Exception as exc:
            return {"status": None, "url": "", "html": "", "error": str(exc)}

    def close(self):
        try:
            self._pw.stop()
        except Exception:
            pass


def _walk_objects(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk_objects(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk_objects(value)


def _find_response_id(data):
    if not isinstance(data, (dict, list)):
        return None
    for obj in _walk_objects(data):
        if not isinstance(obj, dict):
            continue
        response = obj.get("response")
        if isinstance(response, dict) and response.get("id"):
            return str(response["id"])
        if obj.get("kind") in ("response", "vacancy_response", "user") and obj.get("id"):
            return str(obj["id"])
    if isinstance(data, dict):
        response = data.get("response")
        if isinstance(response, dict) and response.get("id"):
            return str(response["id"])
    return None


def _error_text(result):
    chunks = [str(result.get("textTail") or "")]
    data = result.get("data")
    if isinstance(data, (dict, list)):
        chunks.append(json.dumps(data, ensure_ascii=False))
    return "\n".join(chunks).lower()


def response_strategy(session, vacancy_id):
    return session.api("GET", f"{API_FRONTEND_V1}/vacancies/{vacancy_id}/responses_strategy")


def respond_vacancy(session, vacancy_id, letter):
    """Создаёт отклик Habr Career и затем добавляет сопроводительное письмо.

    Интерфейс платформы сам использует двухшаговый сценарий: сначала создаётся отклик,
    затем в него добавляется поле письма `body`. Если PATCH не удался, отклик уже мог
    быть создан, поэтому статус `letter_failed` отделяется от чистой отправки.
    """
    vacancy_id = str(vacancy_id)
    strategy_result = response_strategy(session, vacancy_id)
    strategy_data = strategy_result.get("data") if isinstance(strategy_result, dict) else None
    strategy = (strategy_data or {}).get("strategy") if isinstance(strategy_data, dict) else None
    prescreening_id = (strategy_data or {}).get("prescreeningId") if isinstance(strategy_data, dict) else None
    if prescreening_id or strategy in {"prescreening", "required_prescreening"}:
        return {"status": "questions_required", "detail": f"prescreening strategy={strategy}", "strategy": strategy_data}

    created = session.api("POST", f"{API_FRONTEND}/vacancies/{vacancy_id}/responses", {})
    status = created.get("status")
    text = _error_text(created)
    if status in (401, 403):
        return {"status": "auth_required", "detail": f"HTTP {status}", "strategy": strategy_data}
    if status == 404:
        return {"status": "no_form", "detail": "response endpoint not found", "strategy": strategy_data}
    if status == 429 or "чаще, чем" in text or "too many requests" in text:
        return {"status": "rate_limited", "detail": "platform response rate limit", "strategy": strategy_data}
    if "captcha" in text or "recaptcha" in text or "g-recaptcha" in text:
        return {"status": "captcha_required", "detail": "captcha required by platform", "strategy": strategy_data}
    if "already" in text or "уже отклик" in text or "уже отправ" in text:
        return {"status": "already", "detail": "application already exists", "strategy": strategy_data}
    if not created.get("ok"):
        return {
            "status": "error",
            "detail": f"create HTTP {status}: {(created.get('textTail') or created.get('error') or '')[:240]}",
            "strategy": strategy_data,
        }

    response_id = _find_response_id(created.get("data"))
    if not response_id:
        return {
            "status": "uncertain",
            "detail": "response created but id not found; not retried to avoid duplicates",
            "create": created.get("data"),
            "strategy": strategy_data,
        }

    patched = session.api(
        "PATCH",
        f"{API_FRONTEND}/vacancies/{vacancy_id}/responses/{response_id}",
        {"body": letter},
    )
    patch_text = _error_text(patched)
    if "captcha" in patch_text or "recaptcha" in patch_text or "g-recaptcha" in patch_text:
        return {"status": "captcha_required", "detail": "captcha while adding letter", "responseId": response_id}
    if not patched.get("ok"):
        return {
            "status": "letter_failed",
            "detail": f"response {response_id} created, letter patch HTTP {patched.get('status')}",
            "responseId": response_id,
        }

    return {"status": "ok", "detail": "sent with cover letter", "responseId": response_id, "strategy": strategy_data}


def extract_response_entries(data):
    """Извлекает отклики пользователя из embedded state Habr Career наилучшим доступным способом.

    Точная схема `/responses` доступна только после авторизации и может меняться.
    Парсер принимает как вложенные объекты `vacancy`, так и плоские поля `vacancyId`,
    а наличие письма определяет по `message`/`body`.
    """
    entries_by_id = {}
    for obj in _walk_objects(data):
        if not isinstance(obj, dict):
            continue
        vacancy = obj.get("vacancy") if isinstance(obj.get("vacancy"), dict) else None
        vacancy_id = None
        title = None
        company = None
        if vacancy:
            vacancy_id = vacancy.get("id") or vacancy.get("vacancyId")
            title = vacancy.get("title") or vacancy.get("name")
            comp = vacancy.get("company")
            if isinstance(comp, dict):
                company = comp.get("title") or comp.get("name")
        vacancy_id = vacancy_id or obj.get("vacancyId") or obj.get("vacancy_id")
        if not vacancy_id:
            continue
        key = str(vacancy_id)
        message = obj.get("message") or obj.get("body") or ""
        message_html = obj.get("messageHtml") or ""
        entry = {
            "vacancyId": key,
            "title": title or obj.get("title"),
            "company": company,
            "responseId": obj.get("id") or obj.get("responseId"),
            "publishedAt": obj.get("publishedAt") or obj.get("createdAt"),
            "hasCoverLetter": bool((message or "").strip() or (message_html or "").strip()),
            "keys": sorted(obj.keys())[:30],
        }
        if key not in entries_by_id:
            entries_by_id[key] = entry
            continue
        existing = entries_by_id[key]
        for field in ("title", "company", "responseId", "publishedAt"):
            if not existing.get(field) and entry.get(field):
                existing[field] = entry[field]
        existing["hasCoverLetter"] = bool(existing.get("hasCoverLetter") or entry.get("hasCoverLetter"))
        if len(entry.get("keys") or []) > len(existing.get("keys") or []):
            existing["keys"] = entry["keys"]
    return list(entries_by_id.values())


def extract_response_entries_from_html(html):
    """Извлекает отклики из server-rendered таблицы `/responses`.

    Таблица не раскрывает ни id отклика, ни текст письма, поэтому эти поля
    остаются пустыми; для дедупликации достаточно vacancy id, названия и компании.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    entries = []
    for row in soup.find_all("tr"):
        link = row.find("a", href=re.compile(r"^/vacancies/\d+"))
        if not link:
            continue
        match = re.search(r"/vacancies/(\d+)", link.get("href") or "")
        if not match:
            continue
        company_link = row.select_one(".comapny a") or row.select_one(".company a")
        created = row.select_one(".created_at")
        status = row.select_one(".status")
        entries.append(
            {
                "vacancyId": match.group(1),
                "title": link.get_text(" ", strip=True),
                "company": company_link.get_text(" ", strip=True) if company_link else None,
                "responseId": None,
                "publishedAt": created.get_text(" ", strip=True) if created else None,
                "status": status.get_text(" ", strip=True) if status else None,
                "hasCoverLetter": None,
                "keys": ["responses_html_row"],
            }
        )
    return entries


def merge_response_entry(existing, incoming):
    """Объединяет HTML-строку отклика с более богатой embedded-записью."""
    for field in ("title", "company", "responseId", "publishedAt", "status"):
        if not existing.get(field) and incoming.get(field):
            existing[field] = incoming[field]
    if existing.get("hasCoverLetter") is None and incoming.get("hasCoverLetter") is not None:
        existing["hasCoverLetter"] = incoming.get("hasCoverLetter")
    existing_keys = list(existing.get("keys") or [])
    for key in incoming.get("keys") or []:
        if key not in existing_keys:
            existing_keys.append(key)
    existing["keys"] = existing_keys
    return existing
