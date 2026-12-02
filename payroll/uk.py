"""UK gross-to-net: cumulative PAYE (tax code 1257L), Class 1 NIC and Plan 2 student loan per period."""
from .rules import load, r2

R = load("UK")


def _free_pay_annual(code: str) -> float:
    """1257L -> 12,579 (code number x 10 + 9), as in HMRC pay adjustment tables."""
    return int(code.rstrip("LMNT")) * 10 + 9


def _tax_on(taxable: float, frac: float) -> float:
    it = R["income_tax"]
    basic = it["basic_band"] * frac
    add = (it["additional_threshold"] - it["personal_allowance"]) * frac
    t = min(taxable, basic) * it["basic_rate"]
    t += max(0.0, min(taxable, add) - basic) * it["higher_rate"]
    t += max(0.0, taxable - add) * it["additional_rate"]
    return t


def nic(ni_pay: float) -> tuple[float, float]:
    m, c = R["national_insurance_class1"]["monthly"], R["national_insurance_class1"]
    ee = max(0.0, min(ni_pay, m["upper_earnings_limit"]) - m["primary_threshold"]) * c["employee_main_rate"]
    ee += max(0.0, ni_pay - m["upper_earnings_limit"]) * c["employee_upper_rate"]
    er = max(0.0, ni_pay - m["secondary_threshold"]) * c["employer_rate"]
    return r2(ee), r2(er)


def gross_to_net(tax_month: int, cash: dict, rsu: float = 0.0, pension_pct: float = 0.0, ytd: dict | None = None,
                 tax_code: str = "1257L", week1_month1: bool = False, student_loan: bool = False) -> dict:
    """tax_month: 1 = April ... 9 = December. week1_month1: emergency non-cumulative basis (new starter, no P45)."""
    ytd = ytd or {"taxable": 0.0, "tax": 0.0}
    cash_gross = sum(cash.values())
    pension = r2(cash.get("salary", 0.0) * pension_pct)
    pay_for_tax = cash_gross + rsu - pension            # net pay arrangement: pension relieved for tax only
    ni_pay = cash_gross + rsu                           # RSUs over listed shares are readily convertible assets

    if week1_month1:
        frac = 1 / 12
        taxable = max(0.0, int(pay_for_tax - _free_pay_annual(tax_code) * frac))
        tax = r2(_tax_on(taxable, frac))
        new_ytd = {"taxable": ytd["taxable"] + pay_for_tax, "tax": ytd["tax"] + tax}
    else:
        frac = tax_month / 12
        cum_pay = ytd["taxable"] + pay_for_tax
        taxable = max(0.0, int(cum_pay - _free_pay_annual(tax_code) * frac))   # taxable pay rounded down to £
        tax = r2(_tax_on(taxable, frac) - ytd["tax"])
        new_ytd = {"taxable": cum_pay, "tax": ytd["tax"] + tax}

    ee_ni, er_ni = nic(ni_pay)
    sl = 0.0
    if student_loan:
        p2 = R["student_loan"]["plan_2"]
        sl = float(int(max(0.0, ni_pay - p2["annual_threshold"] / 12) * p2["rate"]))  # rounded down to £
    deductions = tax + ee_ni + pension + sl
    out = {
        "cash_gross": r2(cash_gross), "rsu_notional": r2(rsu), "taxable_pay": r2(pay_for_tax),
        "income_tax": tax, "usc": 0.0, "ee_social": ee_ni, "pension_ee": pension, "student_loan": sl,
        "net_pay": r2(cash_gross - deductions), "er_social": er_ni,
    }
    out["ytd"] = new_ytd
    return out
