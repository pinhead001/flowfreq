"""The installed numpy's BLAS/LAPACK solves a plain linear system correctly.

numpy 1.23.x bundles OpenBLAS 0.3.20, whose kernels for CPUs it identifies as
Cooperlake (AMD EPYC 9V45 and 9V74 among them, GitHub's hosted runners included)
return a wrong `np.linalg.solve`: on this system a residual of 5.7 where it
should be ~1e-13. Every GLS fit (regional regression, skew studies, transfer
variance) goes through it, so the symptom was fifteen unrelated-looking
failures in the `Lowest dependencies` CI job on some runners only. numpy 1.24
(OpenBLAS 0.3.21) is correct there, hence the floor of 1.24.1 (1.24.0 breaks
matplotlib's date fills). This test names the cause if a backend like that is
ever installed again.
"""

import numpy as np


def test_solve_is_correct_on_the_installed_backend() -> None:
    rng = np.random.default_rng(7)
    a = rng.normal(size=(40, 40))
    a = a @ a.T + 1e-6 * np.eye(40)
    b = np.ones(40)
    x = np.linalg.solve(a, b)
    residual = float(np.abs(a @ x - b).max())
    assert residual < 1e-9, (
        f"np.linalg.solve is wrong on numpy {np.__version__} (residual {residual:.3g}): "
        "a known OpenBLAS 0.3.20 fault on some CPUs; numpy>=1.24.1 fixes it"
    )
