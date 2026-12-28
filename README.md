# CryoCollar Pro — USB-C Refrigerator Straw Engineering Analysis & Kickstarter Launch Kit

First-principles coupled thermo-fluid, thermodynamic, hydraulic, electrical (USB-C PD), mechanical, and industrial design engineering analysis — plus a complete crowdfunding platform strategy, value-engineered low-cost SKU teardown (`CryoCollar Lite` & `CryoStraw Pure`), unit economics simulator, and ready-to-publish Kickstarter campaign launch kit.

## Key Files

- **`index.html`** / **`refrigerator_straw_complete_report.html`** — 100% self-contained single-page interactive website (`1.4 MB`, zero external CDN dependencies, Metric ↔ Imperial & Light ↔ Dark switchers) featuring:
  - **Part I — Engineering & Physics Report:**
    - Progressive disclosure (**Overview** vs. **Deep Dive** toggle across expandable technical drawers)
    - Live browser-based $0.25\text{ s}$ coupled enthalpy-method PCM, nonlinear Peltier TEC, helical Dean-vortex HX, and Darcy-Weisbach suction simulator
    - Industrial design form-factor concepts (`CryoCollar Pod`, `AeroWand Slim`, `Sidecar Chiller Tower`) and internal mechanical cutaway
    - Complete `CryoCollar Pro — Rev 1.0` Product Requirement Document & Engineering Specification
  - **Part II — Crowdfunding Strategy & Kickstarter Launch Kit (`#crowdfunding`):**
    - Platform comparison scorecard (**Kickstarter** vs. **Indiegogo** vs. **BackerKit** vs. **Direct Shopify/LaunchBoom**) & 3-stage hybrid launch funnel (`$1 VIP Deposit` → `Kickstarter 30-Day Sprint` → `Indiegogo InDemand`)
    - Value-engineered low-cost editions: **`CryoCollar Lite`** (`$29.80` BOM / `$59–$79` pledge, −45% BOM cut via extruded 6063-T5 star-fin Al core + dual flat commercial TECs + single 21700 cell) & **`CryoStraw Pure`** (`$11.80` BOM / `$29` passive freezer-core entry tier), plus line-item 5,000-unit BOM & `$68,500` DFM tooling/certification budget
    - 7-tier Kickstarter reward ladder, margin waterfall, and **Interactive Campaign P&L & NRE Break-Even Simulator**
    - Complete ready-to-publish **Kickstarter Campaign Story Mockup & Copyable Markdown**, **4 Campaign Product Photographs + Hardware Integrity Compliance Checklist**, **2:15 Video Script & Storyboard**, **9-Month EVT→MP Schedule & Risks Disclosure**, **12-Question Backer FAQ**, and **`$1` VIP Pre-Launch & Media Press Kit**
- **`sim_refrigerator_straw.py`** — Reproducible Python thermo-fluid & energy simulation and parameter trade-off sweep suite
- **`build/`** — Modular HTML/CSS/SVG/JS source files and `assemble.py` bundler

## Reproduce Locally

```bash
python3 sim_refrigerator_straw.py
```

Open `index.html` directly in any browser (works fully offline).
