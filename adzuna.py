#!/usr/bin/env python3
"""Search Adzuna for entry level IT and security jobs, leaving out ones already found on Reed.

    python3 adzuna.py --location London --min-salary 28000
Key file ~/.jobkit/adzuna.key: Application ID on line 1, Application Key on line 2.
"""
import argparse, csv, json, re, sys, urllib.parse, urllib.request
import jobkit, reed


def search(app_id, app_key, words, location, min_salary, country):
    query = {"app_id": app_id, "app_key": app_key, "what": words, "where": location, "results_per_page": 50,
             "max_days_old": 30, "distance": 24, "content-type": "application/json"}
    if min_salary:
        query["salary_min"] = min_salary
    url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/1?" + urllib.parse.urlencode(query)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jobkit"}), timeout=30) as r:
        return json.load(r)["results"]


def same(title, employer):
    return re.sub(r"[^a-z0-9]", "", f"{title}{employer}".lower())


def as_row(job):
    title = re.sub(r"<[^>]+>", "", job.get("title", "")).strip()
    return {"posted": job.get("created", "")[:10], "title": title, "employer": job.get("company", {}).get("display_name", ""),
            "location": job.get("location", {}).get("display_name", ""), "from": job.get("salary_min"), "to": job.get("salary_max"),
            "link": job.get("redirect_url", "")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--location", default="London")
    ap.add_argument("--min-salary", type=int, default=28000)
    ap.add_argument("--country", default="gb", choices=["gb", "us", "ca", "au", "de", "nl", "fr", "sg", "nz", "at", "be", "ch", "es", "it", "pl"])
    a = ap.parse_args()
    path = jobkit.HOME / "adzuna.key"
    values = path.read_text(encoding="utf-8").split() if path.exists() else []
    if len(values) != 2:
        raise ValueError(f"Put your Adzuna ID and key on two lines in {path}")
    seen = set()
    other = jobkit.HOME / "reed_jobs.csv"
    if other.exists():
        with other.open(encoding="utf-8") as f:
            seen = {same(r["title"], r["employer"]) for r in csv.DictReader(f)}
    found = []
    for words in reed.SEARCHES:
        for job in search(*values, words, a.location, a.min_salary, a.country):
            row = as_row(job)
            key = same(row["title"], row["employer"])
            if key not in seen and reed.keep({"jobTitle": row["title"], "employerName": row["employer"]}):
                seen.add(key)
                found.append(row)
    out = jobkit.HOME / "adzuna_jobs.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["posted", "title", "employer", "location", "from", "to", "link"])
        w.writeheader()
        for row in sorted(found, key=lambda r: r["posted"], reverse=True):
            w.writerow({k: f"'{v}" if str(v).startswith(("=", "+", "-", "@")) else v for k, v in row.items()})
    print(f"{len(found)} new jobs saved to {out}, newest first")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as e:
        sys.exit(f"Could not continue: {e}")
