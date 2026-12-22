# Leave-one-out comparison of ungaged methods over a state's gage network

Proposed 2026-12-16. Approved by the owner 2026-12-22, with the proposed answers to the open questions.

## Intent

Roadmap section 5.2 leaves open a "leave-one-out validation harness for each method on a state's gage network",
reporting bias and RMSE in log space by AEP so that method choice is evidence-based per region. The parts exist
separately: `validation.wave_qa.dar_loocv` (drainage-area ratio), `transfer_variance.leave_one_out` (the
variance-weighted blend), `qppq.loocv_qppq` (daily series) and `wave_qa.summarize_log_errors`. Nothing runs them
on one network with one definition of "observed" and prints them side by side.

Non-goals: a new transfer method, QPPQ (daily flows, a different question), changing any default method order.

## One table

`flowfreq.validation.method_loo.compare_methods(network, library, aeps, ...) -> pd.DataFrame`, one row per
(site, AEP, method) with `log_obs` (the site's own Bulletin 17C quantile), `log_est`, the method, the region and
why a method gave no estimate at that site. Methods, each with the held-out gage's own record unused:

1. `regression`: the regional equation at the gage's characteristics;
2. `dar`: `dar_loocv`;
3. `regression_weighted_transfer`: the existing function, nearest eligible donor;
4. `blend`: `transfer_variance.leave_one_out`.

`summarize(frame, by=("region", "method", "aep"))` wraps `summarize_log_errors` and adds the count and, where a
method reports a variance, the coverage of its 90 percent interval. A method is compared with another only on
the sites both estimated; the summary gives both the common-site and the all-site figures and says which is which.

## The network

A frame with one row per gage: site, region, coordinates, HUC8, the regression's characteristics, the at-site
quantiles and their `variance_log`, and the connections for the blend. Building it needs peaks and
characteristics, so it is a tool's job (`tools/build_loo_network.py ST`), written once to
`data/loo_network/<ST>.csv` with its sources and date; the library function and its tests never touch the network.

## Acceptance

A synthetic network where the answer is known (flows generated from the regression with a known model error and
a known pair dissimilarity): each method's RMSE falls where theory puts it, the blend's is the smallest, and a
method that silently used the held-out gage's own quantile would show RMSE 0 and fail the test. Then one real
state, for the record, in `docs/`.

## Open questions for the owner

- First state. Proposed: Washington, where `tools/build_wa_gls_dataset.py` already assembles most of the frame.
- Whether the at-site quantile's own sampling variance is subtracted from each method's error (as
  `leave_one_out`'s coverage does) or reported beside it. Proposed: beside it.
