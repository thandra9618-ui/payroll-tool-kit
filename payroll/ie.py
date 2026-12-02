"""Ireland gross-to-net: PAYE and USC on the cumulative basis, PRSI per pay period."""
import datetime as dt

from .rules import load, r2

R = load("IE")
W2M = 52 / 12                         # weekly PRSI thresholds -> monthly


def _prsi_rates(pay_date: dt.date) -> dict:
    for p in R["prsi_class_a"]["periods"]:
        if p["from"] <= pay_date <= p["to"]:
            return p
    raise ValueError(f"No PRSI rates for {pay_date}")


def _band_tax(amount: float, bands: list, fraction: float) -> float:
    """Tax on `amount` using annual bands scaled by `fraction` of the year (cumulative basis)."""
    tax, lower = 0.0, 0.0
    for b in bands:
        upper = b["up_to"] * fraction if b["up_to"] is not None else float("inf")
        if amount > lower:
            tax += (min(amount, upper) - lower) * b["rate"]
        lower = upper
    return tax


def prsi(prsi_pay: float, pay_date: dt.date, er_prsi_pay: float | None = None) -> tuple[float, float]:
    """Employee and employer Class A PRSI for one monthly period."""
    c, rates = R["prsi_class_a"], _prsi_rates(pay_date)
    exempt, credit_top = c["weekly_exempt_up_to"] * W2M, c["weekly_credit_band_up_to"] * W2M
    if prsi_pay <= exempt:
        ee = 0.0
    else:
        ee = prsi_pay * rates["employee"]
        if prsi_pay <= credit_top:          # subclass AX: credit reduced by 1/6 of pay above the exempt limit
            credit = max(0.0, c["weekly_max_credit"] * W2M - (prsi_pay - exempt) / 6)
            ee = max(0.0, ee - credit)
    er_base = prsi_pay if er_prsi_pay is None else er_prsi_pay
    er_rate = rates["employer_reduced"] if er_base <= c["weekly_reduced_employer_up_to"] * W2M else rates["employer"]
    return r2(ee), r2(er_base * er_rate)


def gross_to_net(month: int, pay_date: dt.date, cash: dict, rsu: float = 0.0, pension_pct: float = 0.0,
                 ytd: dict | None = None, emergency: bool = False, exclusion_order: bool = False) -> dict:
    """One monthly pay run for one employee.

    cash:   cash pay elements for the month, e.g. {"salary": 5000, "bonus": 1000}
    rsu:    market value of share-settled RSUs vesting this month (notional pay)
    ytd:    {"taxable": .., "tax": .., "usc_pay": .., "usc": ..} before this month (cumulative basis)
    exclusion_order: Revenue PAYE exclusion order in force (no Income Tax or USC deducted)
    """
    ytd = ytd or {"taxable": 0.0, "tax": 0.0, "usc_pay": 0.0, "usc": 0.0}
    cash_gross = sum(cash.values())
    pension = r2(cash.get("salary", 0.0) * pension_pct)
    taxable = cash_gross + rsu - pension               # pension relieved for income tax only
    usc_pay = cash_gross + rsu
    frac = month / 12

    if exclusion_order:
        tax = usc = 0.0
    elif emergency:                                     # emergency basis: no credits, top rates, non-cumulative
        tax = r2(taxable * R["income_tax"]["emergency"]["rate"])
        usc = r2(usc_pay * R["usc"]["emergency_rate"])
    else:
        it = R["income_tax"]
        cum_taxable = ytd["taxable"] + taxable
        srcop = it["srcop_single"] * frac
        credits = sum(it["credits"].values()) * frac
        gross_tax = min(cum_taxable, srcop) * it["standard_rate"] + max(0.0, cum_taxable - srcop) * it["higher_rate"]
        tax = r2(max(0.0, gross_tax - credits) - ytd["tax"])
        cum_usc_pay = ytd["usc_pay"] + usc_pay
        annualised = cum_usc_pay / frac
        cum_usc = 0.0 if annualised <= R["usc"]["exemption_threshold"] else _band_tax(cum_usc_pay, R["usc"]["bands"], frac)
        usc = r2(cum_usc - ytd["usc"])

    # employee PRSI on cash + RSU; employer PRSI on cash only (share-settled RSUs exempt)
    ee_prsi, er_prsi = prsi(cash_gross + rsu, pay_date, er_prsi_pay=cash_gross)

    deductions = tax + usc + ee_prsi + pension
    out = {
        "cash_gross": r2(cash_gross), "rsu_notional": r2(rsu), "taxable_pay": r2(taxable),
        "income_tax": tax, "usc": usc, "ee_social": ee_prsi, "pension_ee": pension,
        "net_pay": r2(cash_gross - deductions), "er_social": er_prsi, "student_loan": 0.0,
    }
    out["ytd"] = {"taxable": ytd["taxable"] + taxable, "tax": ytd["tax"] + tax,
                  "usc_pay": ytd["usc_pay"] + usc_pay, "usc": ytd["usc"] + usc}
    return out


def annual_tax_liability(salary: float) -> dict:
    """Full-year Income Tax, USC and PRSI on a salary (used for hypothetical tax)."""
    it = R["income_tax"]
    tax = max(0.0, min(salary, it["srcop_single"]) * it["standard_rate"]
              + max(0.0, salary - it["srcop_single"]) * it["higher_rate"] - sum(it["credits"].values()))
    usc = 0.0 if salary <= R["usc"]["exemption_threshold"] else _band_tax(salary, R["usc"]["bands"], 1.0)
    return {"income_tax": r2(tax), "usc": r2(usc)}
