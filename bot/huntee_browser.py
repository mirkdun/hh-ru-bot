"""Операции Huntee в авторизованной вкладке Chrome через существующую CDP-сессию."""
import json
import math
from urllib.parse import urlencode, urlparse

CDP_URL = "http://localhost:29229"
HUNTEE_HOME = "https://huntee.ru/home"
API_BASE = "/api/v1"


class HunteeBrowserError(RuntimeError):
    pass


def _is_huntee_url(url):
    try:
        parsed = urlparse(url or "")
    except Exception:
        return False
    return parsed.scheme == "https" and parsed.hostname == "huntee.ru"


def _load_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:
        raise HunteeBrowserError(f"playwright unavailable: {exc}") from exc
    return sync_playwright


class HunteeSession:
    def __init__(self):
        sync_playwright = _load_playwright()
        self._pw = sync_playwright().start()
        try:
            self.browser = self._pw.chromium.connect_over_cdp(CDP_URL)
            self.context = self.browser.contexts[0]
            self.page = self._get_huntee_page()
        except Exception:
            self.close()
            raise

    def _get_huntee_page(self):
        for pg in self.context.pages:
            if _is_huntee_url(pg.url):
                return pg
        page = self.context.new_page()
        page.goto(HUNTEE_HOME, wait_until="domcontentloaded", timeout=30000)
        return page

    def access_token(self):
        try:
            return self.page.evaluate("() => localStorage.getItem('accessToken') || ''")
        except Exception:
            return ""

    def is_logged_in(self):
        if not self.access_token():
            return False
        result = self.api("GET", "/profiles/candidate/me")
        # 200 — профиль есть; 404 — пользователь авторизован, но ещё не прошёл первичный setup.
        return result.get("status") in (200, 404)

    def refresh(self):
        """Обновляет access token штатным endpoint Huntee через refresh-cookie браузера."""
        if not _is_huntee_url(self.page.url):
            return False
        try:
            result = self.page.evaluate(
                """async () => {
                    const response = await fetch('/api/v1/profiles/candidate/auth/refresh', {
                      method: 'POST', credentials: 'include', headers: {'Accept': 'application/json'}
                    });
                    const text = await response.text();
                    let data = null;
                    try { data = text ? JSON.parse(text) : null; } catch (_) {}
                    const token = data && (data.access_token || data.accessToken);
                    if (response.ok && token) {
                      localStorage.setItem('accessToken', token);
                      const expiresIn = Number(data.expires_in || 900);
                      localStorage.setItem('accessTokenExpiresAt', String(Date.now() + expiresIn * 1000));
                    }
                    return {status: response.status, ok: response.ok && !!token};
                }"""
            )
            return bool(result.get("ok"))
        except Exception:
            return False

    def api(self, method, path, params=None, body=None, timeout_ms=20000, _retry=True):
        """Same-origin вызов API Huntee с bearer-токеном из авторизованной вкладки."""
        if not _is_huntee_url(self.page.url):
            return {"status": None, "ok": False, "error": "not a huntee.ru tab", "data": None, "textTail": ""}
        query = ""
        if params:
            clean = {key: value for key, value in params.items() if value is not None and value != ""}
            for key, value in list(clean.items()):
                if isinstance(value, (list, tuple)):
                    clean[key] = ",".join(str(x) for x in value if x not in (None, ""))
                elif isinstance(value, bool):
                    clean[key] = "true" if value else "false"
            if clean:
                query = "?" + urlencode(clean)
        url = API_BASE + path + query
        try:
            result = self.page.evaluate(
                """async ({method, url, body, timeoutMs}) => {
                    const token = localStorage.getItem('accessToken') || '';
                    const headers = {'Accept': 'application/json'};
                    if (token) headers['Authorization'] = `Bearer ${token}`;
                    const init = {method, credentials: 'include', headers, signal: AbortSignal.timeout(timeoutMs)};
                    if (!['GET', 'HEAD'].includes(method.toUpperCase())) {
                      init.headers['Content-Type'] = 'application/json';
                      init.body = JSON.stringify(body || {});
                    }
                    const response = await fetch(url, init);
                    const text = await response.text();
                    let data = null;
                    try { data = text ? JSON.parse(text) : null; } catch (_) {}
                    return {status: response.status, ok: response.ok, url: response.url, data, textTail: text.slice(-1200)};
                }""",
                {"method": method.upper(), "url": url, "body": body, "timeoutMs": timeout_ms},
            )
            if result.get("status") == 401 and _retry and self.refresh():
                return self.api(method, path, params=params, body=body, timeout_ms=timeout_ms, _retry=False)
            return result
        except Exception as exc:
            return {"status": None, "ok": False, "error": str(exc), "data": None, "textTail": ""}

    def close(self):
        try:
            self._pw.stop()
        except Exception:
            pass


def _error_text(result):
    chunks = [str(result.get("textTail") or "")]
    data = result.get("data")
    if isinstance(data, (dict, list)):
        chunks.append(json.dumps(data, ensure_ascii=False))
    return "\n".join(chunks).lower()


def _error_code(result):
    data = result.get("data")
    if isinstance(data, dict):
        if data.get("code"):
            return str(data["code"])
        error = data.get("error")
        if isinstance(error, dict) and error.get("code"):
            return str(error["code"])
    return ""


def list_resumes(session):
    """Возвращает резюме кандидата наилучшим доступным способом."""
    result = session.api("GET", "/profiles/candidate/resumes")
    if not result.get("ok"):
        return [], result
    data = result.get("data")
    if isinstance(data, list):
        return data, result
    if isinstance(data, dict):
        for key in ("items", "data", "resumes"):
            value = data.get(key)
            if isinstance(value, list):
                return value, result
    return [], result


def choose_resume_id(session, configured_id=None):
    """Выбирает резюме для отклика без изменения профиля пользователя."""
    if configured_id:
        return str(configured_id), {"source": "configured"}
    last = session.api("GET", "/applications/last-resume")
    if last.get("ok") and isinstance(last.get("data"), dict):
        containers = [last["data"]]
        if isinstance(last["data"].get("data"), dict):
            containers.append(last["data"]["data"])
        for container in containers:
            for key in ("resume_id", "id"):
                if container.get(key):
                    return str(container[key]), {"source": "last_application"}
    resumes, result = list_resumes(session)
    for resume in resumes:
        if isinstance(resume, dict) and resume.get("id"):
            return str(resume["id"]), {"source": "first_resume"}
    return None, {"source": "none", "status": result.get("status"), "detail": result.get("textTail")}


def respond_vacancy(session, vacancy_id, letter, resume_id, match_score=None):
    """Создаёт отклик Huntee одним POST `/v1/applications`.

    Схема тела повторяет текущий frontend Huntee: vacancy_id, resume_id,
    video_response_key, match_score и необязательное cover_letter.
    """
    vacancy_id = str(vacancy_id)
    if isinstance(match_score, bool) or not isinstance(match_score, (int, float)) or not math.isfinite(match_score):
        match_score = None
    else:
        # Frontend отправляет округлённый целый match_percent, а не исходное дробное значение.
        match_score = math.floor(match_score + 0.5)
    payload = {
        "vacancy_id": vacancy_id,
        "resume_id": str(resume_id),
        "video_response_key": None,
        "match_score": match_score,
    }
    if letter and letter.strip():
        payload["cover_letter"] = letter.strip()
    result = session.api("POST", "/applications", body=payload)
    status = result.get("status")
    code = _error_code(result)
    text = _error_text(result)
    if status in (401, 403) or code in {"UNAUTHORIZED", "UNAUTHENTICATED", "AUTH_UNAUTHORIZED", "AUTH_INVALID_TOKEN", "INVALID_TOKEN", "EXPIRED_TOKEN"}:
        return {"status": "auth_required", "detail": f"HTTP {status} {code}".strip()}
    if status == 404 or code in {"VACANCY_NOT_FOUND", "VACANCY_NOT_APPLICABLE", "VACANCY_NOT_ACCEPTING_APPLICATIONS"}:
        return {"status": "no_form", "detail": "vacancy endpoint not found or not accepting applications"}
    if status == 429 or code == "TOO_MANY_REQUESTS":
        return {"status": "rate_limited", "detail": f"HTTP {status}: platform rate limit"}
    if status == 409 or code in {"ALREADY_APPLIED", "APPLICATION_ALREADY_EXISTS", "ALREADY_EXISTS"} or "already" in text or "уже" in text:
        return {"status": "already", "detail": "application already exists"}
    if code.startswith("VIDEO_"):
        return {"status": "questions_required", "detail": f"video response required: {code}"}
    if code == "RESUME_NOT_FOUND":
        return {"status": "resume_required", "detail": code}
    if "captcha" in text or "recaptcha" in text:
        return {"status": "captcha_required", "detail": "captcha required by platform"}
    if status is None:
        detail = str(result.get("error") or "")[:240]
        if any(marker in detail.lower() for marker in ("timeout", "abort", "network", "failed to fetch")):
            return {"status": "uncertain", "detail": f"request result unknown: {detail}"}
    if not result.get("ok"):
        detail = code or (result.get("textTail") or result.get("error") or "")[:240]
        return {"status": "error", "detail": f"HTTP {status}: {detail}"}
    data = result.get("data")
    application_id = None
    if isinstance(data, dict):
        application_id = data.get("id") or data.get("application_id")
        if not application_id and isinstance(data.get("data"), dict):
            application_id = data["data"].get("id") or data["data"].get("application_id")
    return {"status": "ok", "detail": "sent with cover letter", "applicationId": str(application_id or "")}
