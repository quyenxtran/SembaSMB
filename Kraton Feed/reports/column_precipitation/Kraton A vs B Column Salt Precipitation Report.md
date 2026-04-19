---
title: Kraton A vs B Column Salt Precipitation Report
tags:
  - smb
  - precipitation
  - kraton
status: draft
aliases:
  - Kraton A vs B Column Salt Precipitation Report
---

# Kraton A vs B Column Salt Precipitation Report

Related research: [[salt-precipitation-deep-research-report]]

> [!summary]
> This note compares Kraton `A` and `B` with an explicit `Na2SO4` tracer inside the SMB columns.
> `C*` is a provisional report-driven surrogate, so disagreement with lab behavior should be treated as a model gap, not a data error.

> [!warning]
> The current surrogate keeps both Kraton `A` and `B` below the precipitation threshold (`supersaturation_index <= 1`).
> This means the model does **not** yet reproduce the observed lab difference, so treat the result as a thermodynamic/transport model gap rather than a contradiction in the experiments.

## Case Summary

| case | peak_zone | peak_column | peak_max_S | peak_time_at_max_S | peak_exceedance_fraction | peak_max_meoh_wt_pct |
| --- | --- | --- | --- | --- | --- | --- |
| A | 4 | 6 | 0.411012 | 0 | 0 | 98.7149 |
| B | 4 | 8 | 0.411712 | 3.73334 | 0 | 95.4946 |

## Ranked Hot Spots

| case | zone | column | max_S | time_at_max_S | exceedance_fraction | max_meoh_wt_pct | precipitating |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B | 4 | 8 | 0.411712 | 3.73334 | 0 | 95.4946 | False |
| A | 4 | 6 | 0.411012 | 0 | 0 | 98.7149 | False |
| A | 4 | 7 | 0.411012 | 9.4 | 0 | 99.6485 | False |
| B | 4 | 7 | 0.403779 | 0 | 0 | 75.4532 | False |
| B | 2 | 2 | 0.402409 | 4.8 | 0 | 96.9734 | False |
| B | 2 | 3 | 0.402292 | 6.4 | 0 | 89.2704 | False |
| A | 2 | 3 | 0.401663 | 3.76 | 0 | 97.1435 | False |
| A | 2 | 2 | 0.401625 | 3.76 | 0 | 99.4869 | False |
| A | 4 | 8 | 0.0526209 | 9.4 | 0 | 99.8088 | False |

## Where Does Salt Precipitate Inside The Columns?

- `Na2SO4` risk localizes where `supersaturation_index = salt_gL / C*` exceeds `1.0`.
- Compare the supersaturation heatmaps with the MeOH wt% heatmaps to distinguish solvent-driven risk from tracer accumulation.
- Use the hotspot panel to identify which zone-column segments separate case `A` from case `B`.

## Figures

### Case A
![[Kraton Feed/reports/column_precipitation/artifacts/A/A_supersaturation_heatmap.png]]

![[Kraton Feed/reports/column_precipitation/artifacts/A/A_meoh_heatmap.png]]

### Case B
![[Kraton Feed/reports/column_precipitation/artifacts/B/B_supersaturation_heatmap.png]]

![[Kraton Feed/reports/column_precipitation/artifacts/B/B_meoh_heatmap.png]]

### A vs B
![[Kraton Feed/reports/column_precipitation/artifacts/comparison/A_vs_B_hotspot_comparison.png]]

## Model Notes

- `C*` follows the research-note surrogate `0.19 * exp(-5 z_meoh) * exp(0.015 * (T - 25))` in kg/kg salt-free solvent.
- This v1 workflow screens in-column precipitation risk. It does not model nucleation, crystal growth, or downstream slurry handling.
