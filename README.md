# CoastGuard · Al Dhafra shoreline

**[Open the live demo](https://tatweer-coastguard-demo.onrender.com/)** · **[See one report go from a phone to a verified cleanup →](demo/README.md)**

A beach visitor finds plastic in the sand. A volunteer returns later. How can they tell whether the same litter is still there, who has seen it, or whether someone already removed it?

CoastGuard gives residents, visitors, volunteers and municipal cleanup coordinators a shared map of reported waste. Each pin keeps its own photo evidence, follow-up observations and review history.

![A second browser confirms a sample report while cleanup remains open](demo/active.png)

## Instructor test · 3 minutes

Open [the public map](https://tatweer-coastguard-demo.onrender.com/). No installation or Render account is needed to test an existing deployment. If the service is asleep, allow about a minute for the first page to open. An empty map is a valid starting state. [View the illustrated walkthrough](demo/README.md) if the service is waking up.

**This is a public sandbox.** Use a fictional pin and the [sample litter photo](demo/sample.jpg) (open it and choose **Download raw file**). Avoid personal information and real incidents. [Image credit and licence](demo/README.md#credits). Reports can disappear after inactivity or a restart.

| Step | What to do | What you should see |
| --- | --- | --- |
| 1. Submit | In a normal browser window, select **Report waste** → **Place pin on map**. Tap the shoreline, attach the sample, enter a unique description like “Demo 482 · plastic on sand” and select **Submit report**. Leave photo reuse unchecked. | **Report submitted**, the photo and a report ID. Save the ID or copy **Report link**. |
| 2. Find it | Open the same site in a private window or on a second device. Select **Active** → **Refresh** and open your pin or list item. | The description, ID and photo match. A second tab in the same profile shares the first visitor’s identity. |
| 3. Confirm | In the private window select **Add follow-up observation**, add a note and choose **Submit observation**. | Evidence changes to **Corroborated**. Cleanup remains **Open**. |
| 4. Request cleanup review | Select **Waste removed / no longer visible** → **Submit observation**. Refresh the original window and reopen the report. | **Cleanup reported — awaiting review**. The report stays active. Public testing ends here. |
| 5. Staff only | A team member opens the same site with `/staff` appended, signs in privately and selects **Pending cleanup** → the matching report → **Approve cleanup** → **Save review decision**. | Refresh the public map. The report is gone from **Active** and appears under **Resolved** with **Cleaned up**, the photo and history. |

If location permission is denied, use manual placement. If submission fails, enable first-party cookies and reload. If the service has restarted, submit a fresh sample. [See the staff steps in screenshots](demo/README.md#4--staff-approve-cleanup).

## What “Cleanup reported — awaiting review” means

A visitor has said the waste is gone. The report stays **Active** until a staff member checks that observation. There is no timer or automatic approval. This keeps one mistaken or misleading update from hiding a site that still needs attention.

### Instructor cleanup approval

Copy the block below into the private instructor description. Fill in the reviewer key there only. It grants staff access to the whole demo, so keep it out of this public README.

```text
CoastGuard cleanup approval test
Reviewer key:

1. Open https://tatweer-coastguard-demo.onrender.com/ and submit a sample report.
   Save its report ID. In a private window, open the same report and select
   Waste removed / no longer visible → Submit observation.
2. Visit https://tatweer-coastguard-demo.onrender.com/staff and sign in
   with the reviewer key above. No Render account is needed.
3. Choose Pending cleanup and All statuses. Select Refresh if needed.
   Open only your test report and check its ID and history.
4. Select Approve cleanup → Mark cleaned up → Save review decision.
   Sign out of the staff dashboard.
5. Refresh the public map. The report should leave Active and appear
   under Resolved with its original photo and history.
```

### Team setup and review

1. **Team reviewer only.** In the [Render dashboard](https://dashboard.render.com/), open the CoastGuard web service → **Environment**. Privately copy the existing value of `TATWEER_WASTE_REVIEW_TOKEN`. Avoid editing it or redeploying, which can clear the demo database.
2. Open [CoastGuard Staff](https://tatweer-coastguard-demo.onrender.com/staff), paste the token and select **Sign in**. Set **Show** to **Pending cleanup** and **Evidence** to **All statuses**. Select **Refresh** if needed.
3. Match the report ID and read the history. If the waste was removed, select **Approve cleanup**, check that **Mark cleaned up** is selected, optionally add a note or after-photo, then select **Save review decision**. Sign out.
4. Refresh the [public map](https://tatweer-coastguard-demo.onrender.com/). The pin leaves **Active** and appears under **Resolved**. Its original photos and history remain available for the life of the demo database.

If the original report was false, use **Review report → Dismiss report**, enter the reason and save the decision. A visitor seeing no waste later does not establish that the original report was false. If the evidence is unclear, leave the case open for follow-up.

## Planned AI photo verification

We originally planned a computer vision model to help reviewers check whether uploaded photos show shoreline waste. Time constraints prevented us from implementing and testing it for the hackathon. **The current demo uses human review.** Reports can be submitted without an AI check.

In a future release, we plan to train and evaluate the model on local shoreline photos. It would flag images that appear unrelated to the report or are too uncertain to assess, helping reviewers spot potentially misleading submissions. A photo alone cannot establish when or where it was taken, prove a report is genuine, or confirm that a site has been cleaned. Reviewers would consider the model’s suggestion alongside follow-up observations and retain the final decision.

## Hackathon submission guide

Use the following text in the corresponding form fields. Fill in the team’s actual contact details separately.

| Field | Suggested answer |
| --- | --- |
| Project name | CoastGuard — Al Dhafra shoreline waste reporting |
| Problem | A photo of litter alone leaves cleanup teams guessing where to go and whether the site still needs attention. Visitors also need a way to see what happened after they reported it. |
| Who it helps | Al Dhafra residents and beach visitors, volunteer cleanup groups and municipal teams coordinating shoreline work. |
| What we built | A shared map where people can report waste with photos, add independent observations and follow a report through staff-reviewed cleanup. |
| How it works | Angular displays reports from a Python service backed by SQLite. Visitors place a pin, upload photos and describe the waste. Another browser can corroborate it. A reviewer checks removal evidence before the report moves to Resolved. |
| How we tested | In a team test of the live app, we submitted a report on a laptop and reported removal from an iPhone. The server kept the report open for staff review. Separate automated browser tests covered corroboration, repeated removal requests and staff approval. Independent participant testing is still pending. |
| Repository | [Submission branch](https://github.com/elamaterasu/tatweer-coastguard-ai/tree/submission/coastguard) |
| Working MVP | [Live public app](https://tatweer-coastguard-demo.onrender.com/) · [Screenshot walkthrough](https://github.com/elamaterasu/tatweer-coastguard-ai/blob/submission/coastguard/demo/README.md) |
| Limitations and next steps | Time constraints left AI photo verification for a future release. We plan to flag potentially misleading photos for human review, test with local volunteers and add durable storage. |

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
