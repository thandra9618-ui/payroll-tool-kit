"""Hand-worked examples. Each expected figure is worked out in the comment beside it."""
import datetime as dt

import pytest

from payroll import ie, mobility, nl, uk

DEC = dt.date(2026, 12, 23)
SEP = dt.date(2026, 9, 23)


def run_ie_year(salary_month, months=12):
    ytd = None
    for m in range(1, months + 1):
        pdate = dt.date(2026, m, 23)
        r = ie.gross_to_net(m, pdate, {"salary": salary_month}, ytd=ytd)
        ytd = r["ytd"]
    return r


def test_ie_60k_december():
    r = run_ie_year(5000)
    # tax: (3,666.67 x 20% + 1,333.33 x 40%) - 333.33 credits = 933.33
    assert r["income_tax"] == pytest.approx(933.33, abs=0.02)
    # USC: (12,012 x 0.5% + 16,688 x 2% + 31,300 x 3%) / 12 = 1,332.82 / 12 = 111.07
    assert r["usc"] == pytest.approx(111.07, abs=0.02)
    # PRSI from 1 Oct 2026: 4.35% employee, 11.40% employer
    assert r["ee_social"] == 217.50 and r["er_social"] == 570.00


def test_ie_prsi_rates_before_october():
    ee, er = ie.prsi(5000, SEP)
    assert (ee, er) == (210.00, 562.50)          # 4.2% and 11.25%


def test_ie_prsi_exempt_and_credit_band():
    assert ie.prsi(1500, DEC)[0] == 0.0           # below €352/week equivalent
    pay = 380 * 52 / 12                            # €380/week, subclass AX
    credit = 12 * 52 / 12 - (pay - 352 * 52 / 12) / 6
    assert ie.prsi(pay, DEC)[0] == pytest.approx(pay * 0.0435 - credit, abs=0.01)


def test_ie_emergency_basis():
    r = ie.gross_to_net(12, DEC, {"salary": 3000}, emergency=True)
    assert (r["income_tax"], r["usc"]) == (1200.00, 240.00)   # 40% and 8%, no credits


def test_ie_rsu_no_employer_prsi():
    r = ie.gross_to_net(12, DEC, {"salary": 5000}, rsu=10000, ytd={"taxable": 55000, "tax": 10266.63,
                                                                  "usc_pay": 55000, "usc": 1221.75})
    assert r["ee_social"] == pytest.approx(15000 * 0.0435, abs=0.01)   # employee PRSI on cash + shares
    assert r["er_social"] == pytest.approx(5000 * 0.114, abs=0.01)      # employer PRSI on cash only


def test_uk_48k_december_cumulative():
    ytd = None
    for m in range(1, 10):
        r = uk.gross_to_net(m, {"salary": 4000}, ytd=ytd)
        ytd = r["ytd"]
    # to date: pay 36,000 - free pay 9,434.25 -> taxable 26,565 x 20% = 5,313.00
    # previous: 32,000 - 8,386.00 -> 23,614 x 20% = 4,722.80 -> December 590.20
    assert r["income_tax"] == 590.20
    assert r["ee_social"] == 236.16                # (4,000 - 1,048) x 8%
    assert r["er_social"] == 537.45                # (4,000 - 417) x 15%


def test_uk_month1_and_student_loan():
    r = uk.gross_to_net(9, {"salary": 3416.67}, week1_month1=True)
    assert r["income_tax"] == 473.60               # int(3,416.67 - 1,048.25) = 2,368 x 20%
    r = uk.gross_to_net(9, {"salary": 4000}, student_loan=True)
    assert r["student_loan"] == 139.0              # (4,000 - 2,448.75) x 9% = 139.61, rounded down


def test_uk_higher_rate():
    r = uk.gross_to_net(1, {"salary": 8000})
    # taxable int(8,000 - 1,048.25) = 6,951; basic band 3,141.67 x 20% + 3,809.33 x 40%
    assert r["income_tax"] == pytest.approx(3141.67 * 0.2 + (6951 - 3141.67) * 0.4, abs=0.02)


def test_nl_60k():
    # tax 13,900.67 + 7,931.55 = 21,832.22; AHK 1,178.71; AK 4,747.04 -> 15,906.47 a year
    assert nl.annual_wage_tax(60000) == pytest.approx(15906.47, abs=0.01)
    assert nl.gross_to_net({"salary": 5000})["income_tax"] == 1325.54


def test_nl_credit_segments():
    assert nl.arbeidskorting(30000) == pytest.approx(5300 + 0.0195 * 4155, abs=0.01)
    assert nl.algemene_heffingskorting(30000) == pytest.approx(3115 - 0.06398 * 264, abs=0.01)
    assert nl.arbeidskorting(140000) == 0.0 and nl.algemene_heffingskorting(80000) == 0.0


def test_nl_premium_cap():
    r = nl.gross_to_net({"salary": 5000}, ytd={"sv": 79000})
    assert r["er_detail"]["premium_base"] == 409.0      # only up to the €79,409 maximum premium wage


def test_nl_special_reward_marginal():
    r = nl.gross_to_net({"salary": 5000, "bonus": 2000})
    special = nl.annual_wage_tax(62000) - nl.annual_wage_tax(60000)
    assert r["income_tax"] == pytest.approx(1325.54 + special, abs=0.02)


def test_hypo_tax_85k():
    a = ie.annual_tax_liability(85000)
    assert a["income_tax"] == 21200.00              # 8,800 + 16,400 - 4,000
    assert a["usc"] == pytest.approx(60.06 + 333.76 + 1240.32 + 1196.48, abs=0.02)


def test_shadow_gross_up_converges():
    s = mobility.shadow_payroll_month(85000 / 12)
    tax_on_reportable = nl.annual_wage_tax(s["reportable_wage"] * 12, tax_only=True) / 12
    assert s["nl_wage_tax"] == pytest.approx(tax_on_reportable, abs=0.02)
