# CryoCollar Pro — USB-C Refrigerator Straw Engineering Analysis

First-principles coupled thermo-fluid, thermodynamic, hydraulic, electrical (USB-C PD), mechanical, and industrial design engineering analysis for a rechargeable refrigerator straw compatible with cans, longneck bottles, and pint glasses.

## Key Files

- **`index.html`** / **`refrigerator_straw_complete_report.html`** — 100% self-contained single-page interactive engineering report (`370 KB`, zero external CDN dependencies) featuring:
  - Progressive disclosure (**Overview** vs. **Deep Dive** toggle across 13 expandable technical sections)
  - Live browser-based $0.25\text{ s}$ coupled enthalpy-method PCM, nonlinear Peltier TEC, helical Dean-vortex HX, and Darcy-Weisbach suction simulator
  - Industrial design form-factor concepts (`CryoCollar Pod`, `AeroWand Slim`, `Sidecar Chiller Tower`) and internal mechanical cutaway
  - Complete `CryoCollar Pro — Rev 1.0` Product Requirement Document & Engineering Specification
- **`sim_refrigerator_straw.py`** — Reproducible Python thermo-fluid & energy simulation and parameter trade-off sweep suite
- **`build/`** — Modular HTML/CSS/SVG/JS source files and `assemble.py` bundler

## Reproduce Locally

```bash
python3 sim_refrigerator_straw.py
```

Open `index.html` directly in any browser (works fully offline).
