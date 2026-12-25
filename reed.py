#!/usr/bin/env python3
"""Search Reed for entry level IT and security jobs. Uses your own key from ~/.jobkit/reed.key.

    python3 reed.py --location London --min-salary 28000
Results go to ~/.jobkit/reed_jobs.csv. You apply on Reed or the employer's site.
"""
import argparse, base64, csv, json, re, sys, urllib.parse, urllib.request
import jobkit

SEARCHES = ["junior penetration tester", "graduate cyber security", "junior soc analyst", "junior cyber security analyst",
            "1st line support", "it support technician", "service desk analyst", "graduate it", "junior ai engineer",
            "junior network engineer", "graduate software engineer"]
RELEVANT = r"cyber|secur(ity)? (analyst|engineer|consultant)|soc\b|penetration|(it|application|technical|desktop|1st line|first line) support|service desk|help ?desk|\bit\b|network|systems?\b|software|developer|\bai\b|devops|it technician"
SENIOR = r"senior|\bsr\b|lead|manager|head of|principal|director|architect|security (officer|guard)|door|sales|recruit|care|teach"
TRAINING = r"trainee|training (course|programme)|placement|career change|no experience (needed|required)"


TRAINERS = r"\bITOL\b|newto training|e-careers|learning people|career switch|training"


def search(key, words, location, min_salary):
    query = {"keywords": words, "locationName": location, "resultsToTake": 100, "distanceFromLocation": 15}
    if min_salary:
        query["minimumSalary"] = min_salary
    auth = base64.b64encode(f"{key}:".encode()).decode()
    req = urllib.request.Request("https://www.reed.co.uk/api/1.0/search?" + urllib.parse.urlencode(query),
                                 headers={"Authorization": f"Basic {auth}", "User-Agent": "jobkit"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["results"]


def keep(job):
    """Drop senior roles, unrelated jobs and paid training courses dressed up as jobs."""
    title = job.get("jobTitle", "")
    return bool(not re.search(TRAINERS, job.get("employerName", ""), re.I) and re.search(RELEVANT, title, re.I) and not re.search(SENIOR, title, re.I) and not re.search(TRAINING, title, re.I))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--location", default="London")
    ap.add_argument("--min-salary", type=int, default=28000)
    a = ap.parse_args()
    path = jobkit.HOME / "reed.key"
    if not path.exists():
        raise ValueError(f"Save your Reed key in {path} first")
    key = path.read_text(encoding="utf-8").strip()
    found = {}
    for words in SEARCHES:
        for job in search(key, words, a.location, a.min_salary):
            if keep(job):
                found[job["jobId"]] = job
    out = jobkit.HOME / "reed_jobs.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["posted", "title", "employer", "location", "from", "to", "applications", "link"])
        for j in sorted(found.values(), key=lambda j: j.get("applications") or 0):
            row = [j.get(k) for k in ("date", "jobTitle", "employerName", "locationName", "minimumSalary", "maximumSalary", "applications", "jobUrl")]
            w.writerow([f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v for v in row])
    print(f"{len(found)} jobs saved to {out}, fewest applicants first")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as e:
        sys.exit(f"Could not continue: {e}")
