"""Общие правила фильтрации вакансий, оценки профиля и выбора письма."""
import re


def hard_filter(vacancy, cfg):
    """Возвращает None, если вакансия прошла жёсткие фильтры, иначе причину отказа."""
    flt = cfg.get("filter", {})
    name = vacancy.get("name") or ""
    role_text = " ".join(x for x in (name, vacancy.get("qualification") or "") if x)
    company = vacancy.get("company") or ""
    company_names = []
    for value in [company, *(vacancy.get("companyAliases") or [])]:
        if value and value not in company_names:
            company_names.append(value)
    if not company_names:
        company_names.append("")
    desc = vacancy.get("description") or ""
    for pat in flt.get("stop_title_patterns", []):
        if re.search(pat, role_text):
            return f"стоп-роль по названию: {pat}"
    for pat in flt.get("stop_company_patterns", []):
        if any(re.search(pat, company_name) for company_name in company_names):
            return f"стоп-компания: {pat}"
    for ex in flt.get("exclude_companies", []):
        if ex and any(ex.lower() in company_name.lower() for company_name in company_names):
            return f"компания в исключениях: {ex}"
    for pat in flt.get("stop_description_patterns", []):
        if re.search(pat, desc):
            return f"стоп-паттерн в описании: {pat}"
    smin = flt.get("salary_min")
    comp = vacancy.get("compensation") or {}
    if smin and not comp.get("noCompensation"):
        frm = comp.get("from")
        if frm is not None and frm < smin:
            return f"ЗП ниже порога ({frm} < {smin})"
    return None


def pick_letter(vacancy, cfg):
    name = (vacancy.get("name") or "") + " " + (vacancy.get("description") or "")[:500]
    for letter in cfg.get("letters", []):
        patterns = letter.get("match") or []
        if not patterns:
            continue
        if any(re.search(p, name) for p in patterns):
            return letter.get("text") or ""
    for letter in cfg.get("letters", []):
        if not letter.get("match"):
            return letter.get("text") or ""
    return ""


_POSITIVE_WEIGHTS = [
    (r"(?<![a-z])java(?![a-z])", 4, "Java"),
    (r"rest\s*assured", 2, "REST Assured"),
    (r"\bapi\b|\brest\b|backend|бэкенд", 2, "API/backend"),
    (r"postgresql|\bsql\b|jdbc", 2, "SQL/PostgreSQL"),
    (r"kafka", 2, "Kafka"),
    (r"selenide|selenium|junit|testng", 1, "Java test stack"),
    (r"ci/cd|jenkins|gitlab\s*ci|docker|kubernetes", 1, "CI/CD/infrastructure"),
    (r"финтех|банк|банковск|финансов|плат[её]ж|investment|инвестиц", 2, "finance domain"),
]

_FOREIGN_STACKS = [
    (r"(?<![a-z])python(?![a-z])", "Python"),
    (r"c#|\.net\b", "C#/.NET"),
    (r"typescript|javascript|\bts\b|\bjs\b", "TypeScript/JavaScript"),
    (r"(?<![a-z])php(?![a-z])", "PHP"),
    (r"(?<![a-z])go(?![a-z])|golang", "Go"),
    (r"\b1c\b|\b1с\b|1с:", "1C"),
]

_QA_ROLE_PATTERN = (
    r"\baqa\b|\bqaa\b|\bqa\b|quality assurance|тестиров|тестировани|автотест|autotest|"
    r"test automation|automation qa|qa automation|test engineer|developer in test|development in test|sdet|автоматизированн\w*\s+тест"
)


_MISMATCH_TITLE_PATTERNS = [
    r"(?i)game|unity|unreal|геймдев",
    r"(?i)penetration|pentest|пентест|security\s+test",
    r"(?i)performance\s+engineer|load\s+test|нагрузочн",
    r"(?i)\bmobile\b|mobile\s+qa|android\s+test|ios\s+test|мобильн",
    r"(?i)1c|1с",
]


def _contains(pattern, text):
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def profile_fit(vacancy):
    """Детерминированная оценка соответствия профилю Владимира QA/Java/API.

    Возвращает {"decision": approve|review|reject, "score": int, "reasons": [...]}.
    Логика намеренно консервативная: неоднозначные вакансии уходят в review,
    а автоматически отклоняются только явные несовпадения роли или стека.
    """
    title = vacancy.get("name") or ""
    skills_text = " ".join(vacancy.get("keySkills") or [])
    divisions_text = " ".join(vacancy.get("divisions") or [])
    role_text = " ".join(str(x or "") for x in (title, skills_text, divisions_text))
    body = " ".join(str(x or "") for x in (role_text, vacancy.get("description")))
    low = body.lower()
    role_low = role_text.lower()
    title_low = title.lower()

    reasons = []
    for pat in _MISMATCH_TITLE_PATTERNS:
        if re.search(pat, title):
            return {"decision": "reject", "score": -10, "reasons": [f"explicit role mismatch in title: {pat}"]}

    java = _contains(r"(?<![a-z])java(?![a-z])", low)
    foreign_hits = [label for pat, label in _FOREIGN_STACKS if _contains(pat, low)]
    qa_in_title = re.search(_QA_ROLE_PATTERN, title_low, re.IGNORECASE)
    divisions_low = divisions_text.lower()
    qa_in_title_or_division = re.search(_QA_ROLE_PATTERN, title_low + " " + divisions_low, re.IGNORECASE)
    qa_in_skills = re.search(_QA_ROLE_PATTERN, skills_text.lower(), re.IGNORECASE)
    developer_title = re.search(r"developer|разработчик|программист", title_low, re.IGNORECASE)
    explicit_qa_title = re.search(
        r"\baqa\b|\bqaa\b|\bqa\b|quality assurance|test engineer|developer in test|development in test|sdet|тестировщик",
        title_low,
        re.IGNORECASE,
    )
    test_platform_developer = developer_title and not explicit_qa_title and re.search(
        r"платформ\w*\s+(автоматизированн\w*\s+)?тест|test automation platform|testing platform", title_low, re.IGNORECASE
    )
    if test_platform_developer or (developer_title and not qa_in_title_or_division):
        return {"decision": "reject", "score": -9, "reasons": ["developer role, not QA"]}

    foreign_in_title = [label for pat, label in _FOREIGN_STACKS if _contains(pat, title_low)]
    if foreign_in_title and not _contains(r"(?<![a-z])java(?![a-z])", title_low):
        return {
            "decision": "reject",
            "score": -8,
            "reasons": ["primary non-Java stack in title: " + ", ".join(foreign_in_title)],
        }

    automation_role = re.search(r"\baqa\b|\bqaa\b|sdet|automation|автоматизац|автотест|автоматизированн\w*\s+тест", title_low + " " + divisions_low, re.IGNORECASE)
    test_stack_text = title_low + " " + skills_text.lower()
    foreign_in_test_stack = [label for pat, label in _FOREIGN_STACKS if _contains(pat, test_stack_text)]
    possible_non_java_automation = bool(
        automation_role and foreign_in_test_stack and not _contains(r"(?<![a-z])java(?![a-z])", test_stack_text)
    )

    score = 0
    qa_role = qa_in_title_or_division or (qa_in_skills and not developer_title)
    if qa_role:
        score += 1
        reasons.append("QA/testing role")
    for pat, weight, label in _POSITIVE_WEIGHTS:
        if _contains(pat, low):
            score += weight
            reasons.append(label)
    if re.search(r"senior|lead|ведущ|старш", title_low):
        score += 1
        reasons.append("seniority fit")

    if foreign_hits and not java and score <= 3:
        return {
            "decision": "reject",
            "score": score,
            "reasons": reasons + ["non-Java stack dominates and no Java evidence: " + ", ".join(foreign_hits)],
        }
    if score >= 3 and qa_in_title_or_division:
        decision = "approve"
    elif score >= 1:
        decision = "review"
        if not qa_in_title_or_division:
            reasons.append("QA role is not explicit in title/divisions")
    else:
        decision = "reject"
        reasons.append("no QA/profile evidence")
    if foreign_hits and not java and decision == "approve":
        decision = "review"
        reasons.append("foreign stack mentioned without Java evidence: " + ", ".join(foreign_hits))
    if possible_non_java_automation and decision == "approve":
        decision = "review"
        reasons.append("possible non-Java automation stack: " + ", ".join(foreign_in_test_stack))
    return {"decision": decision, "score": score, "reasons": reasons}


def categorize_vacancy(vacancy, cfg):
    """Применяет жёсткие фильтры, оценку профиля и выбор письма к нормализованной вакансии."""
    if vacancy.get("externalLink"):
        return "skipped", {**vacancy, "reason": "внешняя форма отклика", "stage": "external_link"}
    reason = hard_filter(vacancy, cfg)
    if reason:
        return "skipped", {**vacancy, "reason": reason, "stage": "hard_filter"}
    fit = profile_fit(vacancy)
    enriched = {**vacancy, "fit": fit}
    if fit["decision"] == "reject":
        return "skipped", {**enriched, "reason": "; ".join(fit["reasons"]), "stage": "profile_fit"}
    letter = pick_letter(enriched, cfg)
    enriched["letter"] = letter
    if fit["decision"] == "review":
        return "review", enriched
    return "approved", enriched
