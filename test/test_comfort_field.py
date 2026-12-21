"""Comfort field of temperature and humidity and indoor humidity (DIN EN ISO 13788)."""

import numpy as np
import pytest

from homesweethome.comfort import comfort_field, indoor_humidity
from homesweethome.constants import COMFORT_FIELD


def test_field_corners_and_inside():
    assert comfort_field(21.0, 0.50) == "behaglich"
    assert comfort_field(20.0, 0.30) == "noch behaglich"      # dry, but still acceptable
    assert comfort_field(28.0, 0.50) == "unbehaglich"
    assert comfort_field(21.0, 0.95) == "unbehaglich"
    # the behaglich field lies inside the noch behaglich one
    from homesweethome.comfort import _inside_polygon
    for t, f in COMFORT_FIELD["behaglich"]:
        assert _inside_polygon(t, f, COMFORT_FIELD["noch behaglich"])
    # vectorised
    z = comfort_field([21.0, 28.0], [0.5, 0.5])
    assert list(z) == ["behaglich", "unbehaglich"]


def test_indoor_humidity_by_hand():
    # 0 degC, 80 %: p = 0.8*610.5 = 488.4 Pa, v_e = p/(R_v T) = 3.874 g/m^3;
    # class 2 adds 4 g/m^3; at 20 degC p_i = 7.874e-3*461.5*293.15 = 1065 Pa of 2337 Pa
    v_e = 0.8*610.5/(461.5*273.15)
    p_i = (v_e + 0.004)*461.5*293.15
    from homesweethome.moisture import saturation_pressure
    assert indoor_humidity(20.0, 0.0, 0.8) == pytest.approx(p_i/saturation_pressure(20.0))
    # the excess halves at 10 degC and vanishes at 20 degC and above
    v10 = 0.8*saturation_pressure(10.0)/(461.5*283.15)
    assert indoor_humidity(20.0, 10.0, 0.8) == pytest.approx(
        (v10 + 0.002)*461.5*293.15/saturation_pressure(20.0))
    same = indoor_humidity(22.0, 22.0, 0.6)
    assert same == pytest.approx(0.6)
    # class 3 is moister than class 2; never above saturation
    assert indoor_humidity(20.0, 0.0, 0.8, 3) > indoor_humidity(20.0, 0.0, 0.8, 2)
    assert indoor_humidity(5.0, 0.0, 1.0, 5) == 1.0


def test_comfort_hours_of_a_year():
    from homesweethome.building import example
    from homesweethome.climate import standard_year
    from homesweethome.hauslabor import year_results
    c = year_results(example(), standard_year("mittel"))["comfort"]
    assert sum(map(sum, c["hist"])) == 8760
    for k in ("share", "share_heating"):
        assert sum(c[k].values()) == pytest.approx(1.0, abs=1e-3)
    assert 0.2 < c["rh_mean_heating"] < 0.8
    assert len(c["hist"]) == len(c["theta_bins"]) - 1 and len(c["hist"][0]) == len(c["rh_bins"]) - 1


def test_plot_comfort_field():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from homesweethome import plotting
    ax = plotting.plot_comfort_field(theta=np.array([20.0, 22.0]), rh=np.array([0.4, 0.5]), label="x")
    assert len(ax.patches) == 2
    plt.close(ax.figure)
