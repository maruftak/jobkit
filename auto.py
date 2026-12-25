#!/usr/bin/env python3
"""Apply automatically, only where every required answer is one you confirmed.

    python3 auto.py              rehearsal: fill forms and take pictures, send nothing
    python3 auto.py --submit     really send, up to daily_limit
Settings live in ~/.jobkit/auto.json (see auto.example.json). Anything it cannot answer is listed for you.
Only Greenhouse forms are sent automatically. Lever and Ashby jobs are listed for you to finish.
"""
import argparse, concurrent.futures, csv, json, pathlib, re, sys
import jobkit

BLOCKERS = [r"(not|unable to|cannot)\s+(\w+\s+){0,3}sponsor", r"no (visa )?sponsorship", r"security clearance|\bSC cleared|\bDV cleared",
            r"(graduate|PSW|post.study)[^.]{0,30}visa[^.]{0,40}(not|excluded)", r"(british|irish|uk) citizens?(hip)? (only|required)", jobkit.NO_AI]


def settings():
    path = jobkit.HOME / "auto.json"
    if not path.exists():
        raise ValueError("Copy auto.example.json to ~/.jobkit/auto.json and edit it first")
    return json.loads(path.read_text(encoding="utf-8"))


def wanted(row, cfg):
    title, location, _ = row
    return bool(re.search(cfg["titles"], title, re.I) and re.search(cfg["levels"], title, re.I)
                and not re.search(cfg["skip_titles"], title, re.I) and re.search(cfg["locations"], location or "", re.I))


def blocked(advert, cfg):
    if any(re.search(p, advert, re.I) for p in BLOCKERS):
        return "the advert rules you out or forbids AI"
    years = [int(n) for n in re.findall(r"(\d+)\+?\s*(?:or more\s+)?years", advert, re.I) if int(n) < 16]
    if years and max(years) > cfg["max_years"]:
        return f"the advert mentions {max(years)} years"
    return None


def choose_cv(title, cfg, profile):
    for pattern, path in cfg.get("cvs", []):
        if re.search(pattern, title, re.I):
            return path
    return profile["cv"]


def decide(questions, profile, cfg):
    """Return (answers by field name, required questions nobody has answered)."""
    answers, unanswered = {}, []
    for q in questions:
        label, field = q["label"].strip(), q["fields"][0]
        name, kind = field["name"], field["type"]
        if name in ("first_name", "last_name", "email", "phone", "resume"):
            if q.get("required") and name != "resume" and not profile.get(name):
                unanswered.append(label)
            continue
        value = next((v for pattern, v in cfg["answers"] if re.search(pattern, label, re.I)), None)
        if value is None:
            value = jobkit.known_answer(label, profile)
        if value is not None and kind.startswith("multi_value"):
            options = [o["label"] for o in field.get("values", [])]
            value = next((o for o in options if o.lower().startswith(str(value).lower())), None)
        if value is None or kind == "input_file":
            if q.get("required"):
                unanswered.append(label)
        else:
            answers[name] = (kind, str(value))
    return answers, unanswered


def send(page, board, job, profile, answers, cv, submit):
    """Fill one Greenhouse form. Returns a status: submitted, rehearsed or a reason it stopped."""
    page.goto(f"https://job-boards.greenhouse.io/embed/job_app?for={board}&token={job}", wait_until="domcontentloaded")
    page.wait_for_selector("#first_name", timeout=20000)
    page.wait_for_load_state("networkidle")  # the form redraws after loading and would wipe anything typed early
    page.wait_for_timeout(1500)
    for name in ("first_name", "last_name", "email", "phone"):
        if page.locator(f"#{name}").count():
            page.fill(f"#{name}", profile.get(name, ""))
    if page.locator("#country").count() and profile.get("country"):
        page.fill("#country", profile["country"])
        page.keyboard.press("Enter")
    if cv and page.locator("#resume").count():
        page.set_input_files("#resume", str(pathlib.Path(cv).expanduser()))
    for name, (kind, value) in answers.items():
        box = page.locator(f'[id="{name}"]')
        if box.count() != 1:
            return f"could not find field {name}"
        if kind.startswith("multi_value"):
            box.click()
            page.wait_for_timeout(500)
            option = page.get_by_role("option", name=value, exact=True)
            if option.count() != 1:
                return f"could not choose '{value}'"
            option.click()
        else:
            box.fill(value)
    page.wait_for_timeout(2000)
    for name in ("first_name", "last_name", "email"):
        if page.locator(f"#{name}").input_value() != profile.get(name, ""):
            return f"the {name} box did not keep its value"
    if cv and not page.get_by_text(pathlib.Path(cv).name).count():
        return "the CV did not attach"
    if page.locator("input[type=checkbox][required]:not(:checked)").count():
        return "a consent box needs you"
    page.screenshot(path=str(jobkit.HOME / f"{board}_{job}.png"), full_page=True)
    if not submit:
        return "rehearsed"
    page.get_by_role("button", name=re.compile(r"submit application", re.I)).click()
    page.wait_for_timeout(8000)
    if re.search(r"confirmation", page.url) or page.get_by_text(re.compile(r"thank you for applying|application (has been )?(received|submitted)", re.I)).count():
        return "submitted"
    return "CHECK BY HAND: pressed submit but saw no confirmation"


def done_already():
    path = jobkit.HOME / "applications.csv"
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {r["link"] for r in csv.DictReader(f) if r["status"] == "submitted" or r["status"].startswith("CHECK")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--submit", action="store_true", help="really send applications")
    a = ap.parse_args()
    cfg, profile = settings(), jobkit.load_profile()
    pairs = [(k, n) for k, names in cfg.get("boards", jobkit.BOARDS).items() for n in names]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        rows = [r for _, found in pool.map(jobkit.read_board, pairs) for r in found or []]
    seen, jobs = done_already(), sorted({r for r in rows if wanted(r, cfg)})
    print(f"{len(jobs)} matching vacancies, {len(seen)} already handled")

    from playwright.sync_api import sync_playwright
    sent, yours = 0, []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for title, location, url in jobs:
            if url in seen or sent >= cfg["daily_limit"]:
                continue
            try:
                kind, board, job = jobkit.parse_url(url)
                _, advert, _ = jobkit.fetch_job(url)
                reason = blocked(advert, cfg)
                if reason:
                    print(f"skip     {title}: {reason}")
                    continue
                if kind != "greenhouse":
                    yours.append((title, url, "finish this form yourself"))
                    continue
                data = jobkit.get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job}?questions=true")
                answers, unanswered = decide(data["questions"], profile, cfg)
                if unanswered:
                    yours.append((title, url, "answer: " + " | ".join(u[:60] for u in unanswered)))
                    continue
                page = browser.new_page()
                status = send(page, board, job, profile, answers, choose_cv(title, cfg, profile), a.submit)
                page.close()
                if status in ("submitted", "rehearsed") or status.startswith("CHECK"):
                    sent += 1
                    print(f"{status:9}{title} {url}")
                    if a.submit:
                        jobkit.record(url, status)
                else:
                    yours.append((title, url, status))
            except Exception as e:  # one broken form must not stop the run
                yours.append((title, url, f"error: {str(e).splitlines()[0][:100]}"))
        browser.close()
    print(f"\n{sent} {'sent' if a.submit else 'rehearsed, nothing sent'}. {len(yours)} need you:")
    for title, url, why in yours:
        print(f"  {title}\n    {url}\n    {why}")
    (jobkit.HOME / "needs_you.txt").write_text("\n".join(" | ".join(y) for y in yours), encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, re.error) as e:
        sys.exit(f"Could not continue: {e}")
