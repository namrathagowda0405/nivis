# Card 01: Idea Submission — NIVIS (Night Infrared Visibility & IRC Speed)
**Road Safety Innovation Challenge & Hackathon 2027 (CoERS, IIT Madras × PanIIT Odisha Summit 2027)**

---

### 1. Theme
**Safer Speeds on Rural Roads and Highways** *(covering speed management, night visibility, low-cost enforcement/auditing, and rural road design prioritization).*

---

### 2. Problem Definition
On dark rural Indian highways, drivers routinely travel at **75–90 km/h** even when oncoming **6000K White LED high beams**, zero street lighting, or monsoon rain collapse real visibility to **20–45 meters**—making it physically impossible to stop in time for unlit cattle, parked tractor-trolleys, or pedestrians in dark clothing. Fixed speed cameras cost ₹10–15 Lakhs, fail in night glare/rain, and do not exist on untolled rural roads, while bare visible-light smartphone cameras physically hit a photon wall on matte-black clothing in pitch darkness.

---

### 3. Road Users and Place
* **Who Gets Hurt:** Night-time highway and rural vehicle occupants (passenger cars, overnight sleeper buses, heavy trucks, two-wheelers) and unlit vulnerable road users (rural pedestrians in dark clothing, cyclists, stray cattle on warm asphalt, and unlit agricultural tractor-trolleys).
* **Where & When:** **National Highways cutting through rural India** (e.g., **NH-16 Khurda–Balugaon–Rambha, Odisha**) and **untolled 2-lane undivided rural State/District Highways** (e.g., SH-13 Puri–Konark, Cuttack–Athagarh MDR), primarily between **7:00 PM and 5:00 AM** and during monsoon rain/winter mist.

---

### 4. Proposed Solution
**NIVIS** is a **100% offline, ₹0-hardware Mobile Progressive Web App (PWA)** running on any existing **₹6,000 budget Android smartphone** mounted on a windshield, with an optional **₹1,500 plug-and-play `850 nm` Near-Infrared (NIR) USB-C Pod**:
1. **Live Visibility-Bounded Safe Speed (`OHI = d_stop / D_vis`):** Computes live IRC wet/dry braking distance (`d_stop` for cars, heavy trucks/buses, or two-wheelers) vs. live camera-measured visibility (`D_vis` under glare, darkness, and rain) and delivers spoken voice warnings on a **pitch-black/red Night-Vision Cockpit HUD** whenever the driver is outdriving their headlights (`OHI > 1.0`).
2. **Lightweight On-Device Night Vision & `850 nm` Tier-2 Upgrade:** Combines mathematical **Veiling-Glare Halo Subtraction**, **3-Frame Temporal Night-Sight Stacking**, **Wiper-Sweep Rejection**, and **Horizon Pitch Stabilization** on the phone—while the optional **₹1,500 `850 nm` NoIR USB-C Pod** physically blocks >95% of blinding 6000K White LED glare and makes black-cloth pedestrians reflect brightly in NIR.
3. **Crowdsourced NHAI / PWD / CoERS *Sanjaya* Night-Audit Layer:** Silently records 2 KB offline GPS logs of severe glare and `OHI > 1.25` zones and syncs on Wi-Fi/4G to export a **Sanjaya-compatible GeoJSON** prioritizing low-cost rural road fixes (median anti-glare screens, solar lighting, retroreflective chevrons).

---

### 5. Novelty
Unlike static speed signboards, daytime ANPR speed cameras, or ₹2.5L OEM ADAS trained on clean Western lanes, **NIVIS introduces three interconnected breakthroughs**:
1. **Dynamic Physics Speed Ceiling (`OHI`) vs. Static Daytime Limits:** Replaces fixed 80 km/h daytime rules with a real-time visibility-and-friction-coupled Safe Speed (`V_safe`) that explicitly flags `GLARE BLACKOUT` instead of failing silently like standard dashcam AI.
2. **`850 nm` Spectral-Split Optical Physics for Rural India (₹1,500):** Exploits the exact spectral gap between modern **6000K White LED headlights (<3% emission at 850 nm)** and **commercial black cotton clothing (45–80% reflectance at 850 nm)** to simultaneously neutralize oncoming White LED glare and reveal matte-black rural obstacles on a budget phone.
3. **Dual-Use Driver Shield + Free National Night-Audit Infrastructure:** Turns everyday overnight State Transport buses (OSRTC), cabs, and highway patrols into zero-cost rural night-visibility auditors feeding directly into **CoERS IIT Madras's *Sanjaya* GIS workflow**, replacing ₹12 Lakh retroreflectometer vans.

---

### 6. Road Safety Impact
* **Target Outcome:** Eliminate **"overdriving your headlights" (`OHI > 1.0`)** crashes—high-speed nighttime rear-end collisions with stalled unlit trucks/tractors, stray cattle strikes, and dark-clothing pedestrian fatalities on rural highways—while accelerating targeted low-cost anti-glare & night-lighting upgrades on untolled rural corridors.
* **How We Measure It:**
  1. **In-Vehicle Metric:** Percentage reduction in night kilometers driven with `OHI > 1.25` (blind-overspeeding) and median speed reduction during oncoming high-beam glare events (logged automatically on pilot buses/fleets).
  2. **Detection Benchmark Metric:** Reproducible side-by-side gain over standard raw RGB detection across 6 hard rural conditions (e.g., in our PoC benchmark: **100% wiper-sweep rejection (3/3)**, **0 false positives in heavy monsoon rain vs. 10 FP for raw baseline**, and Tier-2 `850 nm` overcoming Tier-1's honest **28.0 m black-cloth photon limit** up to **82.0 m**).
  3. **Corridor Metric:** Post-intervention drop in `peak_ohi` and night crash severity on NH-16 & rural Odisha corridors audited via the exported *Sanjaya* GeoJSON.

---

### 7. Evidence
* **National Data (MoRTH *Road Accidents in India 2024*):** Rural areas account for **70.8% of road deaths**; over-speeding is linked to **~70% of crashes**; National Highways carry **36.6% of deaths** on ~31% of accidents; crash severity rose from 21.6 (2005) to **36.3 deaths/100 accidents (2024)**.
* **Odisha State Data (MoRTH 2025 & NH-16 Audits):** Odisha recorded **6,483 fatalities** in 2025 with a severe **50.7 deaths/100 accidents** (10th worst nationally; 4,266 deaths in rural pockets), with NH-16 audits in Khurda and Ganjam specifically citing poor junction lighting, unauthorized median openings, parked unlit trucks, and stray cattle.
* **Optical & Braking Physics Evidence:** Per **IRC:73 / IRC:SP:84**, a heavy truck/bus at 75 km/h on dry rural asphalt requires ~96 m to stop (and >135 m in monsoon rain, $\mu=0.22$), whereas severe oncoming high-beam glare collapses real visible range to 24–38 m (`OHI > 2.0–4.0×`). Our open reproducible benchmark (`benchmark_failures.py`) empirically verifies both the visible-light black-cloth photon limit (28.0 m Tier-1) and the 850 nm spectral-split recovery, while honestly documenting Halogen IR and heavy-rain limitations.

---

### 8. Feasibility
* **Who Deploys It:**
  * **Phase-1 Pilot (90 Days, Odisha NH-16 & Rural SHs):** **OSRTC (Odisha State Road Transport Corporation)** overnight buses, private highway sleeper-bus/freight fleets, and **Odisha Police / NHAI Route Patrol Vehicles**—with zero-cost night-audit GeoJSON ingested by **State Transport / CoERS *Sanjaya***.
  * **Mass Rollout:** Free offline PWA installable on any rural commuter's ₹6,000 Android smartphone (zero internet cost while driving, <35 MB RAM).
* **Rough Cost & Post-Pilot Sustainability:**
  * **Tier-1 (Bare Phone PWA):** **₹0 hardware** (uses existing driver smartphone + ₹150 windshield clip); near-zero cloud cost (2 KB telemetry sync per hotspot).
  * **Tier-2 (`850 nm` NIR USB-C Pod for Overnight Commercial Buses/Trucks):** **₹1,500/vehicle** (₹600 USB-C NoIR camera + ₹150 850 nm filter + ₹650 12V IR spotlight + ₹100 hood)—**~160× cheaper than OEM ADAS** and **~100× cheaper than roadside speed cameras**.
  * **Post-Pilot Sustainability:** Funded via state Road Safety Fund / fleet-insurance safety discounts (lower night-crash claims pay back the ₹1,500 pod in a single avoided collision) and zero-cost data sharing with NHAI/PWD.
