"""Uncertainty of the design heat load by Monte Carlo sampling.

The heat load of an existing house rests on numbers nobody has measured: the
conductivity of the old masonry, the real U-value of windows and the top
floor ceiling, the airtightness n50 and the thermal bridge surcharge. Each
is known only within a range. Sampling all inputs together from assumed
distributions and computing the heat load for every sample (DIN EN 12831-1,
`homesweethome.heatload`) gives a distribution of the result instead of a
single number; the rank correlation of each input with the result shows
which uncertainty matters and so which measurement is worth its money.

The method is the plain Monte Carlo propagation of the GUM supplement 1
(JCGM 101:2008); the sensitivity measure is Spearman's rank correlation
coefficient, a robust first look for monotonic models (Saltelli et al.
2008).

References
----------
JCGM 101:2008, Evaluation of measurement data, Supplement 1 to the GUM:
Propagation of distributions using a Monte Carlo method.
A. Saltelli et al.: Global Sensitivity Analysis. The Primer, Wiley 2008.
"""

import dataclasses

import numpy as np

from .heatload import heat_load


def lognormal(median, rel_sigma):
    """Sampler of a lognormal quantity with the median and the relative
    spread sigma_ln = rel_sigma (about the relative standard deviation for
    small values)."""
    return lambda rng, n: median*np.exp(rel_sigma*rng.standard_normal(n))


def uniform(low, high):
    """Sampler of a uniformly distributed quantity."""
    return lambda rng, n: rng.uniform(low, high, n)


def fixed(value):
    """Sampler of a known quantity."""
    return lambda rng, n: np.full(n, float(value))


def sample(inputs, n=1000, seed=0):
    """Draw n samples of every input.

    Parameters
    ----------
    inputs : dict
        Name -> sampler (`lognormal`, `uniform`, `fixed` or any callable
        f(rng, n) returning n values).

    Returns
    -------
    dict
        Name -> array of n values.
    """
    rng = np.random.default_rng(seed)
    return {k: np.asarray(f(rng, n), float) for k, f in inputs.items()}


def heat_load_samples(building, samples):
    """Design heat load in W for every sample.

    Parameters
    ----------
    building : Building
    samples : dict
        Name -> array, as from `sample`. Names are construction names of the
        building (their U-value in W/(m^2 K) is replaced) or the building
        attributes "n50" (1/h) and "delta_U_tb" (W/(m^2 K)).

    Returns
    -------
    ndarray
        phi_HL in W.

    Examples
    --------
    >>> from homesweethome.building import example
    >>> haus = example("einfamilienhaus_1965")
    >>> s = {"aussenwand": np.array([haus.constructions["aussenwand"].U]), "n50": np.array([haus.n50])}
    >>> from homesweethome.heatload import heat_load
    >>> bool(np.isclose(heat_load_samples(haus, s)[0], heat_load(haus).phi_HL))
    True
    """
    n = len(next(iter(samples.values())))
    attributes = ("n50", "delta_U_tb")
    out = np.empty(n)
    trial = building.with_constructions()       # one copy for all samples: copying takes longer than the heat load
    for i in range(n):
        constructions = {k: dataclasses.replace(building.constructions[k], U=float(v[i]))
                         for k, v in samples.items() if k not in attributes}
        trial.swap_constructions(constructions)
        for k in attributes:
            if k in samples:
                setattr(trial, k, float(samples[k][i]))
        out[i] = heat_load(trial).phi_HL
    return out


def rank_correlation(samples, result):
    """Spearman rank correlation of each input with the result.

    Returns
    -------
    dict
        Name -> coefficient in [-1, 1]; inputs without spread give 0.

    Examples
    --------
    >>> x = np.arange(10.0)
    >>> rank_correlation({"a": x, "b": -x**3, "c": np.ones(10)}, x**2)
    {'a': 1.0, 'b': -1.0, 'c': 0.0}
    """
    def ranks(v):
        r = np.empty(len(v))
        r[np.argsort(v, kind="stable")] = np.arange(len(v))
        return r

    ry = ranks(np.asarray(result, float))
    out = {}
    for k, v in samples.items():
        v = np.asarray(v, float)
        if np.ptp(v) == 0:
            out[k] = 0.0
            continue
        out[k] = round(float(np.corrcoef(ranks(v), ry)[0, 1]), 12)
    return out
