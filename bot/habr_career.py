"""Сбор и разбор публичных вакансий Habr Career.

Коллектор использует только публичные страницы вакансий. Он не авторизуется,
не отправляет отклики и делает консервативные паузы между чтением карточек.
"""
import json
import time
from datetime import datetime
from html import unescape
from urllib.parse import urlencode

import requests
from bs4 import BeautifulSoup

from bot.platform_rules import categorize_vacancy

BASE_URL = "https://career.habr.com"
USER_AGENT = "Mozilla/5.0 (compatible; hh-ru-bot research collector)"


class HabrCareerError(RuntimeError):
    pass


def fetch_html(url, timeout=20, retries=2):
    last = None
    for attempt in range(retries + 1):
        try:
            response = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
                timeout=timeout,
            )
            if response.status_code == 200 and response.text:
                return response.text
            last = HabrCareerError(f"HTTP {response.status_code} for {url}")
        except Exception as exc:
            last = HabrCareerError(str(exc))
        if attempt < retries:
            time.sleep(0.7 * (attempt + 1))
    raise last or HabrCareerError(f"fetch failed for {url}")


def embedded_state(html):
    soup = BeautifulSoup(html, "html.parser")
    for script in soup.find_all("script", {"type": "application/json"}):
        raw = script.string or script.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise HabrCareerError("embedded application/json state not found")


def strip_html(html):
    if not html:
        return ""
    return BeautifulSoup(unescape(html), "html.parser").get_text(" ", strip=True)


def search_url(query, page=1, remote=True, order="date"):
    params = {"q": query, "page": page, "sort": order}
    if remote:
        params["remote"] = "true"
    return f"{BASE_URL}/vacancies?{urlencode(params)}"


def parse_search_page(html):
    data = embedded_state(html)
    vacancies = data.get("vacancies") or {}
    return vacancies.get("list") or [], vacancies.get("meta") or {}


def _titles(items):
    return [item.get("title") for item in (items or []) if isinstance(item, dict) and item.get("title")]


def normalize_vacancy(raw, detail=None, query=None):
    detail = detail or {}
    source = {**raw, **detail}
    salary = source.get("salary") or {}
    company = source.get("company") or {}
    vacancy_id = str(source.get("id") or "").strip()
    href = source.get("href") or f"/vacancies/{vacancy_id}"
    locations = _titles(source.get("locations"))
    location = source.get("location")
    if isinstance(location, dict):
        location = location.get("title")
    if not location and locations:
        location = ", ".join(locations)
    published = source.get("publishedDate") or {}
    qualification = source.get("qualification")
    if isinstance(qualification, dict):
        qualification = qualification.get("title")
    return {
        "platform": "habr_career",
        "id": vacancy_id,
        "name": source.get("title"),
        "company": company.get("title") or source.get("companyTitle"),
        "companyId": str(company.get("id") or ""),
        "url": href if href.startswith("http") else BASE_URL + href,
        "description": strip_html(source.get("description")),
        "compensation": {
            "from": salary.get("from"),
            "to": salary.get("to"),
            "currency": salary.get("currency"),
            "gross": salary.get("gross"),
            "formatted": salary.get("formatted"),
            "noCompensation": not bool(salary.get("formatted") or salary.get("from") or salary.get("to")),
        },
        "area": location,
        "remoteWork": bool(source.get("remoteWork")),
        "employment": source.get("employment") or source.get("employmentType"),
        "qualification": qualification,
        "keySkills": _titles(source.get("skills")),
        "divisions": _titles(source.get("divisions")),
        "publicationTimeIso": published.get("date") if isinstance(published, dict) else None,
        "externalLink": source.get("externalLink"),
        "query": query,
    }


def parse_vacancy_detail(html):
    data = embedded_state(html)
    raw = data.get("vacancy")
    if not isinstance(raw, dict):
        raise HabrCareerError("vacancy object not found in embedded state")
    return raw


def vacancy_detail(vacancy_id, timeout=20):
    html = fetch_html(f"{BASE_URL}/vacancies/{vacancy_id}", timeout=timeout)
    return parse_vacancy_detail(html)



def detail_priority(raw, query, cfg, remote=True, applied_ids=None):
    """Лёгкий приоритет карточки для детального чтения без дополнительных запросов."""
    normalized = normalize_vacancy(raw, query=query)
    if applied_ids and normalized.get("id") in {str(x) for x in applied_ids}:
        return (-1000, normalized.get("publicationTimeIso") or "")
    bucket, enriched = categorize_vacancy(normalized, cfg)
    if remote and normalized.get("remoteWork") is False:
        bucket = "skipped"
    fit = enriched.get("fit") or {}
    score = fit.get("score", 0)
    has_qa_role = "QA/testing role" in (fit.get("reasons") or [])
    if bucket == "approved":
        bucket_weight = 1000
    elif bucket == "review" and has_qa_role:
        bucket_weight = 500
    elif bucket == "review":
        bucket_weight = 0
    else:
        bucket_weight = -100
    return (bucket_weight + score, normalized.get("publicationTimeIso") or "")

def collect_vacancies(cfg, max_pages=None, queries=None, detail_pause=None, search_pause=None, detail_limit=None, applied_ids=None):
    habr_cfg = ((cfg.get("platforms") or {}).get("habr_career") or {})
    search_cfg = habr_cfg.get("search") or {}
    queries = queries or search_cfg.get("queries") or cfg.get("search", {}).get("queries") or []
    max_pages = max_pages or search_cfg.get("max_pages_per_query", 2)
    remote = search_cfg.get("remote", True)
    order = search_cfg.get("order", "date")
    detail_pause = detail_pause if detail_pause is not None else search_cfg.get("detail_pause_seconds", 0.35)
    search_pause = search_pause if search_pause is not None else search_cfg.get("search_pause_seconds", 0.25)

    seen = {}
    search_errors = []
    for query in queries:
        for page in range(1, int(max_pages) + 1):
            url = search_url(query, page=page, remote=remote, order=order)
            try:
                items, meta = parse_search_page(fetch_html(url))
            except Exception as exc:
                search_errors.append({"query": query, "page": page, "error": str(exc)})
                break
            for item in items:
                vid = str(item.get("id") or "")
                if vid and vid not in seen:
                    seen[vid] = {"raw": item, "query": query}
            total_pages = int((meta or {}).get("totalPages") or page)
            if page >= total_pages or not items:
                break
            time.sleep(float(search_pause))

    approved, review, skipped, detail_errors = [], [], [], []
    detail_items = list(seen.items())
    detail_items.sort(key=lambda entry: detail_priority(entry[1]["raw"], entry[1]["query"], cfg, remote=remote, applied_ids=applied_ids), reverse=True)
    if detail_limit is not None:
        detail_items = detail_items[: int(detail_limit)]
    for index, (vid, item) in enumerate(detail_items, 1):
        try:
            detail = vacancy_detail(vid)
            normalized = normalize_vacancy(item["raw"], detail=detail, query=item["query"])
        except Exception as exc:
            detail_errors.append({"id": vid, "error": str(exc)})
            continue
        bucket, enriched = categorize_vacancy(normalized, cfg)
        if remote and normalized.get("remoteWork") is False:
            bucket, enriched = "skipped", {**enriched, "reason": "не удалённый формат", "stage": "remote_filter"}
        if bucket == "approved":
            approved.append(enriched)
        elif bucket == "review":
            review.append(enriched)
        else:
            skipped.append(enriched)
        if index < len(detail_items):
            time.sleep(float(detail_pause))

    approved.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    review.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    return {
        "platform": "habr_career",
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "queries": queries,
        "unique_vacancies": len(seen),
        "details_fetched": len(detail_items) - len(detail_errors),
        "approved": approved,
        "review": review,
        "skipped": skipped,
        "errors": {"search": search_errors, "details": detail_errors},
    }
