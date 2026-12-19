# CoastGuard in action

**One report, two browser sessions, one cleanup decision.** These screenshots come from the running prototype. The incident and location are simulated. The sample photo was taken outside Al Dhafra.

## 1 · A visitor reports plastic in the sand

The visitor places a pin manually, attaches a photo and adds a short description. The second screen shows the saved report. The visitor can decline photo reuse for model training and still submit.

<img src="draft.png" width="320" alt="Phone layout with photo preview, description and submit button"> <img src="saved.png" width="320" alt="Report submitted with pin and photo">

## 2 · A second visitor finds the same pin

In another browser session, a follow-up observation changes the evidence to **Corroborated**. Cleanup remains **Open**.

![Shared map and corroborated report](active.png)

## 3 · Someone reports removal

The visitor selects **Waste removed / no longer visible**. The report stays active while the reviewer checks the evidence. Repeated clicks from the same browser produced only one removal entry in this run.

![Cleanup reported and awaiting review](pending.png)

## 4 · Staff approve cleanup

The reviewer opens the pending report, checks its history and selects **Mark cleaned up**. Staff can include a note or an after-photo before saving.

![Reviewer decision with optional note and after-photo](staff.png)

## 5 · The public map updates

After refresh, the pin leaves **Active**. Under **Resolved**, the same report ID, original photo and history remain available. Look for **Cleaned up** beside the photo.

![Resolved report with original evidence](closed.png)

[Try the live demo with the instructor test](../README.md#instructor-test)

## Credits

The sample photograph is [Plastic trash on the beach](https://commons.wikimedia.org/wiki/File:Plastic_trash_on_the_beach.jpg) by Shellysimpson, taken at Point Pleasant Park. The app re-encoded and displayed it at different sizes. The photograph and its adaptations are available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).
