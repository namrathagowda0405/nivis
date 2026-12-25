# NIVIS — Tier-2 Hardware Add-On Specification
## ₹1,500 Plug-and-Play `850 nm` Near-Infrared (NIR) Spectral-Split USB-C Pod

> **Transparency Note:** Tier-1 (`₹0` Bare-Phone Mode) runs immediately on any budget Android phone with zero add-on hardware. Tier-2 (`₹1,500` USB-C NIR Pod) is our hardware-ready optical upgrade designed to physically overcome the visible-light photon limit of matte-black clothes and blinding 6000K White LED headlights.

---

### 1. Why Visible-Light Phone Cameras Alone Hit a Hard Physics Wall
1. **Black-Cloth Photon Limit:** Commercial black cotton/polyester dyes absorb **~96–97%** of visible light (`400–700 nm`). Beyond ~25–35 m in pitch darkness, almost zero visible photons bounce back to a cheap CMOS sensor.
2. **White LED Glare Overlap:** Modern 6000K automotive White LEDs (GaN blue diode + YAG:Ce yellow phosphor) concentrate **>97%** of their blinding glare in `420–700 nm`—the exact same visible band.

### 2. The `850 nm` Spectral-Split Breakthrough
- **Black Clothes Reflect Strongly at 850 nm:** Standard black cotton and dark cattle hide reflect **45%–80%** of `850 nm` NIR light, turning invisible matte-black pedestrians light grey/white in the camera feed.
- **White LED High Beams Physically Vanish:** Because White LEDs emit **near-zero energy at 850 nm**, placing a ₹150 **850 nm narrow bandpass filter** over a NoIR USB-C camera blocks **>95% of oncoming White LED glare** before light even reaches the silicon sensor.
- **Zero Blinding to Oncoming Drivers:** A focused 12V `850 nm` IR headlight pod illuminates the rural road **50–75 m ahead** completely invisibly to human eyes.
- **Honest Residual Limits:** Older Indian tungsten **Halogen** headlights emit significant 850 nm IR (glare reduced, not eliminated), and **heavy monsoon rain / dense fog** still scatter 850 nm waves—where the phone's **Live `OHI` Safe Speed Engine** takes over automatically.

---

### 3. Complete Bill of Materials (BOM — Pilot Unit Cost: ₹1,500)

| # | Component | Exact Specification | Qty | Unit Cost (₹) | Role |
| :-: | :--- | :--- | :-: | :-: | :--- |
| 1 | **USB-C UVC NoIR Camera Module** | 720p/1080p OV2710 or IMX291 USB UVC board **without IR-cut filter** (plug-and-play via Android USB-C OTG) | 1 | ₹600 | Captures 850 nm NIR stream directly into `NIVIS` PWA via standard WebRTC/UVC |
| 2 | **850 nm Narrow Bandpass Optical Filter** | 850 nm ± 25 nm glass optical filter (OD3 visible blocking 400–740 nm), M12 lens mount | 1 | ₹150 | Physically strips >95% of blinding 6000K White LED glare before sensor |
| 3 | **12V Focused 850 nm IR Illuminator** | 12W–15W narrow-beam (30°) 850 nm LED array with 12V cigarette-lighter / headlight tap | 1 | ₹650 | Illuminates unlit black-clad pedestrians/cattle up to 60–75 m invisibly |
| 4 | **Windshield Clip + Sun/Glare Hood** | Matte-black 3D-printed / acrylic anti-reflection lens shroud + suction mount | 1 | ₹100 | Prevents interior dashboard reflections on windshield glass |
| | **Total Pilot Hardware Cost** | *Plugs into driver's existing ₹6,000 Android phone* | | **₹1,500** | *~160× cheaper than ₹2.5L OEM ADAS; ~15× cheaper than thermal* |

---

### 4. Plug-and-Play Connection Architecture
1. Clip the **NoIR USB-C Camera + 850 nm Filter** behind the upper windshield (inside wiper sweep zone) and plug into the Android phone's USB-C port via OTG.
2. Mount the weatherproof **12V 850 nm IR Illuminator** behind the front grille / bumper (aimed at low-beam cut-off angle, 12V fused accessory line — zero ECU/OBD tampering).
3. Open **NIVIS PWA** on the phone → tap **Switch Camera** → select `USB UVC NoIR Camera` → toggle **Tier-2 (850 nm NIR)** mode.
4. Safety: 850 nm LEDs at 12W spread over a 30° beam remain well within IEC 62471 Exempt/Risk-Group-1 eye-safety thresholds at >1 m distance.
