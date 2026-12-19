"""Tests for flowfreq.qppq.

The one worth reading is ``TestMeltTimingPhaseError``. It pins a measured
finding that contradicts the obvious intuition: grouping the duration curves
by coarse season does not fix a melt-timing offset between donor and target,
it makes it *worse*, because the offset happens inside a four-month season
block. Aligning the timing with a lag is what works. If a future change makes
seasonal grouping look like the fix again, that test should fail.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from flowfreq.qppq import (
    MONTHLY_SEASONS,
    SNOWMELT_SEASONS,
    FlowDurationCurve,
    apply_lag,
    center_of_timing,
    estimate_donor_lag,
    loocv_qppq,
    performance,
    qppq,
    rank_donors,
    seasonal_curves,
)


def synthetic_snowmelt(seed: int, scale: float, phase_days: int = 0, years: int = 8):
    """A snowmelt hydrograph: a spring freshet on a low winter baseflow.

    ``phase_days`` shifts the melt later, which is what a higher, colder
    basin does relative to a lower one.
    """
    index = pd.date_range("2000-10-01", periods=365 * years, freq="D")
    doy = index.day_of_year.to_numpy() + phase_days
    melt = np.exp(-(((doy - 150) % 365) ** 2) / (2 * 45.0**2))
    rng = np.random.default_rng(seed)
    flows = scale * (0.15 + 3.0 * melt) * np.exp(rng.normal(0, 0.25, len(index)))
    return pd.DataFrame({"flow_cfs": flows}, index=index)


@pytest.fixture(scope="module")
def donor() -> pd.DataFrame:
    return synthetic_snowmelt(1, 100.0)


@pytest.fixture(scope="module")
def target_aligned() -> pd.DataFrame:
    return synthetic_snowmelt(2, 60.0)


@pytest.fixture(scope="module")
def target_late() -> pd.DataFrame:
    """Melts 25 days later than the donor."""
    return synthetic_snowmelt(3, 60.0, phase_days=-25)


class TestFlowDurationCurve:
    def test_round_trip_is_the_identity(self, donor):
        """A flow mapped to its probability and back must come back
        unchanged. Everything else in this module rests on it."""
        curve = FlowDurationCurve.from_daily(donor, "donor")
        recovered = curve.flow_at(curve.probability_of(curve.flows))
        np.testing.assert_allclose(recovered, curve.flows, rtol=1e-9)

    def test_curve_decreases_with_exceedance(self, donor):
        curve = FlowDurationCurve.from_daily(donor)
        flows = curve.flow_at([0.01, 0.1, 0.5, 0.9, 0.99])
        assert np.all(np.diff(flows) < 0)

    def test_tied_flows_take_the_mean_of_their_plotting_positions(self):
        """Four days at 5 cfs hold plotting positions 10/11 to 7/11. They used
        to read as 7/11, the wettest of the four."""
        ten = pd.DataFrame(
            {"flow_cfs": [5.0, 5, 5, 5, 6, 7, 8, 9, 10, 11]},
            index=pd.date_range("2000-10-01", periods=10),
        )
        curve = FlowDurationCurve.from_daily(ten)
        np.testing.assert_array_equal(curve.flows, [5.0, 6, 7, 8, 9, 10, 11])
        assert curve.n == 10
        midpoint = (10 + 9 + 8 + 7) / 4 / 11
        assert curve.probability_of([5.0])[0] == pytest.approx(midpoint, rel=1e-12)
        # The other direction reads the same point.
        assert curve.flow_at([midpoint])[0] == pytest.approx(5.0, rel=1e-12)
        # Untied flows keep their own plotting position.
        assert curve.probability_of([6.0])[0] == pytest.approx(6 / 11, rel=1e-12)

    def test_tied_low_flows_are_not_transferred_wet(self):
        """A donor held at a 50 cfs minimum release on its driest 40 % of
        days, in step with a target every day. The tied days used to take the
        wettest of their probabilities, overstating the target's driest 40 %
        by a factor of about two; at the middle of the block they come out
        near the truth."""
        index = pd.date_range("2000-10-01", periods=3650, freq="D")
        z = np.random.default_rng(7).normal(size=len(index))
        target = pd.DataFrame({"flow_cfs": 10.0 ** (0.7 + 0.6 * z)}, index=index)
        donor = pd.DataFrame({"flow_cfs": np.maximum(10.0 ** (1.85 + 0.6 * z), 50.0)}, index=index)
        assert (donor["flow_cfs"] == 50.0).mean() > 0.35
        result = qppq(
            donor, FlowDurationCurve.from_daily(donor), FlowDurationCurve.from_daily(target)
        )
        dry = int(0.4 * len(index))
        transferred = np.sort(result.series["flow_cfs"].to_numpy())[:dry].mean()
        true = np.sort(target["flow_cfs"].to_numpy())[:dry].mean()
        assert transferred == pytest.approx(true, rel=0.10)

    def test_negative_discharge_rejected(self):
        frame = pd.DataFrame(
            {"flow_cfs": [10.0, -1.0, 5.0]}, index=pd.date_range("2000-01-01", periods=3)
        )
        with pytest.raises(ValueError, match="negative discharge"):
            FlowDurationCurve.from_daily(frame)

    def test_all_zero_record_rejected(self):
        frame = pd.DataFrame({"flow_cfs": [0.0, 0.0]}, index=pd.date_range("2000-01-01", periods=2))
        with pytest.raises(ValueError, match="entirely zero flow"):
            FlowDurationCurve.from_daily(frame)

    def test_intermittent_record_reports_zero_fraction(self):
        flows = [0.0] * 20 + list(np.linspace(1.0, 50.0, 80))
        frame = pd.DataFrame({"flow_cfs": flows}, index=pd.date_range("2000-01-01", periods=100))
        curve = FlowDurationCurve.from_daily(frame)
        assert curve.is_intermittent
        assert curve.p_zero == pytest.approx(0.20)

    def test_zero_block_returns_zero_not_a_small_number(self):
        flows = [0.0] * 20 + list(np.linspace(1.0, 50.0, 80))
        frame = pd.DataFrame({"flow_cfs": flows}, index=pd.date_range("2000-01-01", periods=100))
        curve = FlowDurationCurve.from_daily(frame)
        assert curve.flow_at([0.95])[0] == 0.0

    def test_probability_outside_unit_interval_rejected(self, donor):
        curve = FlowDurationCurve.from_daily(donor)
        with pytest.raises(ValueError, match="must lie in"):
            curve.flow_at([1.5])

    def test_missing_column_raises(self):
        with pytest.raises(KeyError, match="flow_cfs"):
            FlowDurationCurve.from_daily(pd.DataFrame({"q": [1.0]}))


class TestSeasonalCurves:
    def test_one_curve_per_season(self, donor):
        curves = seasonal_curves(donor, label="donor")
        assert set(curves) == set(SNOWMELT_SEASONS)

    def test_monthly_grouping(self, donor):
        curves = seasonal_curves(donor, MONTHLY_SEASONS)
        assert len(curves) == 12

    def test_freshet_is_wetter_than_recession(self, donor):
        curves = seasonal_curves(donor)
        assert curves["freshet"].flow_at([0.5])[0] > curves["recession"].flow_at([0.5])[0]

    def test_incomplete_grouping_rejected(self, donor):
        with pytest.raises(ValueError, match="do not cover month"):
            seasonal_curves(donor, {"half": (1, 2, 3, 4, 5, 6)})

    def test_overlapping_grouping_rejected(self, donor):
        with pytest.raises(ValueError, match="in both"):
            seasonal_curves(donor, {"a": tuple(range(1, 13)), "b": (6,)})


class TestQppq:
    def test_transfers_a_series(self, donor, target_aligned):
        result = qppq(
            donor,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_aligned),
        )
        assert len(result.series) == len(donor)
        assert np.all(np.isfinite(result.series["flow_cfs"]))

    def test_transferring_through_the_donors_own_curve_is_the_identity(self, donor):
        """Donor -> probability -> donor must return the donor."""
        curve = FlowDurationCurve.from_daily(donor)
        result = qppq(donor, curve, curve)
        np.testing.assert_allclose(
            result.series["flow_cfs"], result.series["donor_flow_cfs"], rtol=1e-9
        )

    def test_seasonal_and_annual_curves_cannot_be_mixed(self, donor, target_aligned):
        with pytest.raises(ValueError, match="both be single curves"):
            qppq(
                donor,
                seasonal_curves(donor),
                FlowDurationCurve.from_daily(target_aligned),
            )

    def test_seasonal_transfer_labels_each_day(self, donor, target_aligned):
        result = qppq(donor, seasonal_curves(donor), seasonal_curves(target_aligned))
        assert set(result.series["season"]) == set(SNOWMELT_SEASONS)
        assert result.seasonal

    @pytest.mark.parametrize("seasons", [None, MONTHLY_SEASONS], ids=["three", "monthly"])
    def test_seasonal_transfer_skips_the_donors_missing_days(self, donor, target_aligned, seasons):
        """A donor with NaN days (ice, a gap) used to raise IndexError: the
        season labels were taken from every row, the flows from the valid ones."""
        gappy = donor.copy()
        gappy.iloc[100:103] = np.nan
        result = qppq(
            gappy,
            seasonal_curves(gappy, seasons),
            seasonal_curves(target_aligned, seasons),
            seasons=seasons,
        )
        assert len(result.series) == len(donor) - 3
        assert not result.series.index.isin(donor.index[100:103]).any()
        assert np.all(np.isfinite(result.series["flow_cfs"]))
        # Each day keeps its own month's season.
        expected = qppq(
            gappy.dropna(),
            seasonal_curves(gappy, seasons),
            seasonal_curves(target_aligned, seasons),
            seasons=seasons,
        )
        pd.testing.assert_frame_equal(result.series, expected.series)

    def test_annual_transfer_carries_the_phase_error_note(self, donor, target_aligned):
        result = qppq(
            donor,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_aligned),
        )
        assert any("phase error" in note for note in result.notes)


class TestMeltTimingPhaseError:
    """The measured finding, pinned.

    A 25-day melt offset between donor and target is the failure mode QPPQ
    has in a snowmelt basin. These tests record what does and does not fix
    it, because the intuitive answer (group by season) is wrong.
    """

    @staticmethod
    def _score(donor, target, donor_curve, target_curve, seasons=None):
        result = qppq(donor, donor_curve, target_curve, seasons=seasons)
        paired = pd.concat(
            [
                target["flow_cfs"].rename("observed"),
                result.series["flow_cfs"].rename("estimated"),
            ],
            axis=1,
            join="inner",
        ).dropna()
        return performance(paired["observed"], paired["estimated"])

    def test_phase_error_degrades_the_transfer(self, donor, target_aligned, target_late):
        aligned = self._score(
            donor,
            target_aligned,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_aligned),
        )
        late = self._score(
            donor,
            target_late,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_late),
        )
        assert aligned["log_nse"] > 0.8
        assert late["log_nse"] < 0.5, "a 25-day offset should visibly break the transfer"

    def test_coarse_seasons_do_not_help_and_can_hurt(self, donor, target_late):
        """The counterintuitive one. Three four-month seasons are longer
        than the offset being corrected, so both sites stay labelled
        'freshet' and the narrower within-season curve amplifies the
        mismatch instead of absorbing it."""
        annual = self._score(
            donor,
            target_late,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_late),
        )
        three_season = self._score(
            donor, target_late, seasonal_curves(donor), seasonal_curves(target_late)
        )
        assert three_season["log_nse"] <= annual["log_nse"]

    def test_monthly_grouping_helps(self, donor, target_late):
        annual = self._score(
            donor,
            target_late,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_late),
        )
        monthly = self._score(
            donor,
            target_late,
            seasonal_curves(donor, MONTHLY_SEASONS),
            seasonal_curves(target_late, MONTHLY_SEASONS),
            seasons=MONTHLY_SEASONS,
        )
        assert monthly["log_nse"] > annual["log_nse"]

    def test_lag_alignment_is_what_actually_fixes_it(self, donor, target_aligned, target_late):
        """Shifting the donor by the estimated lag should recover close to
        the skill the no-offset pair gets."""
        best_lag = int(estimate_donor_lag(target_late, donor).iloc[0]["lag_days"])
        assert 20 <= best_lag <= 30, f"should recover the imposed 25-day offset, got {best_lag}"

        lagged = apply_lag(donor, best_lag)
        corrected = self._score(
            lagged,
            target_late,
            FlowDurationCurve.from_daily(lagged),
            FlowDurationCurve.from_daily(target_late),
        )
        uncorrected = self._score(
            donor,
            target_late,
            FlowDurationCurve.from_daily(donor),
            FlowDurationCurve.from_daily(target_late),
        )
        assert corrected["log_nse"] > uncorrected["log_nse"] + 0.4
        assert corrected["log_nse"] > 0.8


class TestTimingTools:
    def test_center_of_timing_is_in_the_melt_season(self, donor):
        table = center_of_timing(donor)
        mean_ct = table.loc[table["complete"], "center_of_timing_dowy"].mean()
        # Water year starts Oct 1; a late-May freshet is around day 230-280.
        assert 200 < mean_ct < 320

    def test_center_of_timing_detects_the_offset(self, donor, target_late):
        donor_ct = center_of_timing(donor)
        target_ct = center_of_timing(target_late)
        difference = (
            target_ct.loc[target_ct["complete"], "center_of_timing_dowy"].mean()
            - donor_ct.loc[donor_ct["complete"], "center_of_timing_dowy"].mean()
        )
        assert 15 < difference < 35, "should see roughly the imposed 25-day offset"

    def test_incomplete_years_are_flagged_not_computed(self):
        index = pd.date_range("2000-10-01", periods=100, freq="D")
        frame = pd.DataFrame({"flow_cfs": np.ones(100)}, index=index)
        table = center_of_timing(frame)
        assert not table["complete"].any()
        assert table["center_of_timing_dowy"].isna().all()

    @staticmethod
    def _melt_year() -> pd.DataFrame:
        """One complete water year with a snowmelt peak on day 240."""
        index = pd.date_range("2000-10-01", "2001-09-30", freq="D")
        dowy = np.arange(1, len(index) + 1)
        flow = 20 + 300 * np.exp(-((dowy - 240) ** 2) / (2 * 25.0**2))
        return pd.DataFrame({"flow_cfs": flow}, index=index)

    @staticmethod
    def _by_date(frame: pd.DataFrame) -> int:
        """Day of the water year on which half the recorded volume has passed."""
        cumulative = frame["flow_cfs"].dropna().sort_index().cumsum()
        day = cumulative.index[np.searchsorted(cumulative.to_numpy(), 0.5 * cumulative.iloc[-1])]
        return (day - pd.Timestamp("2000-10-01")).days + 1

    def test_complete_year_is_complete(self):
        full = self._melt_year()
        row = center_of_timing(full).iloc[0]
        assert row["center_of_timing_dowy"] == self._by_date(full)
        assert row["n_days"] == 365
        assert bool(row["complete"])

    @pytest.mark.parametrize("how", ["absent", "nan"])
    def test_missing_days_are_counted_as_days_and_flag_the_year(self, how):
        """15 missing December days used to shift the center 15 days early
        (222 rather than 237) and the year still read complete."""
        full = self._melt_year()
        gap = full.loc["2000-12-10":"2000-12-24"].index
        if how == "absent":
            frame = full.drop(gap)
        else:
            frame = full.copy()
            frame.loc[gap, "flow_cfs"] = np.nan
        row = center_of_timing(frame).iloc[0]
        assert row["center_of_timing_dowy"] == self._by_date(frame) == 237
        assert row["n_days"] == 350
        assert not bool(row["complete"])

    def test_rows_out_of_date_order_give_the_same_answer(self):
        """Two downloads concatenated newest first used to give day 67."""
        full = self._melt_year()
        shuffled = pd.concat([full.loc["2001-04-01":], full.loc[:"2001-03-31"]])
        pd.testing.assert_frame_equal(center_of_timing(shuffled), center_of_timing(full))

    def test_duplicate_dates_are_refused(self):
        full = self._melt_year()
        with pytest.raises(ValueError, match="duplicate"):
            center_of_timing(pd.concat([full, full.iloc[:5]]))

    def test_estimate_donor_lag_returns_the_whole_profile(self, donor, target_late):
        """Not just the argmax: a flat or double-peaked profile means the
        lag is not identified, and that has to be visible."""
        profile = estimate_donor_lag(target_late, donor, max_lag_days=30)
        assert len(profile) == 61
        assert set(profile.columns) == {"lag_days", "spearman", "n_concurrent"}

    def test_apply_lag_shifts_the_index(self, donor):
        shifted = apply_lag(donor, 10)
        assert (shifted.index[0] - donor.index[0]).days == 10


class TestDonorRankingAndScoring:
    def test_ranks_the_better_correlated_donor_first(self, donor, target_aligned, target_late):
        ranked = rank_donors(
            target_aligned, {"aligned_twin": donor, "offset": apply_lag(donor, 60)}
        )
        assert ranked.iloc[0]["donor"] == "aligned_twin"

    def test_thin_overlap_is_flagged_not_dropped(self, donor):
        short = donor.iloc[:10]
        ranked = rank_donors(short, {"donor": donor}, min_concurrent_days=365)
        assert not bool(ranked.iloc[0]["sufficient"])
        assert ranked.iloc[0]["n_concurrent"] == 10

    def test_thin_overlap_has_nan_scores_and_ranks_last(self, donor):
        """As the docstring says. A 3-day donor used to be scored, and an
        unrelated one ranked first in 20 % of trials on three days."""
        target = donor.iloc[:400]
        rng = np.random.default_rng(5)
        unrelated = pd.DataFrame(
            {"flow_cfs": 10.0 ** rng.normal(size=400)},
            index=donor.index[397:797],
        )
        # The three shared days rise together, so their correlation is perfect.
        unrelated.iloc[:3, 0] = np.sort(unrelated.iloc[:3, 0].to_numpy())
        target = target.copy()
        target.iloc[397:400, 0] = np.sort(target.iloc[397:400, 0].to_numpy())
        ranked = rank_donors(target, {"unrelated": unrelated, "twin": donor})
        assert list(ranked["donor"]) == ["twin", "unrelated"]
        thin = ranked.set_index("donor").loc["unrelated"]
        assert thin["n_concurrent"] == 3
        assert not bool(thin["sufficient"])
        assert np.isnan(thin["pearson_log"]) and np.isnan(thin["spearman"])

    def test_no_candidates_gives_an_empty_ranking(self, donor):
        ranked = rank_donors(donor, {})
        assert ranked.empty
        assert list(ranked.columns) == [
            "donor",
            "n_concurrent",
            "pearson_log",
            "spearman",
            "sufficient",
        ]

    def test_performance_of_a_perfect_estimate(self):
        observed = np.array([1.0, 5.0, 10.0, 50.0, 100.0])
        metrics = performance(observed, observed)
        assert metrics["nse"] == pytest.approx(1.0)
        assert metrics["log_nse"] == pytest.approx(1.0)
        assert metrics["kge"] == pytest.approx(1.0)
        assert metrics["pbias"] == pytest.approx(0.0)

    def test_performance_shape_mismatch_raises(self):
        with pytest.raises(ValueError, match="shape mismatch"):
            performance([1.0, 2.0], [1.0])

    def test_log_nse_and_nse_disagree_on_low_flow_error(self):
        """Why all of them are reported. This estimate is exact at high flow
        and wrong by up to a factor of ten at low flow -- the regime that
        limits habitat. NSE calls it near-perfect; log-NSE is materially
        worse, and the dry-end bias is the one that actually shows the
        problem for what it is."""
        observed = np.array([1.0, 2.0, 5.0, 100.0, 500.0])
        estimated = np.array([10.0, 12.0, 14.0, 100.0, 500.0])
        metrics = performance(observed, estimated)

        assert metrics["nse"] > 0.99, "NSE is blind to this"
        assert metrics["nse"] - metrics["log_nse"] > 0.3, "log-NSE should see it"
        assert metrics["pbias_dry"] > 100.0, "dry-end bias should be unmissable"


class TestLoocv:
    def test_scores_every_site(self, donor, target_aligned):
        table = loocv_qppq({"a": donor, "b": target_aligned}, seasonal=False)
        assert set(table["site"]) == {"a", "b"}
        assert {"log_nse", "kge", "pbias_dry"} <= set(table.columns)

    def test_needs_two_sites(self, donor):
        with pytest.raises(ValueError, match="at least two sites"):
            loocv_qppq({"only": donor})

    def test_records_which_donor_was_used(self, donor, target_aligned):
        table = loocv_qppq({"a": donor, "b": target_aligned}, seasonal=False)
        assert set(table["donor"]) <= {"a", "b"}
        assert not (table["site"] == table["donor"]).any(), "a site cannot donate to itself"

    def test_seasonal_default_survives_a_donor_with_missing_days(self, donor, target_aligned):
        gappy = donor.copy()
        gappy.iloc[100:103] = np.nan
        table = loocv_qppq({"a": gappy, "b": target_aligned})
        assert set(table["site"]) == {"a", "b"}
        assert table["seasonal"].all()

    def test_site_without_a_sufficient_donor_is_not_scored(self, donor, target_aligned, caplog):
        """The default chooser no longer picks a donor on a thin overlap."""
        short = target_aligned.iloc[:100]
        sites = {"short": short, "a": donor, "b": target_aligned}
        with caplog.at_level("WARNING", logger="flowfreq.qppq"):
            table = loocv_qppq(sites, seasonal=False)
        assert list(table["site"]) == ["a", "b"]
        assert "short" not in set(table["donor"])
        assert "no donor shares" in caplog.text
