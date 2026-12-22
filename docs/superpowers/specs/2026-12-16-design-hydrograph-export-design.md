# Design-flow hydrograph table for hydraulic models

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions. The owner chose the shape the same day: flowfreq writes a
hydrograph table; the HEC-RAS 2025 `.h5` is written elsewhere, from a template of the model's own.

## Intent

A steady-state-by-ramp hydraulic run takes a flow series that holds at each design flow long enough to reach
equilibrium and ramps between them. Today the flows are copied by hand out of a flowfreq report into the
boundary-condition tool. This writes the series from a set of estimates, with where each flow came from.

Non-goals: writing or reading HDF5, any h5py dependency, boundary-line geometry, a flood hydrograph shape (unit
hydrograph, volume-duration); this is a stepped series of peak flows, not an event.

## Function

`flowfreq.design_flows.stepped_hydrograph(flows, *, hold_hours, ramp_hours=0.0, dt_hours=1.0, order="ascending")
-> pd.DataFrame` with columns `hours` and `flow_cfs`:

- `flows`: a mapping of label to flow in ft3/s, for example `{"Q10%": 4210.0, "Q1%": 9870.0}`. A helper,
  `flows_from_estimate(estimate, aeps)`, takes them from a Bulletin 17C fit, a regression, a weighted or a
  transposed estimate, pairing AEPs through `aep.match_aep`. Which limit to take (the estimate, or the upper
  confidence limit) is an argument with no default beyond the estimate.
- `hold_hours`: one number or one per flow. The first hold starts at hour 0 and the last runs to the end; a ramp
  is linear between holds. Total span is the sum of the holds plus `ramp_hours` times one less than the number of
  flows. These are the semantics of the boundary-condition tool's `stepramp`, so the two agree by construction.
- Refused with `ValueError`: no flows, a flow that is not finite or is negative, a hold or `dt_hours` that is not
  positive, a hold or ramp that is not a whole number of timesteps.

`write_hydrograph(frame, path, provenance)` writes `hours,flow_cfs` as CSV and, beside it, a JSON file: for each
plateau the label, the flow, the hold's first and last row index (the last is the equilibrium timestep to read
results at), the method, the site, the AEP and `flowfreq.__version__`. `flowfreq design-hydrograph` is the CLI
form, and it prints the equivalent `--flows` and `--holds-hr` lists.

## Units and rounding

Flows are written as given, not rounded: a report rounds to three figures for print and a model should get the
same number on every rerun. ft3/s only; a metric model converts on its side, and the column name says the unit.

## Acceptance

The table for four flows with holds of 191, 72, 72 and 97 hours and a 48-hour ramp has the span, the plateau
lengths and the equilibrium indexes that the boundary-condition tool reports for the same arguments; this is
computed by hand in the test, since that tool is not a dependency.

## Open questions for the owner

- Settled 2026-12-22: no report section here, since reports moved to flowfreq-report on 2026-12-19.
- Whether the order should default to ascending or to the order given.
- The sibling request `docs/requests/OUT-001-flowfield2d-design-flows.md` asks flowfield2d what it reads; if it
  wants another column layout, this function gains a writer, not a second hydrograph.
