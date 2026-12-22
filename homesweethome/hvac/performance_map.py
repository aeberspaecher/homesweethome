"""Performance maps of heat pumps: what a unit can do at a source and a supply temperature.

`homesweethome.hvac.heat_pump.HeatPump` asks its map four questions, each as a
function of the source temperature (outside air or brine) and the supply
temperature: the largest and the smallest heating capacity, the COP (which also
depends on the load) and the highest supply temperature. Any object that answers
them will do (`PerformanceMap`). Three are provided:

`CarnotMap`
    A fixed fraction of the Carnot COP and a capacity that is linear in the
    source temperature. Needs only a size, for planning without a product.
`TableMap`
    Whole tables of a planning manual, one row per supply temperature.
`PointMap`
    Single test points, for example those of DIN EN 14511 or the seven points of
    DIN EN 14825 that every maker must publish.

The last two interpolate the second-law efficiency COP/COP_Carnot and not the COP
itself: it changes slowly, so that few points are enough, and beyond the data,
where it is held constant, the COP still follows the temperatures. Capacities are
interpolated linearly and held constant beyond the data, except that they fall by
`HP_COLD_SLOPE` per kelvin below the coldest point.

**Load.** An inverter unit is more efficient at part load, because its heat
exchangers are then large for the heat they pass. The makers give the COP at
different loads: one at full capacity, another at half. Read side by side such
numbers compare the loads and not the units. A measured COP is therefore first
reduced to full load with

    COP(r) = COP(1) [1 + g (1 - r)],    r = load/largest capacity,

and raised again for the load at which the unit runs. The part-load gain g is
`HP_PART_LOAD_GAIN` unless the data of the unit show another one. Below the
smallest capacity the unit cycles (`HeatPump.operate`).

References
----------
DIN EN 14511:2022, test conditions and rating points.
DIN EN 14825:2022, part load and seasonal performance.
D. Shepard: A two-dimensional interpolation function for irregularly-spaced data,
Proc. 23rd ACM National Conference (1968) 517-524.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ..constants import HP_APPROACH, HP_COLD_SLOPE, HP_EXERGETIC_EFFICIENCY, HP_MIN_MODULATION, HP_PART_LOAD_GAIN

T0 = 273.15


def cop_carnot(theta_sink, theta_source):
    """Carnot COP for heating between two temperatures in degC."""
    Tc = np.asarray(theta_sink, float) + T0
    Te = np.asarray(theta_source, float) + T0
    return Tc/np.maximum(Tc - Te, 1e-6)


class PerformanceMap(Protocol):
    """What `HeatPump` needs to know about a unit; temperatures in degC, power in W."""

    def capacity(self, theta_source, theta_supply):
        """Largest heating capacity; 0 where the unit does not run."""

    def min_capacity(self, theta_source, theta_supply):
        """Smallest capacity in continuous operation."""

    def cop(self, theta_source, theta_supply, load=None):
        """COP without cycling losses at a load in W; None means full capacity."""

    def supply_max(self, theta_source):
        """Highest supply temperature."""


@dataclass
class CarnotMap:
    """Fixed second-law efficiency; the attributes are those of `HeatPump`.

    theta_ref is the source temperature at which the capacity is phi_nominal.
    """

    phi_nominal: float = 8000.0
    eta: float = HP_EXERGETIC_EFFICIENCY
    approach: float = HP_APPROACH
    capacity_slope: float = 0.03
    theta_supply_max: float = 60.0
    theta_source_min: float = -20.0
    min_modulation: float = 0.0
    theta_ref: float = 2.0

    def capacity(self, theta_source, theta_supply):
        ts = np.asarray(theta_source, float)
        cap = self.phi_nominal*(1 + self.capacity_slope*(ts - self.theta_ref))
        return np.where(ts >= self.theta_source_min, np.maximum(cap, 0.0), 0.0)

    def min_capacity(self, theta_source, theta_supply):
        return self.min_modulation*self.capacity(theta_source, theta_supply)

    def cop(self, theta_source, theta_supply, load=None):
        return self.eta*cop_carnot(np.asarray(theta_supply) + self.approach,
                                   np.asarray(theta_source) - self.approach)

    def supply_max(self, theta_source):
        return np.full_like(np.asarray(theta_source, float), self.theta_supply_max)


def _rows(table):
    """Sorted [(supply, sources, values)] from {supply: {source: value}}."""
    out = []
    for tv, row in table.items():
        pts = sorted((float(t), float(v)) for t, v in row.items() if v is not None)
        if pts:
            out.append((float(tv), *np.array(pts).T))
    return sorted(out, key=lambda r: r[0])


def _interpolate(rows, theta_source, theta_supply, cold_slope=0.0):
    """Linear along each row, then between the rows; constant beyond the data."""
    ts, tv = np.broadcast_arrays(np.asarray(theta_source, float), np.asarray(theta_supply, float))
    along = [np.interp(ts, x, y)*np.maximum(1 - cold_slope*np.maximum(x[0] - ts, 0.0), 0.0) for _, x, y in rows]
    if len(rows) == 1:
        return along[0]
    levels = np.array([r[0] for r in rows])
    k = np.clip(np.searchsorted(levels, tv) - 1, 0, len(rows) - 2)
    f = np.clip((tv - levels[k])/(levels[k + 1] - levels[k]), 0.0, 1.0)
    along = np.array(along)
    lower = np.take_along_axis(along, k[None], 0)[0]
    upper = np.take_along_axis(along, k[None] + 1, 0)[0]
    return (1 - f)*lower + f*upper


def _carnot(theta_source, theta_supply):
    return cop_carnot(np.asarray(theta_supply) + HP_APPROACH, np.asarray(theta_source) - HP_APPROACH)


class _DataMap:
    """Capacities, limits and part load common to `TableMap` and `PointMap`."""

    def __init__(self, capacity, min_capacity=None, supply_max=60.0, source_min=-20.0,
                 part_load_gain=HP_PART_LOAD_GAIN):
        self.capacity_rows, self.min_rows = _rows(capacity), _rows(min_capacity or {})
        if not self.capacity_rows:
            raise ValueError("A performance map needs at least one capacity.")
        limit = supply_max if isinstance(supply_max, dict) else {0.0: supply_max}
        self.limit = np.array(sorted((float(k), float(v)) for k, v in limit.items())).T
        self.source_min = float(source_min)
        self.part_load_gain = float(part_load_gain)

    def _capacity(self, theta_source, theta_supply):
        return _interpolate(self.capacity_rows, theta_source, theta_supply, HP_COLD_SLOPE)

    def capacity(self, theta_source, theta_supply):
        return np.where(np.asarray(theta_source) >= self.source_min, self._capacity(theta_source, theta_supply), 0.0)

    def min_capacity(self, theta_source, theta_supply):
        cap = self.capacity(theta_source, theta_supply)
        if not self.min_rows:
            return HP_MIN_MODULATION*cap
        return np.minimum(_interpolate(self.min_rows, theta_source, theta_supply), cap)

    def supply_max(self, theta_source):
        return np.interp(np.asarray(theta_source, float), *self.limit)

    def _gain(self, theta_source, theta_supply, load):
        """COP at a load over the COP at full capacity."""
        cap = np.maximum(self._capacity(theta_source, theta_supply), 1e-9)
        return 1 + self.part_load_gain*(1 - np.clip(np.asarray(load, float)/cap, 0.0, 1.0))

    def _full_load_efficiency(self, theta_source, theta_supply):
        raise NotImplementedError

    def cop(self, theta_source, theta_supply, load=None):
        full = self._full_load_efficiency(theta_source, theta_supply)*_carnot(theta_source, theta_supply)
        if load is None:
            return full
        load = np.maximum(load, self.min_capacity(theta_source, theta_supply))
        return full*self._gain(theta_source, theta_supply, load)


class TableMap(_DataMap):
    """Map from the tables of a planning manual.

    Parameters
    ----------
    cop, capacity : dict
        {supply temperature: {source temperature: value}}, capacity in W.
        Missing points are left out or None; rows may have different lengths.
    cop_load : dict, optional
        Load in W at which the COP of the same place was measured; without it
        the full capacity.
    min_capacity : dict, optional
        The smallest capacity; without it `HP_MIN_MODULATION` of the largest is assumed.
    supply_max : float or dict
        Highest supply temperature, or {source temperature: supply temperature}
        (linear in between).
    source_min : float
        Lowest source temperature at which the unit runs.
    part_load_gain : float
        g of the module docstring.

    Examples
    --------
    >>> m = TableMap({35: {-7: 2.9, 7: 4.9}, 55: {-7: 2.1}}, {35: {-7: 7000, 7: 9000}}, supply_max=70)
    >>> float(round(m.cop(-7, 55), 2)), float(m.capacity(0, 35))
    (2.1, 8000.0)
    """

    def __init__(self, cop, capacity, cop_load=None, **kwargs):
        super().__init__(capacity, **kwargs)
        rows = []
        for tv, te, value in _rows(cop):
            at = (cop_load or {}).get(tv, {})
            load = [at.get(t) if at.get(t) is not None else np.inf for t in te]
            rows.append((tv, te, value/_carnot(te, tv)/self._gain(te, tv, load)))
        if not rows:
            raise ValueError("A performance map needs at least one COP.")
        self.eta_rows = rows

    def _full_load_efficiency(self, theta_source, theta_supply):
        return _interpolate(self.eta_rows, theta_source, theta_supply)


class PointMap(_DataMap):
    """Map from scattered test points.

    The full-load efficiency between the points is their mean, weighted with
    1/d^4 (Shepard 1968), where 10 K of source or supply temperature count as d = 1.
    It meets every point and never leaves the range of the measured values.

    Parameters
    ----------
    points : sequence
        (source temperature, supply temperature, COP, load in W or None for full capacity).
    capacity, **kwargs
        As in `TableMap`.

    Examples
    --------
    >>> m = PointMap([(-7, 52, 2.2, 7000), (7, 36, 4.8, 3000)], {55: {-7: 7000}}, supply_max=70)
    >>> float(round(m.cop(7, 36, 3000), 2))
    4.8
    """

    def __init__(self, points, capacity, **kwargs):
        super().__init__(capacity, **kwargs)
        if not len(points):
            raise ValueError("A performance map needs at least one COP.")
        self.te, self.tv, cop = (np.array([p[k] for p in points], float) for k in range(3))
        load = [np.inf if len(p) < 4 or p[3] is None else p[3] for p in points]
        self.eta = cop/_carnot(self.te, self.tv)/self._gain(self.te, self.tv, load)

    def _full_load_efficiency(self, theta_source, theta_supply):
        ts, tv = np.broadcast_arrays(np.asarray(theta_source, float), np.asarray(theta_supply, float))
        d2 = ((ts[..., None] - self.te)/10)**2 + ((tv[..., None] - self.tv)/10)**2
        w = 1/(d2 + 1e-9)**2
        return (w*self.eta).sum(axis=-1)/w.sum(axis=-1)
