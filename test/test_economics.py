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
    assert ec.kfw458_rate(taxable_income=35000) == pytest.approx(0.76)        # 30 + 16 + 30
    assert ec.kfw458_rate(taxable_income=25000) == pytest.approx(0.80)        # capped
    assert ec.kfw458_rate(taxable_income=48000, children=True) == pytest.approx(0.76)
    # half-yearly steps from 01.02.2027: bonus 16, 12, 8, 4, 0 points; cost cap 28000 - 750 k
    assert ec.kfw458_rate(date="2027-01-31") == pytest.approx(0.46)
    assert ec.kfw458_rate(date="2027-02-01") == pytest.approx(0.42)
    assert ec.kfw458_rate(date="2027-08-01") == pytest.approx(0.38)
    assert ec.kfw458_rate(date="2028-08-01") == pytest.approx(0.30)
    assert ec.kfw458_cost_cap(date="2026-12-20") == pytest.approx(28000)
    assert ec.kfw458_cost_cap(date="2030-08-01") == pytest.approx(22000)
    assert ec.kfw458_subsidy(40000) == pytest.approx(0.46*28000)
