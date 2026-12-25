# Card 03: 2-Minute Demo Video Recording Script (Zero Slides — Live Product Only!)

> **Official Guideline Check (Page 3):**
> - **Maximum length:** 2 minutes (aim for **1:50–1:55**)
> - **Rule:** *"Show the product working, **not slides**."*
> - **Exact Pacing:** First 20s (Problem) → Next 70s (Working Software Live From Repo) → Last 30s (Safety Impact & Next Steps)
> - **Before Recording:** Run `python app.py`, open `http://localhost:8000` in Chrome (1280×720 or 1920×1080), keep one terminal window ready to show `python benchmark_failures.py` output if desired.

---

### [0:00 – 0:20] THE PROBLEM ON A REAL INDIAN RURAL HIGHWAY *(20 Seconds)*
* **What's on Screen:** Open `http://localhost:8000` on **Tab 1** with Scenario **1 (NH-16 Night: 6000K White LED Glare + Unlit Cattle)** running at **78 km/h**, cursor pointing briefly to the **LEFT (Standard Raw RGB)** window showing `BLIND IN GLARE`.
* **Spoken Voiceover (~48 words):**
  > *"70.8% of India's road deaths happen on rural roads—and in Odisha, crash severity hit 50.7 deaths per 100 accidents. At night, blinding White LED high beams cut real visibility below 40 meters while vehicles keep driving 80 km/h—outdriving their headlights toward unlit cattle, pedestrians, and stalled tractors."*

---

### [0:20 – 1:30] THE WORKING PRODUCT LIVE FROM OUR REPO *(70 Seconds)*

* **[0:20 – 0:42] Split-Screen Live Glare Shield & `OHI` Safe Speed:**
  * **Action on Screen:** Point to the **RIGHT (`NIVIS`)** canvas catching the unlit obstacle inside glare + point to the live **OHI (`1.97×`)**, **Safe Speed `V_safe` (`50 km/h`)**, and **<8 ms on-device speed**. Drag the Speed Slider down from 78 → 48 km/h so the red `BLIND_OVERSPEED` banner flips live to green `SAFE`!
  * **Voiceover:**
    > *"NIVIS runs 100% offline on any ₹6,000 Android phone—no GPU, no internet, no toll gates. On the left, a standard detector goes blind in glare. On the right, our veiling-glare subtraction and 3-frame night stacking lock onto the unlit hazard while computing live IRC braking physics: OHI—stopping distance divided by real visible distance—dropping the safe speed to 50 km/h."*

* **[0:42 – 1:02] Honest Photon Limit + Tier-2 ₹1,500 `850 nm` NIR Fix + Rain Wiper Rejection:**
  * **Action on Screen:** Switch dropdown to **Scenario 2 (Pitch-Black Black-Clothes Pedestrian)** under **Tier-1 Phone** (show it honestly struggles beyond ~28 m!) → then switch **Sensor Tier** to **Tier-2 (+₹1,500 850 nm NIR Pod)** (watch the black-clothed pedestrian pop out brightly!). Quickly switch to **Scenario 4 (Heavy Monsoon Rain + Wipers)** to show `WIPER SWEEP MASKED` and wet-friction `V_safe` dropping to ~28 km/h!
  * **Voiceover:**
    > *"We don't fake physics: on a pitch-black road, matte-black cotton absorbs 96% of visible light—so our bare phone honestly caps safe speed instead of pretending to see. Plugging in our ₹1,500 850-nanometer NIR USB-C pod solves both black clothes and White LED glare physically. In heavy monsoon rain, wiper sweeps are masked and wet friction automatically cuts safe speed below 30."*

* **[1:02 – 1:15] Night-Vision Cockpit HUD & Live Camera / MP4 Support:**
  * **Action on Screen:** Click **Night-Vision Cockpit HUD** (show the pitch-black/dim-red scotopic-safe mobile screen for 5 seconds) → exit HUD → click **Log Glare Spot → Sanjaya**.
  * **Voiceover:**
    > *"For real rural driving, Night Cockpit mode uses a pitch-black red HUD and voice alerts so the screen never blinds the driver—supporting live phone or USB-C cameras and any uploaded dashcam clip."*

* **[1:15 – 1:30] Crowdsourced CoERS *Sanjaya* Night-Glare Audit Map:**
  * **Action on Screen:** Click **Tab 2 (Odisha Sanjaya Audit Map)** → click a red marker on **NH-16 Khurda / Balugaon** showing `Peak OHI 2.48×` and recommended anti-glare fix → click **Download CoERS Sanjaya GeoJSON**.
  * **Voiceover:**
    > *"Offline 2-kilobyte phone logs from overnight OSRTC buses and patrol cars sync later to map dark glare-blind blackspots across NH-16 and untolled rural roads—exporting directly to IIT Madras's Sanjaya GeoJSON format."*

---

### [1:30 – 1:55] SAFETY IMPACT, HONEST LIMITS & WHAT HAPPENS NEXT *(25 Seconds)*
* **Action on Screen:** Click **Tab 3 (Honest Failure Benchmarks)** showing the generated `benchmark_charts.png` and Honest Limitations box (including Halogen IR & heavy rain), then briefly flash **Tab 4 (₹1,500 850 nm Pod Schematic)**.
* **Voiceover (~55 words):**
  > *"Every result in our repo is reproducible via `benchmark_failures.py`, honestly reporting where bare phones, halogen IR glare, and heavy rain degrade—and how live Safe Speed protection takes over. Next, we will field-test the ₹0 PWA and ₹1,500 NIR pod on OSRTC overnight buses along NH-16 to make dark rural highways stoppable at every speed."*

---

### Recording Checklist Before Uploading to Google Drive
- [ ] Total duration is **under 2:00** (check exact video length!).
- [ ] Zero PowerPoint slides shown—100% live screen recording of `NIVIS`.
- [ ] Upload MP4 to Google Drive → Share as **"Anyone with the link → Viewer"**.
- [ ] Paste the Drive link into **`README.md` Section 7** BEFORE creating the PoC `.zip`!
- [ ] Test the link in an **Incognito browser window**.
