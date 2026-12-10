import numpy as np
import pytest

from tractwise.construct import factor as fa
from tractwise.construct.methods import construct


def _one_factor_data(n=20000, loads=(0.8, 0.7, 0.6, 0.5), seed=0):
    rng = np.random.default_rng(seed)
    f = rng.standard_normal(n)
    lam = np.array(loads)
    e = rng.standard_normal((n, len(lam))) * np.sqrt(1 - lam**2)
    x = f[:, None] * lam + e
    return (x - x.mean(0)) / x.std(0, ddof=1), f, lam


def test_ml_recovers_one_factor_loadings_and_matches_sklearn():
    from sklearn.decomposition import FactorAnalysis

    z, _, lam = _one_factor_data()
    r = fa.corr(z)
    ml = fa.efa_ml(r, 1)
    assert ml.loadings[:, 0] == pytest.approx(lam, abs=0.02)
    assert ml.uniqueness == pytest.approx(1 - lam**2, abs=0.03)
    sk = FactorAnalysis(n_components=1).fit(z).components_[0]
    assert np.abs(sk) == pytest.approx(np.abs(ml.loadings[:, 0]), abs=0.03)
    pa = fa.efa_pa(r, 1)
    assert pa.loadings[:, 0] == pytest.approx(lam, abs=0.03)


def test_three_indicator_one_factor_is_just_identified():
    z, _, lam = _one_factor_data(loads=(0.8, 0.7, 0.6))
    ml = fa.efa_ml(fa.corr(z), 1)
    assert ml.loadings[:, 0] == pytest.approx(lam, abs=0.03)


def test_factor_scores_track_the_latent_factor_and_bartlett_is_close():
    z, f, _ = _one_factor_data()
    r = fa.corr(z)
    ml = fa.efa_ml(r, 1)
    reg = fa.factor_scores(z, ml, r, "regression")
    bart = fa.factor_scores(z, ml, r, "bartlett")
    assert np.corrcoef(reg, f)[0, 1] > 0.85
    assert np.corrcoef(reg, bart)[0, 1] > 0.99


def test_pca_first_component_is_sign_fixed_and_orthonormal():
    z, _, _ = _one_factor_data()
    res = fa.pca_first(fa.corr(z))
    assert np.linalg.norm(res.weights) == pytest.approx(1.0)
    assert (res.weights > 0).all()
    assert res.eigenvalues.sum() == pytest.approx(z.shape[1])
    assert res.explained[0] > 0.5


def test_kmo_high_for_one_factor_data_low_for_noise():
    z, _, _ = _one_factor_data()
    assert fa.kmo(fa.corr(z))[0] > 0.7
    noise = np.random.default_rng(1).standard_normal((5000, 5))
    assert fa.kmo(fa.corr(noise))[0] < 0.55


def test_parallel_analysis_retains_one_factor_and_none_for_noise():
    z, _, _ = _one_factor_data(n=5000)
    r = fa.corr(z)
    obs = np.sort(np.linalg.eigvalsh(r))[::-1]
    _, k = fa.parallel_analysis(5000, 4, obs, n_sim=20)
    assert k == 1
    noise = np.random.default_rng(2).standard_normal((5000, 4))
    obs = np.sort(np.linalg.eigvalsh(fa.corr(noise)))[::-1]
    assert fa.parallel_analysis(5000, 4, obs, n_sim=20)[1] == 0


def test_tucker_congruence_properties():
    a = np.array([0.8, 0.7, 0.6])
    assert fa.tucker_congruence(a, 2 * a) == pytest.approx(1.0)
    assert fa.tucker_congruence(a, np.array([0.6, 0.7, 0.8])) == pytest.approx(0.9732, abs=1e-3)
    assert fa.tucker_congruence(a, -a) == pytest.approx(-1.0)


def test_vif_matches_regression_definition():
    z, _, _ = _one_factor_data()
    r = fa.corr(z)
    v = fa.vif(r)
    # VIF_j = 1 / (1 - R_j^2)
    j = 0
    others = np.delete(z, j, axis=1)
    beta = np.linalg.lstsq(others, z[:, j], rcond=None)[0]
    r2 = 1 - ((z[:, j] - others @ beta) ** 2).sum() / (z[:, j] ** 2).sum()
    assert v[j] == pytest.approx(1 / (1 - r2), rel=1e-3)


def test_two_factor_oblimin_and_schmid_leiman_on_a_bifactor_structure():
    rng = np.random.default_rng(3)
    n = 40000
    g = rng.standard_normal(n)
    s1, s2 = rng.standard_normal(n), rng.standard_normal(n)
    cols = []
    for gl, sl, s in [(0.6, 0.5, s1)] * 3 + [(0.6, 0.5, s2)] * 3:
        cols.append(gl * g + sl * s + np.sqrt(1 - gl**2 - sl**2) * rng.standard_normal(n))
    x = np.column_stack(cols)
    z = (x - x.mean(0)) / x.std(0, ddof=1)
    r = fa.corr(z)
    fit = fa.efa_ml(r, 2)
    pattern, phi = fa.oblimin(fit.loadings)
    # the two groups of three variables load on different factors
    assert set(np.argmax(np.abs(pattern[:3]), axis=1)) != set(np.argmax(np.abs(pattern[3:]), axis=1))
    sl = fa.schmid_leiman(pattern, phi, fit.uniqueness)
    # truth: general loading 0.6, specific 0.5 -> ECV = 0.36 / (0.36 + 0.25) = 0.59
    assert sl["ecv"] == pytest.approx(0.59, abs=0.06)
    assert 0 < sl["omega_h"] < 1


def test_disattenuation_raises_correlations_and_is_identity_without_error():
    r = np.array([[1, 0.5], [0.5, 1.0]])
    assert np.allclose(fa.disattenuate(r, np.zeros(2)), r)
    out = fa.disattenuate(r, np.array([0.2, 0.2]))
    assert out[0, 1] == pytest.approx(0.5 / 0.8)


def test_construct_methods_agree_on_a_clean_one_factor_world():
    import pandas as pd

    z, f, _ = _one_factor_data(n=5000)
    df = pd.DataFrame(z, columns=list("abcd"))
    scores = {m: construct(df, m)[0] for m in ("equal_weight_z", "equal_weight_rank", "pca", "efa")}
    for m in scores:
        assert np.corrcoef(scores[m], f)[0, 1] > 0.8
    assert np.corrcoef(scores["pca"], scores["efa"])[0, 1] > 0.98
    # rows with a missing input get no score and are not used in the fit
    df2 = df.copy()
    df2.iloc[0, 0] = np.nan
    s2, fit = construct(df2, "pca")
    assert np.isnan(s2.iloc[0]) and fit.n_fit == len(df) - 1


def test_efa_refuses_fewer_than_three_indicators():
    import pandas as pd

    with pytest.raises(ValueError):
        construct(pd.DataFrame(np.random.default_rng(0).standard_normal((100, 2)), columns=["a", "b"]), "efa")
