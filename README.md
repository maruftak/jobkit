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

## Automatic mode

```bash
cp auto.example.json ~/.jobkit/auto.json   # check every answer in it
python3 auto.py                            # rehearsal, nothing is sent
python3 auto.py --submit                   # really sends
```

It sends only Greenhouse forms, and only when every required answer is one you wrote. Anything else is listed for you. A sent application cannot be taken back.

## Reed search

Get a free key at reed.co.uk/developers/jobseeker, put it in `~/.jobkit/reed.key`, then run `python3 reed.py`. It lists jobs only. You apply on Reed or the employer's site.

## Adzuna search

Register free at developer.adzuna.com, put your ID and key on two lines in `~/.jobkit/adzuna.key`, then run `python3 adzuna.py`. It skips jobs already found on Reed.

## Good to know

1. Search covers only about 55 employers built in, not the whole job market. Put your own list in `~/.jobkit/boards.json`, for example `{"greenhouse": ["company"], "lever": [], "ashby": []}`.
2. `preview` and `fill` work with Greenhouse, Lever and Ashby links only.
3. Some forms save what is typed before you submit.
4. Warnings are simple text matching. Read the whole advert.
5. Your details stay in `~/.jobkit`. When you fill a form they go to that employer.
6. LinkedIn and Indeed are not supported, because automation can get accounts banned.

MIT licence.
