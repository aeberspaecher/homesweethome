"""Tests of homesweethome.economics against hand calculations."""

import pytest

from homesweethome import economics as ec


def test_annuity_and_present_value():
    assert ec.annuity_factor(0.0, 20) == pytest.approx(0.05)
    q = 1.03**20
    assert ec.annuity_factor(0.03, 20) == pytest.approx(0.03*q/(q - 1))
    # without escalation the present value factor is the inverse of the annuity factor
    assert ec.present_value_factor(0.03, 20) == pytest.approx(1/ec.annuity_factor(0.03, 20))
    assert ec.present_value_factor(0.02, 10, 0.02) == pytest.approx(10.0)


def test_npv_and_payback():
    assert ec.net_present_value(1000, 100, 10, 0.0) == pytest.approx(0.0)
    assert ec.payback_time(1000, 100) == pytest.approx(10.0)
    assert ec.payback_time(1000, 100, rate=0.03) > 10.0
    assert ec.payback_time(1000, 1) == float("inf")


def test_cost_of_saved_energy():
    # 20000 EUR over 30 years at 0 % for 5000 kWh/a: 20000/30/5000
    assert ec.cost_of_saved_energy(20000, 5000, 30, 0.0) == pytest.approx(20000/30/5000)


def test_beg_em():
    assert ec.beg_em_subsidy(200) == 0.0
    assert ec.beg_em_subsidy(20000) == pytest.approx(3000)
    assert ec.beg_em_subsidy(50000) == pytest.approx(4500)               # capped at 30000
    assert ec.beg_em_subsidy(50000, isfp=True) == pytest.approx(0.15*50000 + 0.05*20000)
    assert ec.beg_em_subsidy(80000, isfp=True) == pytest.approx(0.15*60000 + 0.05*30000)
    assert ec.beg_em_subsidy(10**6, dwellings=8) == pytest.approx(0.15*(30000 + 5*15000 + 2*8000))


def test_kfw458_rates_and_schedule():
    assert ec.kfw458_rate(date="2026-12-20") == pytest.approx(0.46)
    assert ec.kfw458_rate(replaces_fossil=False) == pytest.approx(0.30)
    assert ec.kfw458_rate(owner_occupier=False) == pytest.approx(0.30)
    assert ec.kfw458_rate(taxable_income=35000) == pytest.approx(0.70)        # 30 + 16 + 30, capped
    assert ec.kfw458_rate(taxable_income=25000) == pytest.approx(0.80)        # capped
    assert ec.kfw458_rate(taxable_income=48000, children=True) == pytest.approx(0.70)
    assert ec.kfw458_rate(taxable_income=38000, children=True) == pytest.approx(0.80)
    assert ec.kfw458_rate(taxable_income=45000) == pytest.approx(0.56)        # 30 + 16 + 10
    # a heat pump from outside the EU loses half the base rate from July 2027
    assert ec.kfw458_rate(date="2027-06-30", non_eu_heat_pump=True) == pytest.approx(0.42)
    assert ec.kfw458_rate(date="2027-07-01", non_eu_heat_pump=True) == pytest.approx(0.27)
    # half-yearly steps from 01.02.2027: bonus 16, 12, 8, 4, 0 points; cost cap 28000 - 750 k
    assert ec.kfw458_rate(date="2027-01-31") == pytest.approx(0.46)
    assert ec.kfw458_rate(date="2027-02-01") == pytest.approx(0.42)
    assert ec.kfw458_rate(date="2027-08-01") == pytest.approx(0.38)
    assert ec.kfw458_rate(date="2028-08-01") == pytest.approx(0.30)
    assert ec.kfw458_cost_cap(date="2026-12-20") == pytest.approx(28000)
    assert ec.kfw458_cost_cap(date="2030-08-01") == pytest.approx(22000)
    assert ec.kfw458_subsidy(40000) == pytest.approx(0.46*28000)


def test_co2_price():
    # BEHG fixed prices, corridor midpoint, linear scenario anchors
    assert ec.co2_price(2024) == 45.0
    assert ec.co2_price(2027) == 60.0
    assert ec.co2_price(2028, "hoch") == 120.0
    assert ec.co2_price(2030, "hoch") == pytest.approx(120 + 2/4*180)
    assert ec.co2_price(2040, "mittel") == 150.0
    assert ec.co2_price(2020) == 0.0
    # gas: 56.1 t/TJ = 0.20196 kg/kWh; 100 EUR/t and 19 % VAT give 2.40 ct/kWh
    assert ec.co2_surcharge("gas", 2032, "mittel") == pytest.approx(
        ec.co2_price(2032, "mittel")*0.20196/1000*1.19)
    assert ec.co2_surcharge("strom", 2032) == 0.0


def test_bio_share_steps_only_for_new_boilers():
    from homesweethome.economics import bio_share
    shares = bio_share([2028, 2029, 2030, 2034, 2035, 2040, 2050])
    assert list(shares) == [0.0, 0.10, 0.15, 0.15, 0.30, 0.60, 0.60]
    assert bio_share(2045, installed="2026-07-28") == 0.0
