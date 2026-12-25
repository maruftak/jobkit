#!/usr/bin/env python3
"""jobkit: find vacancies, check them, fill the form, keep a record. It never presses submit.

    python3 jobkit.py demo              see it work on a made up advert, no details needed
    python3 jobkit.py check             is this computer ready
    python3 jobkit.py setup             your name, links and CV, stored in ~/.jobkit
    python3 jobkit.py search "soc|security" --location london
    python3 jobkit.py preview JOB_URL   problems to know about and questions to answer
    python3 jobkit.py fill JOB_URL      fill contact details and attach your CV
    python3 jobkit.py sent JOB_URL      record that you submitted it
"""
import argparse, concurrent.futures, csv, datetime, html, importlib.util, json, pathlib, re, shutil, sys, urllib.parse, urllib.request

HOME = pathlib.Path.home() / ".jobkit"
BOARDS = {"greenhouse": """airbnb anthropic bitwarden bugcrowd canonical cloudflare coinbase datadog dropbox elastic figma
          gitlab gocardless hiddenlayer huntress mongodb monzo okta recordedfuture reddit scaleai stripe sumologic tailscale
          togetherai wizinc zscaler
          wise deliveroo tripadvisor graphcore cleo trustpilot form3 multiverse snyk""".split(),
          "lever": ["palantir"],
          "ashby": """openai refractal exponential notion cohere elevenlabs langchain linear lovable multiverse n8n perplexity
          ramp semgrep snyk synthesia vanta socket""".split()}
HOSTS = {"boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
         "jobs.lever.co": "lever", "jobs.ashbyhq.com": "ashby"}
CONTACT = {"first name": "first_name", "last name": "last_name", "full name": "name", "legal name": "name", "name": "name", "email": "email",
           "phone": "phone", "linkedin": "linkedin", "github": "github", "portfolio": "portfolio", "website": "portfolio"}
NO_AI = r"(without|not use|do not use|don't use)\s+(the use of\s+)?(an?\s+)?(ai|llm|chatgpt)\b|without (ai|llm) generat"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jobkit"}), timeout=30) as r:
        return json.load(r)


def plain(text):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(text or ""))).strip()


def parse_url(url):
    u = urllib.parse.urlsplit(url)
    kind = HOSTS.get(u.hostname or "")
    parts = [p for p in u.path.split("/") if p]
    if u.scheme != "https" or not kind:
        raise ValueError("Only https links from Greenhouse, Lever or Ashby are supported")
    if kind == "greenhouse" and len(parts) >= 3 and parts[1] == "jobs":
        board, job = parts[0], parts[2]
    elif kind != "greenhouse" and len(parts) >= 2:
        board, job = parts[0], parts[1]
    else:
        raise ValueError("This looks like a board, not a single vacancy")
    if not all(re.fullmatch(r"[\w-]+(\.[\w-]+)*", x) for x in (board, job)):
        raise ValueError("Unexpected characters in the link")
    return kind, board, job


def fetch_job(url):
    """Return title, advert text and questions. Fails if the vacancy is no longer listed."""
    kind, board, job = parse_url(url)
    if kind == "greenhouse":
        d = get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job}?questions=true")
        return d["title"], plain(d["content"]), [q["label"].strip() for q in d.get("questions", [])]
    if kind == "lever":
        d = get(f"https://api.lever.co/v0/postings/{board}/{job}")
        extra = " ".join(x.get("text", "") + " " + x.get("content", "") for x in d.get("lists", []))
        return d["text"], plain(f"{d.get('descriptionPlain', '')} {extra} {d.get('additionalPlain', '')}"), []
    for j in get(f"https://api.ashbyhq.com/posting-api/job-board/{board}")["jobs"]:
        if j["id"] == job:
            return j["title"], plain(j.get("descriptionPlain")), []
    raise ValueError("This vacancy is no longer listed")


def flags(text):
    """Things a person must see before spending time on an application."""
    out = []
    years = [int(n) for n in re.findall(r"(\d+)\+?\s*(?:or more\s+)?years", text, re.I) if 1 < int(n) < 16]
    if years:
        out.append(f"Mentions {max(years)} years. Check this is not a required minimum")
    for label, pattern in [("No sponsorship stated", r"(not|unable to|cannot)\s+(\w+\s+){0,3}sponsor|no (visa )?sponsorship"),
                           ("Security clearance mentioned", r"security clearance|\bSC cleared|\bDV cleared"),
                           ("Citizenship or permanent right to work mentioned", r"citizen(s|ship)?\b|settled status|permanent (visa|right)"),
                           ("EMPLOYER ASKS FOR ANSWERS WITHOUT AI", NO_AI)]:
        if re.search(pattern, text, re.I):
            out.append(label)
    return out


def known_answer(question, profile):
    q = question.lower().strip(" *✱:?")
    for label, key in CONTACT.items():
        if q in (label, f"{label} url", f"{label} profile"):
            return profile.get(key) or None
    return profile.get("answers", {}).get(question)


def label_pattern(label):
    """Match a form label exactly, allowing "URL", "Profile" and a required mark."""
    return re.compile(rf"^\s*{label}(\s+(url|profile|profile url))?\s*[*✱]?\s*$", re.I)


def fill_page(page, profile):
    """Fill empty, unambiguous contact fields and attach the CV. Never clicks anything."""
    done = []
    for label, key in CONTACT.items():
        box = page.get_by_label(label_pattern(label))
        if profile.get(key) and box.count() == 1 and not box.input_value():
            box.fill(profile[key])
            done.append(label)
    every = page.locator("input[type=file]")
    resume = page.locator("input[type=file][id*=resume i], input[type=file][name*=resume i]")
    target = resume if resume.count() == 1 else every if every.count() == 1 else None
    if profile.get("cv") and target:
        target.set_input_files(str(pathlib.Path(profile["cv"]).expanduser()))
        done.append("CV")
    return done


def form_url(url):
    """The address of the form itself. Greenhouse's embedded form stays put when a company redirects its job page."""
    kind, board, job = parse_url(url)
    if kind == "greenhouse":
        return f"https://job-boards.greenhouse.io/embed/job_app?for={board}&token={job}"
    return f"https://{urllib.parse.urlsplit(url).hostname}/{board}/{job}" + {"lever": "/apply", "ashby": "/application"}[kind]


def fill(url, profile):
    """Fill contact fields and attach the CV in a visible browser. The person reviews and submits."""
    from playwright.sync_api import sync_playwright
    target = form_url(url)
    print("Note: some forms save what is typed before you submit.")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)
        page = browser.new_page()
        page.goto(target, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        done = fill_page(page, profile)
        print("Filled: " + (", ".join(done) or "nothing"))
        input("Check every field, finish the rest and press submit yourself. Press Enter here to close the browser. ")
        browser.close()


FIELDS = [("first_name", "First name"), ("last_name", "Last name"), ("email", "Email"), ("phone", "Phone"),
          ("linkedin", "LinkedIn link"), ("github", "GitHub link"), ("portfolio", "Website"), ("cv", "Path to your CV (PDF or DOCX)")]


def load_profile():
    path = HOME / "profile.json"
    if not path.exists():
        raise ValueError("No profile yet. Run: python3 jobkit.py setup")
    return json.loads(path.read_text(encoding="utf-8"))


def setup():
    HOME.mkdir(mode=0o700, exist_ok=True)
    profile = {key: input(f"{label}: ").strip() for key, label in FIELDS}
    profile["cv"] = profile["cv"].strip("'\"").replace("\\ ", " ")
    if not pathlib.Path(profile["cv"]).expanduser().is_file():
        raise ValueError("That CV file does not exist. Run setup again")
    profile["name"] = f"{profile['first_name']} {profile['last_name']}".strip()
    path = HOME / "profile.json"
    path.touch(mode=0o600)
    path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    print(f"Saved on this computer only: {path}")


def doctor():
    results = [("Python 3.10 or newer", sys.version_info >= (3, 10)),
               ("Playwright, needed for fill (pip install playwright)", importlib.util.find_spec("playwright") is not None),
               ("Google Chrome, needed for fill", bool(shutil.which("google-chrome") or shutil.which("chrome")
                or pathlib.Path("/Applications/Google Chrome.app").exists()
                or pathlib.Path("C:/Program Files/Google/Chrome/Application/chrome.exe").exists())),
               ("Profile and CV", (HOME / "profile.json").exists() and pathlib.Path(load_profile()["cv"]).expanduser().is_file())]
    for label, ok in results:
        print(("ok      " if ok else "MISSING ") + label)


def rows_from(kind, name, data):
    if kind == "greenhouse":
        # Some employers publish links to their own site, so build the Greenhouse link that preview and fill accept.
        return [(j["title"], j["location"]["name"], f"https://job-boards.greenhouse.io/{name}/jobs/{j['id']}") for j in data["jobs"]]
    if kind == "lever":
        return [(j["text"], j.get("categories", {}).get("location", ""), j["hostedUrl"]) for j in data]
    return [(j["title"], j.get("location", ""), j["jobUrl"]) for j in data["jobs"]]


def read_board(board):
    kind, name = board
    url = {"greenhouse": f"https://boards-api.greenhouse.io/v1/boards/{name}/jobs",
           "lever": f"https://api.lever.co/v0/postings/{name}?mode=json",
           "ashby": f"https://api.ashbyhq.com/posting-api/job-board/{name}"}[kind]
    try:
        return board, rows_from(kind, name, get(url))
    except (OSError, ValueError, KeyError, TypeError):
        return board, None


def search(title, location):
    path = HOME / "boards.json"
    boards = json.loads(path.read_text(encoding="utf-8")) if path.exists() else BOARDS
    pairs = [(k, n) for k, names in boards.items() for n in names if re.fullmatch(r"[\w-]+", n)]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = list(pool.map(read_board, pairs))
    hits = sorted({r for _, rows in results for r in rows or []
                   if re.search(title, r[0], re.I) and re.search(location, r[1] or "", re.I)})
    for t, loc, url in hits:
        print(f"{t} | {loc}\n  {url}")
    failed = [name for (_, name), rows in results if rows is None]
    print(f"\n{len(hits)} matches. Searched only these employers: {', '.join(n for _, n in pairs)}")
    if failed:
        print("Could not read: " + ", ".join(failed))


def report(title, advert, questions, profile):
    print(f"\n{title}\n\nCheck first:")
    for w in flags(advert + " " + " ".join(questions)) or ["Nothing flagged. Still read the advert"]:
        print("  " + w)
    print("\nQuestions:")
    for q in questions or ["Read them on the form"]:
        answer = known_answer(q, profile)
        print(f"  {q}  ->  {answer or 'you answer'}")


def record(url, status):
    HOME.mkdir(mode=0o700, exist_ok=True)
    path = HOME / "applications.csv"
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        if new:
            out.writerow(["date", "link", "status"])
        out.writerow([datetime.date.today().isoformat(), url, status])


DEMO = ("Junior Security Analyst at Example Ltd (made up)",
        "We need 3+ years experience. We cannot sponsor visas.", ["First Name", "Do you need sponsorship?"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["demo", "check", "setup", "search", "preview", "fill", "sent"])
    ap.add_argument("value", nargs="?", help="job link, or title words for search")
    ap.add_argument("--location", default="")
    a = ap.parse_args()
    if a.command == "demo":
        report(*DEMO, {"first_name": "Sam"})
    elif a.command == "check":
        doctor()
    elif a.command == "setup":
        setup()
    elif not a.value:
        ap.error("add a job link, or title words for search")
    elif a.command == "search":
        search(a.value, a.location)
    else:
        parse_url(a.value)
        if a.command == "sent":
            record(a.value, "submitted")
            print("Recorded")
            return
        profile = load_profile()
        report(*fetch_job(a.value), profile)
        record(a.value, "prepared")
        if a.command == "fill":
            fill(a.value, profile)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, re.error) as e:
        sys.exit(f"Could not continue: {e}")
