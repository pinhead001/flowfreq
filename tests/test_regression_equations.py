"""Tests for flowfreq.regression: schema, evaluation, library, jurisdictions.

Every equation here is synthetic. No published coefficients are used or implied.
"""

from __future__ import annotations

import json
import math

import pytest

from flowfreq.regression import (
    JURISDICTIONS,
    WAVE_NAMES,
    Citation,
    EquationsUnavailable,
    OutOfRangeError,
    RegressionEquation,
    Variable,
    available_states,
    evaluate,
    evaluate_weighted,
    jurisdiction,
    load_state,
    wave,
)
from flowfreq.regression.library import parse_state

CIT = Citation(publication="Synthetic test report", table="T1")


def _eq(**kw):
    base = dict(
        region_code="R1",
        aep=0.01,
        intercept=2.0,
        variables=(
            Variable("DRNAREA", "log10", "mi2", 1.0, 1000.0),
            Variable("PRECIP", "identity", "in"),
        ),
        coefficients=(0.7, 0.01),
        citation=CIT,
    )
    base.update(kw)
    return RegressionEquation(**base)


class TestSchema:
    def test_citation_required(self):
        with pytest.raises(ValueError):
            Citation(publication="", table="T1")

    @pytest.mark.parametrize(
        "kw",
        [
            {"aep": 1.0},
            {"coefficients": (0.7,)},
            {"covariance": ((1.0,),)},
            {"bias_correction": 0.0},
            {"variables": (Variable("A"), Variable("A")), "coefficients": (1.0, 1.0)},
        ],
    )
    def test_invalid(self, kw):
        with pytest.raises(ValueError):
            _eq(**kw)

    def test_unknown_transform(self):
        with pytest.raises(ValueError):
            Variable("A", transform="sqrt")

    def test_round_trip_from_dict(self):
        d = {
            "region_code": "R1",
            "aep": 0.01,
            "intercept": 2.0,
            "variables": [
                {"code": "DRNAREA", "transform": "log10", "minimum": 1.0, "maximum": 1000.0}
            ],
            "coefficients": [0.7],
            "citation": {"publication": "Synthetic", "table": "T1"},
            "covariance": [[0.01, 0.0], [0.0, 0.001]],
            "model_error_variance": 0.04,
            "n_sites": 50,
        }
        eq = RegressionEquation.from_dict(d)
        assert eq.covariance == ((0.01, 0.0), (0.0, 0.001))


class TestEvaluate:
    def test_value(self):
        est = evaluate(_eq(), {"DRNAREA": 100.0, "PRECIP": 30.0})
        assert est.log_flow == pytest.approx(2.0 + 0.7 * 2.0 + 0.01 * 30.0)
        assert est.flow_cfs == pytest.approx(10**est.log_flow)
        assert not est.extrapolated and est.interval is None

    def test_log10_plus1_transform(self):
        eq = _eq(variables=(Variable("STORAGE", "log10_plus1"),), coefficients=(-1.0,))
        assert evaluate(eq, {"STORAGE": 9.0}).log_flow == pytest.approx(1.0)

    def test_missing_characteristic(self):
        with pytest.raises(KeyError, match="PRECIP"):
            evaluate(_eq(), {"DRNAREA": 100.0})

    @pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
    @pytest.mark.parametrize("allow", [False, True])
    def test_a_non_finite_input_is_refused(self, bad, allow):
        """NaN compares False with both limits, so it used to pass the range check."""
        with pytest.raises(ValueError, match="DRNAREA must be a finite number"):
            evaluate(_eq(), {"DRNAREA": bad, "PRECIP": 30.0}, allow_extrapolation=allow)
        limited = _eq(applicability=(Variable("LC19IMP", "identity", "%", 0.0, 10.0),))
        with pytest.raises(ValueError, match="LC19IMP must be a finite number"):
            evaluate(limited, {"DRNAREA": 100.0, "PRECIP": 30.0, "LC19IMP": bad})

    def test_out_of_range_raises_then_records(self):
        with pytest.raises(OutOfRangeError, match="DRNAREA"):
            evaluate(_eq(), {"DRNAREA": 5000.0, "PRECIP": 30.0})
        est = evaluate(_eq(), {"DRNAREA": 5000.0, "PRECIP": 30.0}, allow_extrapolation=True)
        assert est.extrapolated and "max" in est.out_of_range[0]

    def test_interval_from_sep(self):
        est = evaluate(_eq(sep_log=0.2), {"DRNAREA": 100.0, "PRECIP": 30.0})
        lo, hi = est.interval
        assert lo * hi == pytest.approx(est.flow_cfs**2)
        assert hi / est.flow_cfs == pytest.approx(10 ** (1.6448536 * 0.2), rel=1e-6)
        assert est.interval_method == "average standard error of prediction"

    def test_site_specific_interval_uses_t(self):
        cov = ((0.01, 0.0, 0.0), (0.0, 0.001, 0.0), (0.0, 0.0, 0.0))
        est = evaluate(
            _eq(covariance=cov, model_error_variance=0.04, n_sites=23),
            {"DRNAREA": 100.0, "PRECIP": 30.0},
        )
        sd = math.sqrt(0.04 + 0.01 + 0.001 * 4.0)
        from scipy import stats

        assert est.interval[1] / est.flow_cfs == pytest.approx(10 ** (stats.t.ppf(0.95, 20) * sd))
        assert est.interval_method.startswith("site-specific")

    def test_weighted(self):
        a = evaluate(_eq(), {"DRNAREA": 10.0, "PRECIP": 0.0})
        b = evaluate(_eq(), {"DRNAREA": 1000.0, "PRECIP": 0.0})
        # The default averages the flows (the owner's decision of 2026-12-07; it was the
        # logarithms until then).
        assert evaluate_weighted([(0.5, a), (0.5, b)]) == pytest.approx(
            (a.flow_cfs + b.flow_cfs) / 2
        )
        assert evaluate_weighted([(0.5, a), (0.5, b)], space="log") == pytest.approx(
            math.sqrt(a.flow_cfs * b.flow_cfs)
        )
        assert evaluate_weighted([(0.5, a), (0.5, b)], space="linear") == pytest.approx(
            (a.flow_cfs + b.flow_cfs) / 2
        )
        with pytest.raises(ValueError):
            evaluate_weighted([(0.4, a), (0.4, b)])


class TestJurisdictions:
    def test_56_with_one_wave_each(self):
        assert len(JURISDICTIONS) == 56
        assert len({j.code for j in JURISDICTIONS}) == 56
        assert {j.wave for j in JURISDICTIONS} == set(WAVE_NAMES)
        assert sum(j.is_territory for j in JURISDICTIONS) == 5

    def test_wave1_order(self):
        assert [j.code for j in wave("1")] == ["WA", "OR", "ID", "MT"]

    def test_unknown(self):
        with pytest.raises(KeyError):
            jurisdiction("ZZ")
        with pytest.raises(KeyError):
            wave("9")


class TestLibrary:
    @pytest.mark.parametrize("code", ["WA", "OR", "ID", "MT", "CO", "NV", "AZ", "NM", "WY", "UT"])
    def test_states_are_populated(self, code):
        """Every populated state (Wave 1, then Wave 2 as each lands) has left
        'pending': equations, a cited source, and each equation evaluates in range.
        Replaces a pending-tuple loop that, once all four Wave 1 states were
        populated, iterated over nothing."""
        states = available_states()
        assert states[code] in ("partial", "verified"), states[code]
        lib = load_state(code)
        assert lib.equations
        assert lib.source_reports
        for eq in lib.equations:
            site = {
                v.code: (
                    math.sqrt(v.minimum * v.maximum)
                    if v.minimum is not None and v.maximum is not None and v.minimum > 0
                    else (v.minimum + v.maximum) / 2
                )
                for v in eq.variables
            }
            q = evaluate(eq, site).flow_cfs
            if eq.form == "constant":  # NV region 6 Q2, printed Q=0
                assert q == eq.constant_cfs, (code, eq.region_code, eq.aep)
                continue
            assert math.isfinite(q) and q > 0, (code, eq.region_code, eq.aep)

    def test_a_pending_state_raises_on_lookup(self):
        lib = parse_state(
            {"schema_version": 1, "state": "NV", "status": "pending", "equations": []}
        )
        with pytest.raises(EquationsUnavailable, match="no equations transcribed"):
            lib.equation("anything", 0.01)

    def test_unstarted_state(self):
        with pytest.raises(EquationsUnavailable, match="wave has not started"):
            load_state("GU")

    def test_populated_library(self, tmp_path):
        eq = {
            "region_code": "R1",
            "aep": 0.01,
            "intercept": 2.0,
            "variables": [{"code": "DRNAREA"}],
            "coefficients": [0.7],
            "citation": {"publication": "Synthetic", "table": "T1"},
        }
        data = {
            "schema_version": 1,
            "state": "wa",
            "status": "partial",
            "equations": [eq, {**eq, "aep": 0.5}],
        }
        (tmp_path / "WA.json").write_text(json.dumps(data))
        lib = load_state("WA", data_dir=tmp_path)
        assert lib.regions == ["R1"] and lib.aeps("R1") == [0.5, 0.01]
        assert lib.equation("R1", 0.01).intercept == 2.0
        with pytest.raises(EquationsUnavailable):
            lib.equation("R1", 0.002)

    @pytest.mark.parametrize(
        "data, match",
        [
            ({"schema_version": 2, "state": "WA", "status": "pending"}, "schema_version"),
            ({"schema_version": 1, "state": "WA", "status": "done"}, "unknown status"),
            ({"schema_version": 1, "state": "WA", "status": "verified"}, "no equations"),
        ],
    )
    def test_parse_rejects(self, data, match):
        with pytest.raises(ValueError, match=match):
            parse_state(data)


class TestScaleOffset:
    """``Variable.scale`` and ``Variable.offset``: the value is ``T(scale*x + offset)``."""

    def _one(self, var, coef=1.0):
        return _eq(variables=(var,), coefficients=(coef,), intercept=0.0)

    def test_defaults(self):
        v = Variable("A")
        assert (v.scale, v.offset) == (1.0, 0.0)

    def test_scale_only(self):
        # (ELEV/1000)**0.5 at ELEV=4000 ft: 0.5 * log10(4)
        eq = self._one(Variable("ELEV", "log10", "ft", scale=0.001), 0.5)
        assert evaluate(eq, {"ELEV": 4000.0}).log_flow == pytest.approx(0.5 * math.log10(4.0))

    def test_offset_only(self):
        # (GUTTER + 0.1)**2
        eq = self._one(Variable("GUTTER", "log10", offset=0.1), 2.0)
        assert evaluate(eq, {"GUTTER": 0.9}).log_flow == pytest.approx(0.0)
        assert evaluate(eq, {"GUTTER": 9.9}).log_flow == pytest.approx(2.0)

    def test_scale_and_offset(self):
        # (FOREST/100 + 1)**-0.8 at FOREST=60 %: -0.8 * log10(1.6)
        eq = self._one(Variable("FOREST", "log10", "%", 0.0, 100.0, scale=0.01, offset=1.0), -0.8)
        est = evaluate(eq, {"FOREST": 60.0})
        assert est.log_flow == pytest.approx(-0.8 * math.log10(1.6), abs=1e-15)
        assert est.inputs == {"FOREST": 60.0}

    def test_identity_with_offset(self):
        eq = self._one(Variable("X", "identity", scale=2.0, offset=-20.0), 0.1)
        assert evaluate(eq, {"X": 15.0}).log_flow == pytest.approx(0.1 * (30.0 - 20.0))

    @pytest.mark.parametrize("x", [0.0, 0.5, 9.0, 123.456])
    @pytest.mark.parametrize("scale", [1.0, 0.01])
    def test_log10_plus1_is_log10_with_offset_1(self, x, scale):
        alias = Variable("S", "log10_plus1", scale=scale)
        explicit = Variable("S", "log10", scale=scale, offset=1.0)
        assert alias.apply(x) == explicit.apply(x)
        a = evaluate(self._one(alias, -1.3), {"S": x})
        b = evaluate(self._one(explicit, -1.3), {"S": x})
        assert a.log_flow == b.log_flow

    def test_log10_plus1_with_extra_offset_adds(self):
        assert Variable("S", "log10_plus1", offset=1.0).apply(8.0) == pytest.approx(1.0)

    @pytest.mark.parametrize(
        "var, x",
        [
            (Variable("A", "log10"), 0.0),
            (Variable("A", "log10"), -5.0),
            (Variable("ELEV", "log10", scale=0.001), 0.0),
            (Variable("X", "log10", offset=-20.0), 20.0),
            (Variable("X", "log10", offset=-20.0), 10.0),
            (Variable("F", "log10", scale=0.01, offset=1.0), -100.0),
            (Variable("S", "log10_plus1"), -1.0),
        ],
    )
    def test_nonpositive_argument_raises(self, var, x):
        with pytest.raises(ValueError, match=f"{var.code}.*needs"):
            var.apply(x)
        # Extrapolation cannot rescue an argument that has no logarithm.
        with pytest.raises(ValueError, match="R1 AEP 0.01"):
            evaluate(self._one(var), {var.code: x}, allow_extrapolation=True)

    def test_error_names_the_argument(self):
        with pytest.raises(
            ValueError,
            match=r"F: log10 argument -0\.5 is not positive; log10 needs 0\.01\*F \+ 1 > 0",
        ):
            Variable("F", scale=0.01, offset=1.0).apply(-150.0)

    def test_negative_scale_applies(self):
        # NSS's (-1*(BDF-13))^b: log10(13 - BDF).
        assert Variable("BDF", scale=-1.0, offset=13.0).apply(3.0) == pytest.approx(1.0)

    def test_negative_scale_out_of_domain_names_the_code(self):
        v = Variable(code="BDF", transform="log10", scale=-1.0, offset=13.0)
        with pytest.raises(ValueError, match="BDF: log10 argument"):
            v.apply(14.0)

    @pytest.mark.parametrize(
        "kw", [{"scale": 0.0}, {"scale": math.inf}, {"scale": -math.inf}, {"offset": math.nan}]
    )
    def test_invalid_scale_offset(self, kw):
        with pytest.raises(ValueError):
            Variable("A", **kw)

    def test_range_checked_on_raw_value(self):
        # Limits are in published units (percent), not in the scaled (fraction + 1) space.
        eq = self._one(Variable("FOREST", "log10", "%", 0.0, 100.0, scale=0.01, offset=1.0))
        assert not evaluate(eq, {"FOREST": 99.0}).extrapolated
        with pytest.raises(OutOfRangeError, match="FOREST=150.0 > max 100.0"):
            evaluate(eq, {"FOREST": 150.0})

    def test_covariance_in_transformed_basis(self):
        from scipy import stats

        eq = _eq(
            variables=(Variable("F", "log10", scale=0.01, offset=1.0),),
            coefficients=(1.0,),
            covariance=((0.01, 0.0), (0.0, 0.25)),
            model_error_variance=0.04,
            n_sites=30,
        )
        est = evaluate(eq, {"F": 60.0})
        t = math.log10(1.6)
        sd = math.sqrt(0.04 + 0.01 + 0.25 * t * t)
        assert est.interval[1] / est.flow_cfs == pytest.approx(10 ** (stats.t.ppf(0.95, 28) * sd))

    def test_json_round_trip(self):
        v = Variable("FOREST", "log10", "%", 0.0, 100.0, scale=0.01, offset=1.0)
        d = json.loads(json.dumps(v.to_dict()))
        assert d["scale"] == 0.01 and d["offset"] == 1.0
        assert Variable(**d) == v
        eq = RegressionEquation.from_dict(
            {
                "region_code": "R1",
                "aep": 0.01,
                "intercept": 0.0,
                "variables": [d],
                "coefficients": [-0.8],
                "citation": {"publication": "Synthetic", "table": "T1"},
            }
        )
        assert eq.variables == (v,)
        assert evaluate(eq, {"FOREST": 60.0}).log_flow == pytest.approx(-0.8 * math.log10(1.6))

    def test_to_dict_omits_defaults(self):
        d = {"code": "DRNAREA", "transform": "log10", "units": "mi2", "minimum": 1.0}
        assert Variable(**d).to_dict() == d
        assert "scale" not in Variable("A", offset=1.0).to_dict()
        assert "offset" not in Variable("A", scale=2.0).to_dict()

    def test_legacy_variable_dict_unchanged(self):
        # A variable written before scale/offset existed loads with the defaults and
        # evaluates exactly as the old ``TRANSFORMS[transform](x)`` did.
        from flowfreq.regression.equations import TRANSFORMS

        for t, x in [("log10", 250.0), ("log10_plus1", 3.7), ("identity", 42.0)]:
            assert Variable(**{"code": "A", "transform": t}).apply(x) == TRANSFORMS[t](x)

    def test_packaged_files_evaluate_as_before(self):
        # Every packaged equation that does not rescale evaluates exactly as the
        # pre-scale/offset evaluator did.
        from flowfreq.regression.equations import TRANSFORMS
        from flowfreq.regression.library import DATA_DIR

        for path in sorted(DATA_DIR.glob("*.json")):
            for eq in load_state(path.stem).equations:
                if eq.form == "constant":  # NV region 6 Q2 = 0; TestConstantForm
                    continue
                if any(
                    v.scale != 1.0 or v.offset != 0.0 or v.exponent is not None or v.times
                    for v in eq.variables
                ):
                    continue
                vals = {}
                for v in (*eq.variables, *eq.applicability):
                    lo = v.minimum if v.minimum is not None else 1.0
                    hi = v.maximum if v.maximum is not None else lo
                    vals[v.code] = (lo + hi) / 2 if lo <= 0 else math.sqrt(lo * hi)
                old = eq.intercept + sum(
                    b * TRANSFORMS[v.transform](vals[v.code])
                    for b, v in zip(eq.coefficients, eq.variables)
                )
                assert evaluate(eq, vals).log_flow == pytest.approx(old, rel=0, abs=1e-12)


class TestPowerTransform:
    """``transform="power"``: the value is ``(scale*x + offset) ** exponent``.

    It expresses a raw power inside the log-linear sum, ``Q = 10**(a - b*A**-c)``.
    The numbers are synthetic.
    """

    def _eq(self, var, coef, intercept=3.0, **kw):
        return _eq(variables=(var,), coefficients=(coef,), intercept=intercept, **kw)

    def test_value(self):
        eq = self._eq(Variable("A", "power", "mi2", exponent=-0.25), -2.0)
        # 10**(3 - 2 * 16**-0.25) = 10**2
        assert evaluate(eq, {"A": 16.0}).log_flow == pytest.approx(2.0, abs=1e-15)

    def test_scale_and_offset_apply_before_the_power(self):
        v = Variable("X", "power", scale=0.5, offset=1.0, exponent=2.0)
        assert v.apply(6.0) == pytest.approx(16.0)

    @pytest.mark.parametrize("x", [0.0, -1.0])
    def test_nonpositive_base_raises(self, x):
        eq = self._eq(Variable("A", "power", exponent=-0.1), -1.0)
        with pytest.raises(ValueError, match=r"power needs A > 0"):
            evaluate(eq, {"A": x}, allow_extrapolation=True)

    @pytest.mark.parametrize(
        "kw",
        [
            {"transform": "power"},
            {"transform": "power", "exponent": 0.0},
            {"transform": "power", "exponent": math.inf},
            {"transform": "log10", "exponent": 0.5},
            {"transform": "identity", "exponent": 2.0},
        ],
    )
    def test_exponent_required_with_power_only(self, kw):
        with pytest.raises(ValueError, match="exponent"):
            Variable("A", **kw)

    def test_json_round_trip_and_omitted_when_unset(self):
        d = {"code": "A", "transform": "power", "units": "mi2", "minimum": 0.1, "exponent": -0.1}
        assert Variable(**d).to_dict() == d
        assert "exponent" not in Variable("A").to_dict()
        eq = RegressionEquation.from_dict(
            {
                "region_code": "R",
                "aep": 0.01,
                "intercept": 5.0,
                "variables": [d],
                "coefficients": [-2.5],
                "citation": {"publication": "Synthetic", "table": "T"},
            }
        )
        assert eq.variables[0].exponent == -0.1
        assert evaluate(eq, {"A": 10.0}).log_flow == pytest.approx(5.0 - 2.5 * 10.0**-0.1)

    def test_covariance_basis_is_the_powered_value(self):
        # x = [1, A**k], so x'Ux uses the powered value, as a report's design matrix does.
        from scipy import stats

        cov = ((0.04, -0.03), (-0.03, 0.05))
        eq = self._eq(
            Variable("A", "power", exponent=-0.5),
            -1.0,
            covariance=cov,
            model_error_variance=0.01,
            n_sites=30,
        )
        est = evaluate(eq, {"A": 4.0})
        x = (1.0, 0.5)
        xux = sum(x[i] * cov[i][j] * x[j] for i in range(2) for j in range(2))
        half = stats.t.ppf(0.95, 28) * math.sqrt(0.01 + xux)
        assert est.interval[1] == pytest.approx(est.flow_cfs * 10**half, rel=1e-12)

    def test_unknown_transform_lists_power(self):
        with pytest.raises(ValueError, match="power"):
            Variable("A", transform="sqrt")

    def test_packaged_files_without_power_are_unchanged(self):
        # Backward compatibility: no file written before ``power`` existed carries
        # ``exponent``, and every one still loads.
        from flowfreq.regression.library import DATA_DIR

        for path in sorted(DATA_DIR.glob("*.json")):
            lib = load_state(path.stem)
            for eq in lib.equations:
                for v in eq.variables:
                    assert (v.transform == "power") == (v.exponent is not None)


def _const(**kw):
    base = dict(
        region_code="R6",
        aep=0.5,
        intercept=None,
        variables=(Variable("DRNAREA", "log10", "mi2", 1.0, 1000.0),),
        coefficients=(0.0,),
        citation=CIT,
        form="constant",
        constant_cfs=0.0,
    )
    base.update(kw)
    return RegressionEquation(**base)


class TestConstantForm:
    """``form="constant"``: a printed constant flow such as ``Q=0``. Synthetic numbers."""

    def test_default_form_is_loglinear(self):
        eq = _eq()
        assert (eq.form, eq.constant_cfs, eq.published_errors) == ("loglinear", None, ())

    def test_value_and_no_interval(self):
        est = evaluate(_const(), {"DRNAREA": 10.0})
        assert est.flow_cfs == 0.0 and est.log_flow == -math.inf
        assert est.interval is None and est.interval_level is None
        assert est.interval_method == "none: printed constant (Q=0)"
        assert est.inputs == {"DRNAREA": 10.0}

    def test_positive_constant(self):
        est = evaluate(_const(constant_cfs=5.0), {"DRNAREA": 10.0})
        assert est.flow_cfs == 5.0 and est.log_flow == pytest.approx(math.log10(5.0))

    def test_range_checked(self):
        eq = _const()
        with pytest.raises(OutOfRangeError):
            evaluate(eq, {"DRNAREA": 5000.0})
        est = evaluate(eq, {"DRNAREA": 5000.0}, allow_extrapolation=True)
        assert est.flow_cfs == 0.0 and est.extrapolated
        with pytest.raises(KeyError):
            evaluate(eq, {})

    @pytest.mark.parametrize(
        "kw, match",
        [
            ({"constant_cfs": None}, "constant_cfs"),
            ({"constant_cfs": -1.0}, "constant_cfs"),
            ({"constant_cfs": math.nan}, "constant_cfs"),
            ({"intercept": 1.0}, "no intercept"),
            ({"coefficients": (0.5,)}, "zero"),
            ({"sep_log": 0.3}, "error statistics"),
            ({"covariance": ((1.0, 0.0), (0.0, 1.0))}, "error statistics"),
            ({"bias_correction": 1.1}, "bias correction"),
            ({"equivalent_years": 2.0}, "error statistics"),
            ({"form": "piecewise"}, "Unknown form"),
        ],
    )
    def test_invalid(self, kw, match):
        with pytest.raises(ValueError, match=match):
            _const(**kw)

    def test_loglinear_needs_intercept_and_no_constant(self):
        with pytest.raises(ValueError, match="intercept"):
            _eq(intercept=None)
        with pytest.raises(ValueError, match="constant_cfs"):
            _eq(constant_cfs=0.0)

    def test_from_dict(self):
        d = {
            "region_code": "R6",
            "aep": 0.5,
            "form": "constant",
            "constant_cfs": 0,
            "variables": [{"code": "DRNAREA", "transform": "log10", "maximum": 100.0}],
            "citation": {"publication": "Synthetic", "table": "T1"},
        }
        eq = RegressionEquation.from_dict(d)
        assert (eq.form, eq.constant_cfs, eq.intercept, eq.coefficients) == (
            "constant",
            0.0,
            None,
            (0.0,),
        )
        with pytest.raises(ValueError, match="no intercept"):
            RegressionEquation.from_dict({**d, "intercept": 1.0})

    def test_missing_intercept_fails_loudly(self):
        """A loglinear entry with no intercept -- which is what a reader that predates
        ``form`` sees in a constant entry -- raises ``KeyError``, never a default."""
        d = {
            "region_code": "R6",
            "aep": 0.5,
            "variables": [{"code": "DRNAREA", "transform": "log10"}],
            "coefficients": [0.0],
            "constant_cfs": 0,
            "citation": {"publication": "Synthetic", "table": "T1"},
        }
        with pytest.raises(KeyError, match="intercept"):
            RegressionEquation.from_dict(d)

    def test_weighting(self):
        zero = evaluate(_const(), {"DRNAREA": 10.0})
        other = evaluate(_eq(), {"DRNAREA": 10.0, "PRECIP": 20.0})
        assert evaluate_weighted([(0.25, zero), (0.75, other)], space="linear") == pytest.approx(
            0.75 * other.flow_cfs
        )
        with pytest.raises(ValueError, match="R6 AEP 0.5 has flow 0 cfs; weight in linear"):
            evaluate_weighted([(0.25, zero), (0.75, other)], space="log")


class TestPublishedErrors:
    """``published_errors``: printed statistics that are not standard errors of prediction."""

    def _pe(self, **kw):
        from flowfreq.regression import PublishedError

        base = dict(kind="hybrid_standard_error_of_regression", value=1.2, units="log units")
        base.update(kw)
        return PublishedError(**base)

    def test_never_sets_an_interval(self):
        eq = _eq(published_errors=(self._pe(),))
        est = evaluate(eq, {"DRNAREA": 10.0, "PRECIP": 20.0})
        assert est.interval is None
        assert "is not a standard error of prediction" in est.interval_method
        assert "hybrid_standard_error_of_regression" in est.interval_method

    def test_sep_log_still_used_when_present(self):
        eq = _eq(sep_log=0.25, published_errors=(self._pe(),))
        est = evaluate(eq, {"DRNAREA": 10.0, "PRECIP": 20.0})
        assert est.interval is not None
        assert est.interval_method == "average standard error of prediction"

    def test_no_statistics_leaves_method_none(self):
        est = evaluate(_eq(), {"DRNAREA": 10.0, "PRECIP": 20.0})
        assert est.interval is None and est.interval_method is None

    @pytest.mark.parametrize(
        "kw, match",
        [
            ({"kind": "sep"}, "Unknown published-error kind"),
            ({"units": " "}, "units"),
            ({"value": -0.1}, "value"),
            ({"value": math.inf}, "value"),
        ],
    )
    def test_invalid(self, kw, match):
        with pytest.raises(ValueError, match=match):
            self._pe(**kw)

    def test_json_round_trip(self):
        pe = self._pe(source="Table 10, p. 46")
        assert pe.to_dict() == {
            "kind": "hybrid_standard_error_of_regression",
            "value": 1.2,
            "units": "log units",
            "source": "Table 10, p. 46",
        }
        assert "source" not in self._pe().to_dict()
        d = {
            "region_code": "R1",
            "aep": 0.01,
            "intercept": 2.0,
            "variables": [{"code": "DRNAREA", "transform": "log10"}],
            "coefficients": [0.7],
            "citation": {"publication": "Synthetic", "table": "T1"},
            "published_errors": [pe.to_dict()],
        }
        assert RegressionEquation.from_dict(d).published_errors == (pe,)


class TestEquivalentYears:
    """``equivalent_years``: the report's equivalent years of record. Synthetic numbers."""

    def test_default_none_and_evaluation_unchanged(self):
        assert _eq().equivalent_years is None
        vals = {"DRNAREA": 10.0, "PRECIP": 20.0}
        with_e, without = evaluate(_eq(equivalent_years=3.2), vals), evaluate(_eq(), vals)
        assert (with_e.flow_cfs, with_e.log_flow, with_e.interval) == (
            without.flow_cfs,
            without.log_flow,
            without.interval,
        )

    @pytest.mark.parametrize("bad", [0.0, -1.0, math.nan, math.inf])
    def test_invalid(self, bad):
        with pytest.raises(ValueError, match="equivalent_years"):
            _eq(equivalent_years=bad)

    def test_from_dict(self):
        d = {
            "region_code": "R1",
            "aep": 0.01,
            "intercept": 2.0,
            "variables": [{"code": "DRNAREA", "transform": "log10"}],
            "coefficients": [0.7],
            "citation": {"publication": "Synthetic", "table": "T1"},
        }
        assert RegressionEquation.from_dict(d).equivalent_years is None
        assert RegressionEquation.from_dict({**d, "equivalent_years": 4}).equivalent_years == 4.0


class TestApplicabilityLimits:
    """``applicability``: ranges on characteristics an equation does not use. Synthetic."""

    LAKE = Variable("LAKEAREA", "identity", "percent", maximum=5.0)
    VALS = {"DRNAREA": 10.0, "PRECIP": 20.0}

    def test_inside_the_limit_evaluates_as_without_it(self):
        with_l = evaluate(_eq(applicability=(self.LAKE,)), {**self.VALS, "LAKEAREA": 2.0})
        without = evaluate(_eq(), self.VALS)
        assert (with_l.flow_cfs, with_l.interval) == (without.flow_cfs, without.interval)
        assert not with_l.extrapolated
        assert with_l.inputs == self.VALS

    def test_outside_the_limit_raises_unless_extrapolating(self):
        eq = _eq(applicability=(self.LAKE,))
        vals = {**self.VALS, "LAKEAREA": 32.0}
        with pytest.raises(OutOfRangeError, match="LAKEAREA=32.0 > max 5.0"):
            evaluate(eq, vals)
        est = evaluate(eq, vals, allow_extrapolation=True)
        assert est.extrapolated and est.flow_cfs == evaluate(_eq(), self.VALS).flow_cfs

    def test_the_limited_characteristic_is_required(self):
        with pytest.raises(KeyError, match="LAKEAREA"):
            evaluate(_eq(applicability=(self.LAKE,)), self.VALS)

    def test_a_limit_needs_a_bound_and_a_code_of_its_own(self):
        with pytest.raises(ValueError, match="no minimum or maximum"):
            _eq(applicability=(Variable("LAKEAREA", "identity"),))
        with pytest.raises(ValueError, match="repeat"):
            _eq(applicability=(Variable("PRECIP", "identity", maximum=90.0),))
        with pytest.raises(ValueError, match="repeat"):
            _eq(applicability=(self.LAKE, self.LAKE))

    def test_from_dict(self):
        d = {
            "region_code": "R1",
            "aep": 0.01,
            "intercept": 2.0,
            "variables": [{"code": "DRNAREA", "transform": "log10"}],
            "coefficients": [0.7],
            "citation": {"publication": "Synthetic", "table": "T1"},
        }
        assert RegressionEquation.from_dict(d).applicability == ()
        lim = {"code": "LAKEAREA", "transform": "identity", "units": "percent", "maximum": 5.0}
        eq = RegressionEquation.from_dict({**d, "applicability": [lim]})
        assert eq.applicability == (self.LAKE,)


class TestInteractionTerms:
    """``Variable.times``: ``T(x) * Y``, for an exponent affine in a characteristic (#211).

    The Southeast US region-indicator form ``A**(b0 + b2*PCTREG2)`` is
    ``b0*log10(A) + b2*PCTREG2*log10(A)`` in log space. Synthetic coefficients.
    """

    AREA = Variable("DRNAREA", "log10", "mi2", 1.0, 1000.0)
    AREA_X_REG2 = Variable("DRNAREA", "log10", "mi2", 1.0, 1000.0, times="PCTREG2")

    def _indicator_eq(self):
        return _eq(variables=(self.AREA, self.AREA_X_REG2), coefficients=(0.6, 0.002))

    def test_value_multiplies_the_transformed_term(self):
        assert self.AREA_X_REG2.value({"DRNAREA": 100.0, "PCTREG2": 40.0}) == pytest.approx(80.0)
        assert self.AREA_X_REG2.input_codes == ("DRNAREA", "PCTREG2")
        assert self.AREA.input_codes == ("DRNAREA",)

    def test_evaluates_as_the_power_form(self):
        est = evaluate(self._indicator_eq(), {"DRNAREA": 100.0, "PCTREG2": 40.0})
        assert est.flow_cfs == pytest.approx(100.0 * 100.0 ** (0.6 + 0.002 * 40.0))
        assert est.inputs == {"DRNAREA": 100.0, "PCTREG2": 40.0}

    def test_the_times_characteristic_is_required(self):
        with pytest.raises(KeyError, match="PCTREG2"):
            evaluate(self._indicator_eq(), {"DRNAREA": 100.0})

    def test_a_range_problem_is_reported_once(self):
        with pytest.raises(OutOfRangeError) as info:
            evaluate(self._indicator_eq(), {"DRNAREA": 5000.0, "PCTREG2": 40.0})
        assert str(info.value).count("DRNAREA=5000.0 > max 1000.0") == 1

    def test_same_code_is_distinct_by_times_but_not_repeated(self):
        with pytest.raises(ValueError, match="duplicate"):
            _eq(variables=(self.AREA_X_REG2, self.AREA_X_REG2), coefficients=(0.6, 0.002))
        with pytest.raises(ValueError, match="times must name"):
            Variable("DRNAREA", "log10", times=" ")

    def test_round_trips_through_json(self):
        eq = self._indicator_eq()
        d = eq.to_dict()
        assert d["variables"][1]["times"] == "PCTREG2" and "times" not in d["variables"][0]
        assert RegressionEquation.from_dict(json.loads(json.dumps(d))) == eq


def test_a_coarse_avp_gives_way_to_the_sep_it_rounds():
    from flowfreq.regression.equations import _rounding_hides

    assert _rounding_hides(0.002, 0.0015)  # AL region 4 at 10 percent: SEP 9 percent
    assert not _rounding_hides(0.0297, 0.0297 * 1.02)  # within rounding, but too close to matter
    assert not _rounding_hides(0.04, 0.018)  # TN HA2: not a rounding of the SEP
    al = load_state("AL")
    eq = next(e for e in al.equations if e.avp == 0.002 and e.sep_log is not None)
    est = evaluate(eq, {v.code: (v.minimum + v.maximum) / 2 for v in eq.variables})
    assert est.interval_method.startswith("average standard error of prediction")
