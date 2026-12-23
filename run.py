#!/usr/bin/env python3
"""Оркестрация прогона hh.ru: collect / respond / report."""
import argparse
import json
import os
import random
import re
import sys
import time
from datetime import datetime

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bot.session import HhSession
from bot import fetchers, respond as respond_mod, report as report_mod

ROOT = os.path.dirname(os.path.abspath(__file__))


def load_config(path):
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    cfg["out_dir"] = os.path.expanduser(cfg.get("out_dir", "~/hh_bot/out"))
    return cfg


def hard_filter(v, cfg):
    """Жёсткие отсевы. Возвращает None если проходит, иначе причину."""
    flt = cfg.get("filter", {})
    name = (v.get("name") or "")
    company = (v.get("company") or "")
    desc = (v.get("description") or "")
    for pat in flt.get("stop_title_patterns", []):
        if re.search(pat, name):
            return f"стоп-роль по названию: {pat}"
    for pat in flt.get("stop_company_patterns", []):
        if re.search(pat, company):
            return f"стоп-компания: {pat}"
    for ex in flt.get("exclude_companies", []):
        if ex and ex.lower() in company.lower():
            return f"компания в исключениях: {ex}"
    for pat in flt.get("stop_description_patterns", []):
        if re.search(pat, desc):
            return f"стоп-паттерн в описании: {pat}"
    smin = flt.get("salary_min")
    comp = v.get("compensation") or {}
    if smin and not comp.get("noCompensation"):
        frm, to = comp.get("from"), comp.get("to")
        if frm is not None and frm < smin:
            return f"ЗП ниже порога ({frm} < {smin})"
    return None


def pick_letter(v, cfg):
    name = (v.get("name") or "") + " " + (v.get("description") or "")[:500]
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


def cmd_collect(cfg_path):
    cfg = load_config(cfg_path)
    s = HhSession()
    if not s.is_logged_in():
        print("НЕ ЗАЛОГИНЕН: войдите на hh.ru в браузере VM и повторите.")
        return 1
    seen = {}
    page = s.page
    srch = cfg["search"]
    period = srch.get("period_days", 7)
    wf = srch.get("work_format")
    areas = srch.get("areas") or [None]
    max_pages = srch.get("max_pages_per_query", 10)
    for area in areas:
        area_id = area.get("area") if area else None
        area_name = area.get("name") if area else "Вся Россия"
        for q in srch["queries"]:
            for pnum in range(max_pages):
                items = fetchers.search_page(
                    page, q, area=area_id, page_num=pnum, work_format=wf, period_days=period
                )
                print(f"area={area_name} q={q!r} page={pnum}: {len(items)}")
                if not items:
                    break
                for it in items:
                    vid = it.get("id")
                    if vid and vid not in seen:
                        it["query"] = q
                        it["area_id"] = area_id
                        it["area_name"] = area_name
                        seen[vid] = it
                time.sleep(random.uniform(0.8, 1.6))
    print(f"Уникальных вакансий в выдаче: {len(seen)}")

    approved, skipped = [], []
    ids = list(seen.keys())
    consecutive_errors = 0
    for i, vid in enumerate(ids, 1):
        det = fetchers.vacancy_details(page, vid)
        if det.get("error"):
            consecutive_errors += 1
            print(f"[{i}/{len(ids)}] id={vid} ОШИБКА: {det.get('error')} {det.get('detail','')}")
            if consecutive_errors >= 3:
                print("СТОП: 3 ошибки подряд — подозрение на троттлинг.")
                break
            continue
        consecutive_errors = 0
        reason = hard_filter(det, cfg)
        det["query"] = seen[vid].get("query")
        det["area_name_search"] = seen[vid].get("area_name")
        if reason:
            skipped.append({**det, "reason": reason})
        else:
            approved.append(det)
        if i % 10 == 0:
            print(f"[{i}/{len(ids)}] прошло фильтр: {len(approved)}, отсеяно: {len(skipped)}")
        # паузы между чтением карточек
        if i % 40 == 0:
            time.sleep(random.uniform(4, 6))
        else:
            time.sleep(random.uniform(0.8, 1.5))

    os.makedirs(cfg["out_dir"], exist_ok=True)
    out_path = os.path.join(cfg["out_dir"], "candidates.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"collected_at": datetime.now().isoformat(), "candidates": approved, "skipped": skipped}, f, ensure_ascii=False, indent=1)
    print(f"Сохранено: {out_path} (прошло: {len(approved)}, отсеяно: {len(skipped)})")
    s.close()
    return 0


def respond_with_captcha(page, vid, resume_hash, letter, answers, employer_id=None, log=print):
    """respond() с ожиданием ручного ввода капчи пользователем (до 2 попыток)."""
    for attempt in range(2):
        res = respond_mod.respond(page, vid, resume_hash, letter, answers=answers, employer_id=employer_id)
        if res.get("status") != "captcha_required":
            return res
        log(f"  [CAPTCHA] {vid}: жду ввода кода от пользователя (до 8 мин)...")
        deadline = time.time() + 480
        while time.time() < deadline:
            time.sleep(5)
            st = respond_mod._state(page)
            if not st or st.get("error"):
                continue
            if st.get("already") or st.get("sent"):
                return {"status": "ok", "detail": "sent after captcha", "answered": res.get("answered") or []}
            if not (st.get("captchaDialog") or st.get("captcha")):
                log(f"  [CAPTCHA] {vid}: капча исчезла без подтверждения — повторяю.")
                break
        else:
            log(f"  [CAPTCHA] {vid}: не решена за 8 мин.")
            return {"status": "captcha_timeout", "detail": "user did not solve in time"}
    return {"status": "captcha_required", "detail": "captcha after 2 attempts"}


def cmd_respond(cfg_path, approved_path, max_override=None):
    cfg = load_config(cfg_path)
    with open(approved_path, encoding="utf-8") as f:
        items = json.load(f)
    if isinstance(items, dict):
        items = items.get("items") or items.get("approved") or []

    s = HhSession()
    if not s.is_logged_in():
        print("НЕ ЗАЛОГИНЕН.")
        return 1
    page = s.page

    # дедупликация по уже отправленным откликам
    neg_ids, neg_info = respond_mod.get_negotiation_ids(page)
    print(f"Уже есть откликов: {len(neg_ids)} ({neg_info})")

    max_resp = max_override or cfg["limits"].get("max_responses", 25)
    max_company = cfg["limits"].get("max_per_company", 3)
    max_region = cfg["limits"].get("max_per_region", {})
    pause = cfg["limits"].get("pause_between_seconds", [6, 12])
    long_every = cfg["limits"].get("long_pause_every", 9)
    long_pause = cfg["limits"].get("long_pause_seconds", [30, 60])

    applied, skipped = [], []
    company_count, region_count = {}, {}
    errors_streak = 0

    for idx, item in enumerate(items, 1):
        if len(applied) >= max_resp:
            print(f"Достигнут лимит {max_resp} откликов — стоп.")
            break
        vid = str(item.get("id"))
        if vid in neg_ids:
            skipped.append({**item, "reason": "уже есть отклик (negotiations)"})
            continue
        comp_name = item.get("company") or ""
        if company_count.get(comp_name, 0) >= max_company:
            skipped.append({**item, "reason": f"лимит на компанию ({max_company})"})
            continue
        area_id = str(item.get("regionId") or item.get("area_id") or "")
        region_cap = max_region.get(area_id)
        if region_cap is not None and region_count.get(area_id, 0) >= region_cap:
            skipped.append({**item, "reason": f"лимит на регион {area_id} ({region_cap})"})
            continue

        letter = item.get("letter") or ""
        if not letter:
            skipped.append({**item, "reason": "нет текста письма"})
            continue

        answers = cfg.get("answers", {})
        res = respond_with_captcha(
            page, vid, cfg["profile"]["resume_hash"], letter, answers,
            employer_id=item.get("companyId") or item.get("employerId")
        )
        status = res.get("status")
        extra = ""
        if res.get("answered"):
            extra = " | answers: " + "; ".join(f"{a.get('name')}={'OK' if a.get('filled') else 'FAIL'}" for a in res["answered"])
        print(f"[{idx}/{len(items)}] {vid} {item.get('name','')[:40]} -> {status} {res.get('detail','')[:80]}{extra}")
        if status == "ok":
            applied.append({**item, "letter": letter, "answered_questions": res.get("answered") or []})
            company_count[comp_name] = company_count.get(comp_name, 0) + 1
            region_count[area_id] = region_count.get(area_id, 0) + 1
            neg_ids.add(vid)
            errors_streak = 0
        elif status in ("already", "settings_prompt", "no_form", "questions_choice", "captcha_required", "captcha_timeout"):
            skipped.append({**item, "reason": status})
            errors_streak = 0
        else:
            skipped.append({**item, "reason": f"{status}: {res.get('detail','')[:100]}"})
            errors_streak += 1
            if errors_streak >= 3:
                print("СТОП: 3 ошибки подряд — подозрение на троттлинг/блокировку.")
                break

        if len(applied) > 0 and len(applied) % long_every == 0:
            lp = random.uniform(*long_pause)
            print(f"Длинная пауза {lp:.0f} с после {len(applied)} откликов...")
            time.sleep(lp)
        else:
            time.sleep(random.uniform(*pause))

    meta = {
        "Дата": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Откликов отправлено": len(applied),
        "Лимит": max_resp,
        "Пропущено": len(skipped),
        "Регионы": ", ".join(f"{k}: {v}" for k, v in region_count.items()),
        "Стоп": "лимит" if len(applied) >= max_resp else "ошибки/конец списка",
    }
    path = report_mod.report_path(cfg["out_dir"], cfg["profile"].get("name", "unknown"))
    report_mod.write_report(path, applied, skipped, meta)
    print(f"Отчёт: {path}")
    print(f"Итого: {len(applied)}/{max_resp} откликов")
    s.close()
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--config", default=os.path.join(ROOT, "config.yaml"))
    r = sub.add_parser("respond")
    r.add_argument("--config", default=os.path.join(ROOT, "config.yaml"))
    r.add_argument("--approved", required=True)
    r.add_argument("--max", type=int, default=None, help="лимит откликов (переопределяет конфиг)")
    args = ap.parse_args()
    if args.cmd == "collect":
        sys.exit(cmd_collect(args.config))
    if args.cmd == "respond":
        sys.exit(cmd_respond(args.config, args.approved, max_override=args.max))


if __name__ == "__main__":
    main()
