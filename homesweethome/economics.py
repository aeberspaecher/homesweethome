"""Economics of renovation: annuity, present value, cost of saved energy, subsidies.

Dynamic investment appraisal in the spirit of VDI 2067-1: an investment I is
spread over its service life n at the interest rate i with the annuity
factor a = i (1+i)^n/((1+i)^n - 1). Energy savings that grow with the price
escalation r are discounted with the present value factor of an escalating
series, b = sum_{t=1..n} ((1+r)/(1+i))^t. The **cost of saved energy** is
the annuity of the energy-related investment divided by the yearly energy
saved; a measure pays when it is below the energy price.

Only the **energy-related** part of the cost counts: if the facade needs new
render anyway, the render and scaffold are Ohnehin-Kosten (sowieso-Kosten)
and the insulation pays only for the extra cost.

The **CO2 price** on gas and heating oil (BEHG until 2027, EU ETS2 from
2028) raises their price by p_CO2 e (1 + VAT) per kWh, with the fuel emission
factor e of the EBeV. `co2_price` gives the price of a year for one of three
scenarios; they are assumptions to try, not forecasts. Gas and oil boilers
installed under the GModG must burn a rising share of biogenic fuel from 2029
(`bio_share`), which carries no CO2 price but costs more.

The subsidy functions follow the BEG programmes as of July 2026 (constants in
`homesweethome.constants` with their sources). Subsidy rules change often;
check the current guidelines of BAFA and KfW before applying.

References
----------
VDI 2067-1:2012-09, Wirtschaftlichkeit gebäudetechnischer Anlagen --
Grundlagen und Kostenberechnung.
Richtlinie für die Bundesförderung für effiziente Gebäude --
Einzelmaßnahmen (BEG EM) vom 20.07.2026, BAnz AT 27.08.2026 B1.
KfW, Merkblatt und Infografik Heizungsförderung für Privatpersonen (458),
Stand 21.07.2026.
Brennstoffemissionshandelsgesetz (BEHG) § 10; Emissionsberichterstattungs-
verordnung 2030 (EBeV 2030), Anlage 1.
Gebäudemodernisierungsgesetz (GModG) § 43, BGBl. 2026 I Nr. 226.

Examples
--------
>>> round(annuity_factor(0.0, 20), 4)
0.05
>>> round(annuity_factor(0.03, 20), 4)
0.0672
"""

import datetime

import numpy as np

from .constants import (CO2_PRICE_BEHG, CO2_PRICE_FACTOR, CO2_PRICE_SCENARIOS, VAT,
                        BEG_EM_CAPS, BEG_EM_ISFP_BONUS, BEG_EM_MIN_INVEST, BEG_EM_RATE,
                        KFW458_BASE, KFW458_BASE_HP_NON_EU, KFW458_CHILD_INCOME_REDUCTION,
                        KFW458_CLIMATE_BONUS,
                        KFW458_CLIMATE_BONUS_STEP, KFW458_COST_CAP, KFW458_COST_CAP_STEP,
                        KFW458_HP_ORIGIN_START, KFW458_INCOME_BONUS, KFW458_MAX_RATE, KFW458_STEP_START,
                        GAS_BIO_SHARE, GAS_BIO_SHARE_START)


def annuity_factor(rate, years):
    """Annuity factor a = i (1+i)^n/((1+i)^n - 1); 1/n for i = 0."""
    if rate == 0:
        return 1.0/years
    q = (1.0 + rate)**years
    return rate*q/(q - 1.0)


def present_value_factor(rate, years, escalation=0.0):
    """Present value of a yearly payment of 1 that grows with `escalation`, paid at year ends."""
    t = np.arange(1, years + 1)
    return float(np.sum(((1.0 + escalation)/(1.0 + rate))**t))


def net_present_value(investment, annual_saving, years, rate, escalation=0.0, residual=0.0):
    """Net present value of an investment with escalating yearly savings, EUR.

    The residual value at the end of `years` is discounted as well.
    """
    return (-investment + annual_saving*present_value_factor(rate, years, escalation)
            + residual/(1.0 + rate)**years)


def cost_of_saved_energy(investment, energy_saved, years, rate):
    """Annuity of the investment per kWh saved per year, EUR/kWh."""
    return investment*annuity_factor(rate, years)/energy_saved


def payback_time(investment, annual_saving, rate=0.0, escalation=0.0, horizon=100):
    """Years until the discounted savings reach the investment (inf if never within horizon)."""
    t = np.arange(1, horizon + 1)
    cum = np.cumsum(annual_saving*((1.0 + escalation)/(1.0 + rate))**t)
    k = np.argmax(cum >= investment)
    if cum[k] < investment:
        return np.inf
    prev = cum[k - 1] if k > 0 else 0.0
    return float(k + (investment - prev)/(cum[k] - prev))


def _caps(caps, dwellings):
    first, mid, rest = caps
    n = max(int(dwellings), 1)
    return first + mid*min(max(n - 1, 0), 5) + rest*max(n - 6, 0)


def beg_em_subsidy(cost, isfp=False, dwellings=1):
    """Subsidy of BEG Einzelmaßnahmen (envelope, ventilation, optimisation), EUR.

    15 % of the eligible cost up to the cap (30000 EUR for the first dwelling,
    60000 EUR with an iSFP); with an iSFP 5 points more on the part above the
    cap without iSFP.
    """
    if cost < BEG_EM_MIN_INVEST:
        return 0.0
    cap0, cap1 = _caps(BEG_EM_CAPS[False], dwellings), _caps(BEG_EM_CAPS[True], dwellings)
    if not isfp:
        return BEG_EM_RATE*min(cost, cap0)
    return BEG_EM_RATE*min(cost, cap1) + BEG_EM_ISFP_BONUS*max(min(cost, cap1) - cap0, 0.0)


def _half_years_since(date, start=KFW458_STEP_START):
    d = datetime.date.fromisoformat(str(date))
    s = datetime.date.fromisoformat(start)
    if d < s:
        return 0
    months = (d.year - s.year)*12 + (d.month - s.month)
    return months//6 + 1


def kfw458_rate(owner_occupier=True, replaces_fossil=True, taxable_income=None, children=False,
                date="2026-12-20", non_eu_heat_pump=False):
    """Subsidy rate of KfW 458 (heating), as a fraction, for an application on `date`.

    Base rate, climate speed bonus and income bonus, together at most 80 % up to
    30000 EUR of taxable income (one child lowers the income by 10000 EUR) and 70 %
    above. `non_eu_heat_pump`: a heat pump made outside the EU, whose base rate is
    halved from `constants.KFW458_HP_ORIGIN_START`.
    """
    halved = non_eu_heat_pump and str(date) >= KFW458_HP_ORIGIN_START
    rate = KFW458_BASE_HP_NON_EU if halved else KFW458_BASE
    steps = _half_years_since(date)
    if owner_occupier and replaces_fossil:
        rate += max(KFW458_CLIMATE_BONUS - KFW458_CLIMATE_BONUS_STEP*steps, 0.0)
    income = float("inf")
    if owner_occupier and taxable_income is not None:
        income = taxable_income - (KFW458_CHILD_INCOME_REDUCTION if children else 0.0)
        rate += next((bonus for limit, bonus in KFW458_INCOME_BONUS if income <= limit), 0.0)
    return min(rate, next(top for limit, top in KFW458_MAX_RATE if income <= limit))


def kfw458_cost_cap(dwellings=1, date="2026-12-20"):
    """Eligible cost of KfW 458 for a building with `dwellings` dwellings, EUR."""
    steps = _half_years_since(date)
    first, mid, rest = KFW458_COST_CAP
    return _caps((first - KFW458_COST_CAP_STEP*steps, mid, rest), dwellings)


def kfw458_subsidy(cost, dwellings=1, date="2026-12-20", **kw):
    """Subsidy of KfW 458 in EUR (rate from `kfw458_rate`, cost up to `kfw458_cost_cap`)."""
    return kfw458_rate(date=date, **kw)*min(cost, kfw458_cost_cap(dwellings, date))


def co2_price(year, scenario="mittel"):
    """CO2 price in EUR/t of heating fuels in a year.

    Parameters
    ----------
    year : int or array_like
    scenario : {"niedrig", "mittel", "hoch"}
        Assumption for the EU ETS2 from 2028; up to 2027 the BEHG prices hold.

    Examples
    --------
    >>> co2_price(2025)
    55.0
    >>> float(co2_price(2031, "mittel"))
    110.0
    """
    year = np.asarray(year, float)
    anchors = sorted(CO2_PRICE_BEHG.items()) + list(CO2_PRICE_SCENARIOS[scenario])
    ys, ps = zip(*anchors, strict=True)
    out = np.interp(year, ys, ps, left=0.0)
    out = np.where(year < ys[0], 0.0, out)
    return float(out) if out.ndim == 0 else out


def co2_surcharge(carrier, year, scenario="mittel"):
    """Price added by the CO2 price to one kWh of fuel, EUR/kWh incl. VAT.

    Zero for carriers without a CO2 price (electricity, wood).

    Examples
    --------
    >>> round(co2_surcharge("gas", 2025), 4)   # 55 EUR/t * 0.202 kg/kWh * 1.19
    0.0132
    """
    e = CO2_PRICE_FACTOR.get(carrier, 0.0)
    return co2_price(year, scenario)*e/1000.0*(1.0 + VAT)

def bio_share(year, installed="2027-01-01"):
    """Minimum biogenic share of the fuel of a gas or oil boiler in a year.

    Parameters
    ----------
    year : int or array_like
    installed : str
        ISO date of installation; boilers installed before the GModG came
        into force (`GAS_BIO_SHARE_START`) are exempt.

    Examples
    --------
    >>> bio_share(2028), bio_share(2029), bio_share(2037), bio_share(2045)
    (0.0, 0.1, 0.3, 0.6)
    >>> bio_share(2040, installed="2020-05-01")
    0.0
    """
    y = np.asarray(year, float)
    out = np.zeros_like(y)
    if str(installed) >= GAS_BIO_SHARE_START:
        for start, share in GAS_BIO_SHARE:
            out = np.where(y >= start, share, out)
    return float(out) if out.ndim == 0 else out
