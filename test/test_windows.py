import pytest

from homesweethome.windows import FRAMES, GLAZINGS, Glazing, Frame, Window


def test_areas_and_u_w_by_hand():
    w = Window(1.2, 1.5, Glazing("g", 1.0, 0.5), Frame("f", 2.0), frame_width=0.1, psi_g=0.05)
    A_g = 1.0*1.3
    assert w.A_g == pytest.approx(A_g)
    assert w.A_f == pytest.approx(1.8 - A_g)
    assert w.l_g == pytest.approx(2*(1.0 + 1.3))
    assert w.U_w == pytest.approx((A_g*1.0 + (1.8 - A_g)*2.0 + 4.6*0.05)/1.8)
    assert w.g_w == pytest.approx(0.5*A_g/1.8)
    assert w.solar_gain(500, F_c=0.3) == pytest.approx(0.5*A_g*0.3*500)
    assert w.heat_loss(20, -10) == pytest.approx(w.U_w*1.8*30)


def test_mullion_reduces_glass():
    a = Window(1.5, 1.5, GLAZINGS["zweifach"], FRAMES["holz"])
    b = Window(1.5, 1.5, GLAZINGS["zweifach"], FRAMES["holz"], mullions=1)
    assert b.A_g < a.A_g and b.l_g > a.l_g
    assert b.U_w > a.U_w   # frame and edge are worse than the glass here


def test_ordering_of_typical_windows():
    U = [Window(1.23, 1.48, GLAZINGS[k], FRAMES["kunststoff"]).U_w
         for k in ("einfach", "zweifach_luft", "zweifach", "dreifach")]
    assert U == sorted(U, reverse=True)
