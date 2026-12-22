"""Performance maps of heat pumps: what a unit can do at a source and a supply temperature.

`homesweethome.hvac.heat_pump.HeatPump` asks its map four questions, each as a
function of the source temperature (outside air or brine) and the supply
temperature: the largest and the smallest heating capacity, the COP and the
highest supply temperature. Any object that answers them will do
(`PerformanceMap`). Two are provided:

`CarnotMap`
    A fixed fraction of the Carnot COP and a capacity that is linear in the
    source temperature. Needs only a size, for planning without a product.
`TableMap`
    Points of a datasheet (DIN EN 14511) or a whole table of a planning
    manual. Each supply temperature has its own row and rows may have
    different lengths, so four standard points work as well as a full map.

Between the points of a `TableMap` the second-law efficiency COP/COP_Carnot is
interpolated and not the COP itself: it changes slowly, so that few points are
enough, and beyond the data, where it is held constant, the COP still follows
the temperatures. Capacities are interpolated linearly and held constant
beyond the data, except that they fall by `HP_COLD_SLOPE` per kelvin below the
coldest point.

An inverter unit runs at part load in mild weather, and datasheets give the COP
at such a load. A map has no load axis; the reduction of the COP by cycling
below the smallest capacity is applied by `HeatPump.operate`.

References
----------
DIN EN 14511:2022, test conditions and rating points.
DIN EN 14825:2022, part load and seasonal performance.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ..constants import HP_APPROACH, HP_COLD_SLOPE, HP_EXERGETIC_EFFICIENCY, HP_MIN_MODULATION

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

    def cop(self, theta_source, theta_supply):
        """COP without cycling losses."""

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

    def cop(self, theta_source, theta_supply):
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


class TableMap:
    """Map from datasheet values.

    Parameters
    ----------
    cop, capacity : dict
        {supply temperature: {source temperature: value}}, capacity in W.
        Missing points are left out or None.
    min_capacity : dict, optional
        The same for the smallest capacity; without it `HP_MIN_MODULATION`
        of the largest capacity is assumed.
    supply_max : float or dict
        Highest supply temperature, or {source temperature: supply temperature}
        (linear in between).
    source_min : float
        Lowest source temperature at which the unit runs.

    Examples
    --------
    >>> m = TableMap({35: {-7: 2.9, 7: 4.9}, 55: {-7: 2.1}}, {35: {-7: 7000, 7: 9000}}, supply_max=70)
    >>> float(round(m.cop(-7, 55), 2)), float(m.capacity(0, 35))
    (2.1, 8000.0)
    """

    def __init__(self, cop, capacity, min_capacity=None, supply_max=60.0, source_min=-20.0):
        self.cop_rows, self.capacity_rows = _rows(cop), _rows(capacity)
        if not self.cop_rows or not self.capacity_rows:
            raise ValueError("A performance map needs at least one COP and one capacity.")
        self._eta = [(tv, x, y/self._carnot(x, tv)) for tv, x, y in self.cop_rows]
        self.min_rows = _rows(min_capacity or {})
        limit = supply_max if isinstance(supply_max, dict) else {0.0: supply_max}
        self.limit = np.array(sorted((float(k), float(v)) for k, v in limit.items())).T
        self.source_min = float(source_min)

    @staticmethod
    def _carnot(theta_source, theta_supply):
        return cop_carnot(np.asarray(theta_supply) + HP_APPROACH, np.asarray(theta_source) - HP_APPROACH)

    def capacity(self, theta_source, theta_supply):
        cap = _interpolate(self.capacity_rows, theta_source, theta_supply, HP_COLD_SLOPE)
        return np.where(np.asarray(theta_source) >= self.source_min, cap, 0.0)

    def min_capacity(self, theta_source, theta_supply):
        cap = self.capacity(theta_source, theta_supply)
        if not self.min_rows:
            return HP_MIN_MODULATION*cap
        return np.minimum(_interpolate(self.min_rows, theta_source, theta_supply), cap)

    def cop(self, theta_source, theta_supply):
        return _interpolate(self._eta, theta_source, theta_supply)*self._carnot(theta_source, theta_supply)

    def supply_max(self, theta_source):
        return np.interp(np.asarray(theta_source, float), *self.limit)
