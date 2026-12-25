# jobkit

A small job application helper that runs on your computer. It finds vacancies, warns you about problems, fills your contact details and keeps a record. **You press submit.**

## Start

```bash
git clone https://github.com/maruftak/jobkit
cd jobkit
python3 jobkit.py demo          # try it first, no details needed
python3 -m venv .venv && source .venv/bin/activate
pip install playwright          # only needed for fill
python3 jobkit.py setup
python3 jobkit.py check
```

You also need Python 3.10 or newer and, for `fill`, Google Chrome.

## Find and apply

```bash
python3 jobkit.py search "security|soc" --location london
python3 jobkit.py preview JOB_LINK
python3 jobkit.py fill JOB_LINK
python3 jobkit.py sent JOB_LINK      # after you have pressed submit
```

## Good to know

1. Search covers only the 46 employers built in, not the whole job market. Put your own list in `~/.jobkit/boards.json`, for example `{"greenhouse": ["company"], "lever": [], "ashby": []}`.
2. `preview` and `fill` work with Greenhouse, Lever and Ashby links only.
3. Some forms save what is typed before you submit.
4. Warnings are simple text matching. Read the whole advert.
5. Your details stay in `~/.jobkit`. When you fill a form they go to that employer.
6. LinkedIn and Indeed are not supported, because automation can get accounts banned.

MIT licence.
