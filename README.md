# CoastGuard · Al Dhafra shoreline

**[See one report go from a phone to a verified cleanup →](demo/README.md)**

A beach visitor finds plastic in the sand. A volunteer returns later. How can they tell whether the same litter is still there, who has seen it, or whether someone already removed it?

CoastGuard gives residents, visitors, volunteers and municipal cleanup coordinators a shared map of reported waste. Each pin keeps its own photo evidence, follow-up observations and review history.

![A second browser confirms a sample report while cleanup remains open](demo/active.png)

## Instructor test · 3 minutes

Open the public **onrender.com** address supplied by the team. No installation or Render account is needed to test an existing deployment. If the service is asleep, allow about a minute for the first page to open. An empty map is a valid starting state. [View the illustrated walkthrough](demo/README.md) if the service is waking up.

**This is a public sandbox.** Use a fictional pin and the [sample litter photo](demo/sample.jpg) (open it and choose **Download raw file**). Avoid personal information and real incidents. [Image credit and licence](demo/README.md#credits). Reports can disappear after inactivity or a restart.

| Step | What to do | What you should see |
| --- | --- | --- |
| 1. Submit | In a normal browser window, select **Report waste** → **Place pin on map**. Tap the shoreline, attach the sample, enter a unique description like “Demo 482 · plastic on sand” and select **Submit report**. Leave photo reuse unchecked. | **Report submitted**, the photo and a report ID. Save the ID or copy **Report link**. |
| 2. Find it | Open the same site in a private window or on a second device. Select **Active** → **Refresh** and open your pin or list item. | The description, ID and photo match. A second tab in the same profile shares the first visitor’s identity. |
| 3. Confirm | In the private window select **Add follow-up observation**, add a note and choose **Submit observation**. | Evidence changes to **Corroborated**. Cleanup remains **Open**. |
| 4. Request cleanup review | Select **Waste removed / no longer visible** → **Submit observation**. Refresh the original window and reopen the report. | **Cleanup reported — awaiting review**. The report stays active. Public testing ends here. |
| 5. Staff only | A team member opens the same site with `/staff` appended, signs in privately and selects **Pending cleanup** → the matching report → **Approve cleanup** → **Save review decision**. | Refresh the public map. The report is gone from **Active** and appears under **Resolved** with **Cleaned up**, the photo and history. |

If location permission is denied, use manual placement. If submission fails, enable first-party cookies and reload. If the service has restarted, submit a fresh sample. [See the staff steps in screenshots](demo/README.md#4--staff-approve-cleanup).

## Hackathon submission guide

Use the following text in the corresponding form fields. Fill in the team’s actual contact details separately.

| Field | Suggested answer |
| --- | --- |
| Project name | CoastGuard — Al Dhafra shoreline waste reporting |
| Problem | A photo of litter alone leaves cleanup teams guessing where to go and whether the site still needs attention. Visitors also need a way to see what happened after they reported it. |
| Who it helps | Al Dhafra residents and beach visitors, volunteer cleanup groups and municipal teams coordinating shoreline work. |
| What we built | A shared map where people can report waste with photos, add independent observations and follow a report through staff-reviewed cleanup. |
| How it works | Angular displays reports from a Python service backed by SQLite. Visitors place a pin, upload photos and describe the waste. Another browser can corroborate it. A reviewer checks removal evidence before the report moves to Resolved. |
| How we tested | We ran automated tests and exercised the workflow in separate Edge browser sessions, including a phone-sized viewport. We checked photo submission, corroboration, repeated removal requests and staff approval. We have no independent participant results yet. |
| Repository | [Submission branch](https://github.com/elamaterasu/tatweer-coastguard-ai/tree/submission/coastguard) |
| Working MVP | [Public screenshot walkthrough](https://github.com/elamaterasu/tatweer-coastguard-ai/blob/submission/coastguard/demo/README.md). Add the public HTTPS service URL after checking it in a signed-out browser. |
| Limitations and next steps | The free demo has temporary storage. We plan to test with local volunteers, add durable hosting and evaluate photo recognition. The current workflow uses human review. |

**For the real-user testing field**, invite someone to complete steps 1–4 without coaching. Ask “At what point did you think the report was closed?” Record the device, steps completed, any obstacle and one suggestion. If they only viewed screenshots, describe this as walkthrough feedback. Replace the testing text only with observations you collected.

## Host the app on Render · team setup

[Deploy the submission branch to Render](https://render.com/deploy?repo=https://github.com/elamaterasu/tatweer-coastguard-ai/tree/submission/coastguard)

1. Sign in with GitHub. Confirm the repository is `elamaterasu/tatweer-coastguard-ai` and branch is `submission/coastguard`. If needed, use **New → Blueprint**, select that branch and the root `render.yaml`. Limit repository access to this project.
2. Check the preview shows one **Free** Docker web service and no paid resources. Apply the Blueprint. The Docker build compiles Angular and serves it alongside the Python API on the assigned port.
3. When the status is **Live**, copy the service’s public **https://…onrender.com** URL. Open it signed out and run steps 1–4. The dashboard, deploy button and localhost links are for setup only.
4. The service’s **Environment** section holds the generated `TATWEER_WASTE_REVIEW_TOKEN`. Use it privately for step 5. Never put it in GitHub or the submission. Share the public app URL and walkthrough with instructors.
5. [Free hosting limits](https://render.com/docs/free) include sleep after 15 idle minutes and loss of local SQLite data on sleep, restart or redeploy. Complete the test in one session. Manual deploys prevent README edits from resetting the demo. Suspend the service after judging.


## How it works

1. **Report.** Place a pin or use browser location, attach up to four photos and describe the waste. The server validates the submission, strips photo metadata and returns a report ID.
2. **Check.** A second browser can add an observation. Corroboration and cleanup are separate. A corroborated report can still need attention.
3. **Resolve.** Visitors can flag removal. The pin stays active until an authorized reviewer approves cleanup. The resolved view keeps the evidence and staff can reopen the case.

The Angular interface talks to a Python HTTP service backed by SQLite. Browser cookies distinguish profiles for this prototype. They cannot establish that two different people visited the site. Empty areas mean no observations were recorded. This version relies on human review. Automated waste detection is future work.

## What we tested

Ten automated backend tests passed. In a separate automated Edge run, a phone-sized browser submitted a photo and a desktop session found the same report. We verified corroboration, repeated removal requests, staff approval and the move from Active to Resolved after refresh. Earlier testing also covered two photos and persistence across a service restart. We have no independent participant results to report yet.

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
