# CoastGuard · Al Dhafra shoreline

**[See one report go from a phone to a verified cleanup →](demo/README.md)**

A beach visitor finds plastic in the sand. A volunteer returns later. How can they tell whether the same litter is still there, who has seen it, or whether someone already removed it?

CoastGuard gives residents, visitors, volunteers and municipal cleanup coordinators a shared map of reported waste. Each pin keeps its own photo evidence, follow-up observations and review history.

![A second browser confirms a sample report while cleanup remains open](demo/active.png)

## How it works

1. **Report.** Place a pin or use browser location, attach up to four photos and describe the waste. The server validates the submission, strips photo metadata and returns a report ID.
2. **Check.** A second browser can add an observation. Corroboration and cleanup are separate. A corroborated report can still need attention.
3. **Resolve.** Visitors can flag removal. The pin stays active until an authorized reviewer approves cleanup. The resolved view keeps the evidence and staff can reopen the case.

The Angular interface talks to a Python HTTP service backed by SQLite. Browser cookies distinguish profiles for this prototype. They cannot establish that two different people visited the site. Empty areas mean no observations were recorded. This version relies on human review. Automated waste detection is future work.

## What we tested

Nine automated backend tests passed. In a separate automated Edge run, a phone-sized browser submitted a photo and a desktop session found the same report. We verified corroboration, repeated removal requests, staff approval and the move from Active to Resolved after refresh. Earlier testing also covered two photos and persistence across a service restart. We have no independent participant results to report yet.

## Run locally

Tested with Python 3.15 and Node.js 26. Use a terminal with Git, Python, npm and Node installed. Internet access is needed for dependencies and street map tiles.

```sh
git clone --single-branch --branch submission/coastguard https://github.com/elamaterasu/tatweer-coastguard-ai.git
cd tatweer-coastguard-ai
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` in Bash.

```sh
python -m pip install -r requirements-waste.txt
npm --prefix frontend ci
npm --prefix frontend run build:waste
python -m unittest discover -s tests -p test_waste_reports.py
```

Set a temporary reviewer token in the same terminal. In PowerShell use `$env:TATWEER_WASTE_REVIEW_TOKEN = [guid]::NewGuid().ToString('N')` and display it privately with `$env:TATWEER_WASTE_REVIEW_TOKEN`. In Bash use `export TATWEER_WASTE_REVIEW_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))')"` and `echo "$TATWEER_WASTE_REVIEW_TOKEN"`.

```sh
python -m backend.waste_server --host 127.0.0.1 --port 8771 --database data/processed/waste/demo.sqlite3
```

Open [the map](http://127.0.0.1:8771/) and submit a sample report. Open a private window for the second visitor. Refresh the map, open the pin, add a follow-up and report removal. Use [staff sign-in](http://127.0.0.1:8771/staff) with your token. Choose **Pending cleanup**, select the report, **Approve cleanup**, then **Save review decision**. Refresh the public map and check **Resolved**. Keep the service on loopback for this local demo.

[Sample image and map credits](demo/README.md#credits)
