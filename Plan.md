---
title: Column Salt Precipitation Analysis Plan
tags:
  - smb
  - precipitation
  - kraton
  - paper-plan
status: in-progress
aliases:
  - SMB Salt Precipitation Plan
---

# Column Salt Precipitation Analysis Plan

Related notes: [[salt-precipitation-deep-research-report]] and [[Kraton A vs B Column Salt Precipitation Report]]

> [!summary]
> This plan adds an explicit `Na2SO4` tracer to the SMB model, screens for in-column precipitation risk with a report-driven solubility surrogate, and generates paper-ready markdown and figure artifacts for Kraton cases `A` and `B`.

## Research Question

- Both experiments used `7 g/L` `Na2SO4` in the feed, but only one flow setting precipitated salt.
- The code update needs to answer where precipitation risk localizes inside the SMB columns and whether the two operating points separate because of solvent composition and local transport, not just bulk feed concentration.

## Modeling Scope

- v1 targets in-column precipitation screening, not a downstream crystallizer or full PBM.
- The SMB base case remains backward compatible for existing 4-component notebooks.
- The precipitation workflow is opt-in and extends the component order to `GA, MA, Na2SO4, Water, MeOH`.
- The thermodynamic closure uses the provisional surrogate from [[salt-precipitation-deep-research-report]]:
  - `C* = 0.19 * exp(-5 z_meoh) * exp(0.015 * (T - 25))`
  - basis: `kg Na2SO4 / kg salt-free solvent`
- The risk metric is `supersaturation_index = salt_gL / C*_gL`.

## Assumptions

- Default experimental salt level: `salt_feed_gL = 7.0`
- Default analysis temperature: `25.0 C`
- Primary target zones: `2` and `4`
- First-pass interpretation uses a screening metric, not a fully fitted electrolyte thermodynamic model.
- If the model fails to reproduce the observed precipitation trend between `A` and `B`, the markdown report must call that out as a model-data gap.

## Code Changes

- Add salt-tracer fields to `SMBConfig` and map components by name rather than position.
- Keep acid metrics and optimization constraints tied to named acids only.
- Extend isotherm parameter handling to append a numerically safe near-inert salt tracer.
- Add `src/smb_precipitation.py` for:
  - `zone_precip_points`
  - `zone_precip_time`
  - `zone_precip_summary`
  - column heatmaps and A-vs-B hotspot comparison plots
  - markdown report export for Obsidian
- Restore `src/smb_unsteady.py` so existing startup notebooks can run again and emit precipitation outputs.
- Export the new APIs from `src/__init__.py`.

## Notebook Mapping

- Primary paper notebook: [[SMB_local_sensitivity_analysis+precipitation]]
  Path: `Kraton Feed/SMB_local_sensitivity_analysis+precipitation.ipynb`
- Startup/support notebook: [[SMB_KratonFeed_unsteady_startup_10cycles]]
  Path: `Kraton Feed/SMB_KratonFeed_unsteady_startup_10cycles.ipynb`
- Report output note: [[Kraton A vs B Column Salt Precipitation Report]]
  Planned path: `Kraton Feed/reports/column_precipitation/Kraton A vs B Column Salt Precipitation Report.md`

## Output Artifacts

- Per-case CSVs:
  - `zone_precip_points`
  - `zone_precip_time`
  - `zone_precip_summary`
- Per-case figures:
  - supersaturation/activity heatmap
  - MeOH wt% heatmap
- Comparison figures:
  - A-vs-B ranked hotspot panel with shared scales
- Markdown notes:
  - `Plan.md`
  - [[Kraton A vs B Column Salt Precipitation Report]]

## Validation Plan

- Backward compatibility:
  - 4-component builds still load and solve without precipitation fields.
- Salt-mode build:
  - 5-component builds place `Na2SO4` in the feed map and exclude it from acid metrics.
- Numerical sanity:
  - higher local `Na2SO4` should not reduce `supersaturation_index`
  - higher local methanol fraction should lower `C*`
- Workflow smoke test:
  - Kraton `A` and `B` solve end-to-end
  - CSV and PNG outputs are written without manual edits
  - markdown report note is generated automatically

## Paper Writing Notes

> [!note]
> The strongest paper narrative is not “same feed, different result” by itself. The stronger claim is “same salt load, different internal solvent and transport history, therefore different local supersaturation risk.”

- Report the hottest zone, column, and time for each case.
- Compare the supersaturation and MeOH heatmaps directly.
- Separate what is model-supported from what still needs thermodynamic fitting or experimental confirmation.
