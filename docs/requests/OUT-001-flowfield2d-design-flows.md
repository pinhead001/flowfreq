# OUT-001 — to flowfield2d: what a design-flow series from flowfreq should look like

- From: flowfreq · To: flowfield2d · Date: 2026-12-16 · Status: **draft, not sent**. The owner places it in
  flowfield2d (as its next `docs/requests/REQ-NNN`) or says it is not wanted.
- Written by a flowfreq session that has not read flowfield2d. Everything below about flowfield2d is a question,
  not a description.
- **How you answer is yours to decide:** in this file under a "Reply" heading, or in your own repository.

## What flowfreq proposes to provide

`docs/superpowers/specs/2026-12-16-design-hydrograph-export-design.md` (built 2026-12-22 as `flowfreq.design_flows`): a
stepped or ramped flow series built from design flows (Bulletin 17C at a gage, a regional regression, a weighted
or transposed estimate), written as a CSV with columns `hours,flow_cfs` and a JSON file beside it giving, for
each plateau, its label, flow, first and last row, method, site and AEP. Flows are in ft3/s and unrounded. The
layout was chosen to match the HEC-RAS 2025 boundary-condition tool; flowfield2d was not consulted.

## Questions

1. Does flowfield2d take an inflow boundary as a time series, as a list of steady flows, or both? In what file
   format and units, and with time from zero or as dates?
2. Does it run steady state by holding a flow until the solution stops changing? If so, does it want hold
   lengths from flowfreq, or does it decide them itself and want only the flows?
3. Does it need more than peak flows: a flood hydrograph shape, a volume, a duration, low flows or
   flow-duration quantiles (`lowflow`, `regime`, flowfreq-report have the last two)?
4. Does it want the provenance (method, AEP, confidence limits, cautions) carried into its own outputs, and if
   so under what keys?
5. Would it take flowfreq as a pinned git dependency and call the function, as methow-temperature does, or read
   files that a person exports?

## What flowfreq will do with the answer

If the proposed CSV serves as it is, nothing more. If flowfield2d reads another layout, the design gains a
writer for it (same series, second format). If it wants a hydrograph shape or volumes, that is a separate
design: flowfreq has no flood-hydrograph method today.
