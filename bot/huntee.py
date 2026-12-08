"""Сбор и нормализация вакансий Huntee через авторизованный API.

Модуль не обходит авторизацию и не отправляет отклики. Он только читает данные,
которые текущий frontend Huntee получает через `/api/v1`.
"""
import math
import time
from datetime import datetime

from bot.platform_rules import categorize_vacancy

BASE_URL = "https://huntee.ru"


class HunteeError(RuntimeError):
    pass


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _tag_names(items):
    names = []
    for item in _as_list(items):
        if isinstance(item, dict):
            value = item.get("name") or item.get("title")
        else:
            value = item
        if value:
            names.append(str(value))
    return names


def _company_aliases(raw):
    company = raw.get("company") or {}
    if not isinstance(company, dict):
        value = str(company or "").strip()
        return [value] if value else []
    names = []
    for value in (company.get("trade_mark"), company.get("name")):
        value = (value or "").strip()
        if value and value.lower() not in {name.lower() for name in names}:
            names.append(value)
    if not names and company.get("employer_type") == "private_recruiter":
        names.append("Частный рекрутер")
    return names


def _company_name(raw):
    names = _company_aliases(raw)
    return names[0] if names else ""


def _match_percent(value):
    """Округляет match_score так же, как production frontend перед созданием отклика."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return math.floor(value + 0.5)


def normalize_vacancy(raw, detail=None, query=None):
    """Приводит сырую карточку Huntee к общему формату profile_fit."""
    detail = detail or {}
    source = {**raw, **detail}
    vacancy_id = str(source.get("id") or "").strip()
    work_formats = [str(x).lower() for x in _as_list(source.get("work_format") or source.get("work_formats"))]
    description_parts = [
        source.get("description"),
        source.get("responsibilities"),
        source.get("requirements"),
        source.get("conditions"),
    ]
    description = "\n".join(str(x) for x in description_parts if x)
    salary_from = source.get("salary_value_first", source.get("salary_from"))
    salary_to = source.get("salary_value_second", source.get("salary_to"))
    currency = source.get("salary_currency_code") or source.get("salary_currency") or "RUB"
    city = source.get("city") or ""
    country = source.get("country") or source.get("country_name") or ""
    href = f"/vacancies/{vacancy_id}" if vacancy_id else "/"
    return {
        "platform": "huntee",
        "id": vacancy_id,
        "name": source.get("job_title") or source.get("title"),
        "company": _company_name(source),
        "companyAliases": _company_aliases(source),
        "companyId": str((source.get("company") or {}).get("id") or "") if isinstance(source.get("company"), dict) else "",
        "url": BASE_URL + href,
        "description": description,
        "compensation": {
            "from": salary_from,
            "to": salary_to,
            "currency": currency,
            "gross": source.get("salary_payment_type") in (None, "before_taxes"),
            "noCompensation": salary_from is None and salary_to is None,
        },
        "area": ", ".join(x for x in (city, country) if x),
        "remoteWork": "remote" in work_formats,
        "workFormats": work_formats,
        "employment": source.get("work_type"),
        "qualification": source.get("grade"),
        "keySkills": _tag_names(source.get("tags") or source.get("skills")),
        "divisions": [],
        "publicationTimeIso": source.get("published_at") or source.get("modified_at") or source.get("created_at"),
        "externalLink": source.get("external_source_link"),
        "matchScore": _match_percent(source.get("match_score")),
        "matchTags": source.get("match_tags") or [],
        "query": query,
    }


def _api_items(data):
    if isinstance(data, dict):
        items = data.get("items") or []
        total = data.get("total") or 0
        return items, int(total or 0)
    if isinstance(data, list):
        return data, len(data)
    return [], 0


def vacancy_detail(session, vacancy_id, resume_id=None):
    params = {"resume_id": resume_id} if resume_id else None
    result = session.api("GET", f"/vacancies/candidates/{vacancy_id}", params=params)
    if result.get("ok") and isinstance(result.get("data"), dict):
        return result["data"]
    if result.get("status") == 404:
        external = session.api("GET", f"/vacancies/candidates/external/{vacancy_id}", params=params)
        if external.get("ok") and isinstance(external.get("data"), dict):
            return external["data"]
        raise HunteeError(f"detail HTTP {external.get('status')}")
    raise HunteeError(f"detail HTTP {result.get('status')}")


def detail_priority(raw, query, cfg, remote=True, applied_ids=None):
    """Лёгкий приоритет карточки для детального чтения без дополнительных запросов."""
    normalized = normalize_vacancy(raw, query=query)
    if applied_ids and normalized.get("id") in {str(x) for x in applied_ids}:
        return (-1000, normalized.get("publicationTimeIso") or "")
    bucket, enriched = categorize_vacancy(normalized, cfg)
    if remote and normalized.get("remoteWork") is False:
        return (-500, normalized.get("publicationTimeIso") or "")
    score = (enriched.get("fit") or {}).get("score", 0)
    if bucket == "approved":
        bucket_weight = 100
    elif bucket == "review":
        bucket_weight = 0
    else:
        bucket_weight = -100
    return (bucket_weight + score, normalized.get("publicationTimeIso") or "")


def collect_vacancies(
    session,
    cfg,
    max_pages=None,
    queries=None,
    page_size=None,
    resume_id=None,
    use_personal=True,
    detail_limit=None,
    applied_ids=None,
    detail_pause=None,
    search_pause=None,
):
    huntee_cfg = ((cfg.get("platforms") or {}).get("huntee") or {})
    search_cfg = huntee_cfg.get("search") or {}
    queries = queries or search_cfg.get("queries") or cfg.get("search", {}).get("queries") or []
    max_pages = int(max_pages or search_cfg.get("max_pages_per_query", 2))
    page_size = int(page_size or search_cfg.get("page_size", 20))
    detail_pause = detail_pause if detail_pause is not None else search_cfg.get("detail_pause_seconds", 0.2)
    search_pause = search_pause if search_pause is not None else search_cfg.get("search_pause_seconds", 0.15)
    remote_only = bool(search_cfg.get("remote", True))
    work_formats = search_cfg.get("work_formats") or (["remote"] if remote_only else None)
    grades = search_cfg.get("grades")
    seen = {}
    search_errors = []
    auth_error = None
    search_requests = 0

    for query in queries:
        for page in range(1, max_pages + 1):
            params = {
                "page": page,
                "page_size": page_size,
                "search": query,
                "work_formats": work_formats,
                "grades": grades,
                "include_without_salary": search_cfg.get("include_without_salary", True),
            }
            if resume_id and use_personal:
                params["resume_id"] = resume_id
                path = "/vacancies/candidates/personal"
            else:
                path = "/vacancies/candidates/list"
            if search_requests:
                time.sleep(float(search_pause))
            search_requests += 1
            result = session.api("GET", path, params=params)
            if result.get("status") in (401, 403):
                auth_error = f"auth_required: HTTP {result.get('status')}"
                break
            if not result.get("ok"):
                search_errors.append({"query": query, "page": page, "error": f"HTTP {result.get('status')}"})
                break
            items, total = _api_items(result.get("data"))
            for item in items:
                if not isinstance(item, dict):
                    continue
                vid = str(item.get("id") or "")
                if vid and vid not in seen:
                    seen[vid] = {"raw": item, "query": query}
            if page * page_size >= total or not items:
                break
        if auth_error:
            break

    approved, review, skipped, detail_errors = [], [], [], []
    details_available = 0
    detail_items = list(seen.items())
    detail_items.sort(key=lambda entry: detail_priority(entry[1]["raw"], entry[1]["query"], cfg, remote=remote_only, applied_ids=applied_ids), reverse=True)
    detail_requests = 0
    for vid, entry in detail_items:
        raw = entry["raw"]
        detail = {}
        has_inline_detail = any(raw.get(key) for key in ("description", "responsibilities", "requirements", "conditions"))
        if not has_inline_detail:
            if detail_limit is not None and detail_requests >= int(detail_limit):
                continue
            try:
                if detail_requests:
                    time.sleep(float(detail_pause))
                detail_requests += 1
                detail = vacancy_detail(session, vid, resume_id=resume_id)
                has_inline_detail = any(detail.get(key) for key in ("description", "responsibilities", "requirements", "conditions"))
            except Exception as exc:
                detail_errors.append({"id": vid, "error": str(exc)})
        if has_inline_detail:
            details_available += 1
        normalized = normalize_vacancy(raw, detail=detail, query=entry["query"])
        bucket, enriched = categorize_vacancy(normalized, cfg)
        if remote_only and not normalized.get("remoteWork"):
            bucket, enriched = "skipped", {**enriched, "reason": "не удалённый формат", "stage": "remote_filter"}
        if bucket == "approved":
            approved.append(enriched)
        elif bucket == "review":
            review.append(enriched)
        else:
            skipped.append(enriched)

    approved.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    review.sort(key=lambda x: ((x.get("fit") or {}).get("score", 0), x.get("publicationTimeIso") or ""), reverse=True)
    return {
        "platform": "huntee",
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "queries": queries,
        "resume_id": str(resume_id) if resume_id else None,
        "unique_vacancies": len(seen),
        "details_fetched": details_available,
        "approved": approved,
        "review": review,
        "skipped": skipped,
        "errors": {"search": search_errors, "details": detail_errors, "auth": auth_error},
    }


def normalize_application(raw):
    """Нормализует запись отклика Huntee для audit/dedupe."""
    if not isinstance(raw, dict):
        return None
    vacancy = raw.get("vacancy") if isinstance(raw.get("vacancy"), dict) else {}
    vacancy_id = raw.get("vacancy_id") or vacancy.get("id")
    if not vacancy_id:
        return None
    letter = raw.get("cover_letter") or raw.get("message") or raw.get("body") or ""
    return {
        "applicationId": str(raw.get("id") or raw.get("application_id") or ""),
        "vacancyId": str(vacancy_id),
        "title": raw.get("vacancy_title") or vacancy.get("job_title") or vacancy.get("title"),
        "company": raw.get("company_name") or vacancy.get("company_name") or _company_name(vacancy),
        "status": raw.get("status"),
        "chatId": str(raw.get("chat_id") or ""),
        "createdAt": raw.get("created_at"),
        "hasCoverLetter": bool(str(letter).strip()),
    }
