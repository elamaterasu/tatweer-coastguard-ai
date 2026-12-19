# CoastGuard · Al Dhafra shoreline

**[Open the live demo](https://tatweer-coastguard-demo.onrender.com/)** · **[See one report go from a phone to a verified cleanup →](demo/README.md)**

A beach visitor finds plastic in the sand. A volunteer returns later. How can they tell whether the same litter is still there, who has seen it, or whether someone already removed it?

CoastGuard gives residents, visitors, volunteers and municipal cleanup coordinators a shared map of reported waste. Each pin keeps its own photo evidence, follow-up observations and review history.

![A second browser confirms a sample report while cleanup remains open](demo/active.png)

## Instructor test

Open [the public map](https://tatweer-coastguard-demo.onrender.com/). No installation or account is required. If the service is asleep, allow about a minute for the first page to open. An empty map is a valid starting state. [View the illustrated walkthrough](demo/README.md) if the service is waking up.

**This is a public sandbox.** Use a fictional pin and the [sample litter photo](demo/sample.jpg) (open it and choose **Download raw file**). Avoid personal information and real incidents. [Image credit and licence](demo/README.md#credits). Reports can disappear after inactivity or a restart.

| Step | What to do | What you should see |
| --- | --- | --- |
| 1. Submit | In a normal browser window, select **Report waste** → **Place pin on map**. Tap the shoreline, attach the sample, enter a unique description like “Demo 482 · plastic on sand” and select **Submit report**. Leave photo reuse unchecked. | **Report submitted**, the photo and a report ID. Save the ID or copy **Report link**. |
| 2. Find it | Open the same site in a private window or on a second device. Select **Active** → **Refresh** and open your pin or list item. | The description, ID and photo match. A second tab in the same profile shares the first visitor’s identity. |
| 3. Confirm | In the private window select **Add follow-up observation**, add a note and choose **Submit observation**. | Evidence changes to **Corroborated**. Cleanup remains **Open**. |
| 4. Request cleanup review | Select **Waste removed / no longer visible** → **Submit observation**. Refresh the original window and reopen the report. | **Cleanup reported — awaiting review**. The report stays active. Continue below if you have a reviewer key. |

### Instructor cleanup approval

**Cleanup reported — awaiting review** means a visitor has flagged removal. The pin stays active until a reviewer checks the evidence. This prevents a single mistaken update from hiding a site that still needs attention.

1. Open [CoastGuard Staff](https://tatweer-coastguard-demo.onrender.com/staff) and sign in with the reviewer key supplied privately in the submission. Without a key, you can [view the approval walkthrough](demo/README.md#4--staff-approve-cleanup).
2. Select **Pending cleanup** and **All statuses**, then **Refresh**. Match the report ID from step 1 above. Only review your own test report.
3. Check the history, select **Approve cleanup**, confirm **Mark cleaned up** is selected and click **Save review decision**. Sign out.
4. Refresh the [public map](https://tatweer-coastguard-demo.onrender.com/). Your pin should leave **Active** and appear under **Resolved** with the original photo and history.

## How it works

The Angular interface uses a Python service backed by SQLite. The server validates uploads and removes embedded photo metadata. Browser cookies distinguish profiles for corroboration, so a second profile does not prove a different person visited the site. An empty area means no observations are recorded there.

## What we tested

In a live team test, we submitted a report on a laptop and flagged its removal from an iPhone. The report stayed active pending review. Automated browser tests also covered staff approval, duplicate removal requests and the move to **Resolved**. All ten backend tests passed. Independent usability testing is still pending.

## Planned AI photo verification

We originally planned a computer vision model to help reviewers check whether uploaded photos show shoreline waste. Time constraints prevented us from implementing and testing it for the hackathon. **The current demo uses human review.** Reports can be submitted without an AI check.

In a future release, we plan to train and evaluate the model on local shoreline photos. It would flag images that appear unrelated to the report or are too uncertain to assess, helping reviewers spot potentially misleading submissions. A photo alone cannot establish when or where it was taken, prove a report is genuine, or confirm that a site has been cleaned. Reviewers would consider the model’s suggestion alongside follow-up observations and retain the final decision.
