"""Runs a payroll month for the whole workforce and builds year-to-date history."""
import datetime as dt

import pandas as pd

from . import ie, mobility, nl, uk
from .rules import r2
from .workforce import ENTITIES

YEAR = 2026
WORKDAYS = 260
COLS = ["income_tax", "usc", "ee_social", "pension_ee", "student_loan", "hypo_tax", "net_pay", "er_social"]


def pay_date(cc: str, month: int) -> dt.date:
    d = dt.date(YEAR, month, ENTITIES[cc]["pay_day"])
    while d.weekday() >= 5:
        d -= dt.timedelta(days=1)
    return d


def uk_tax_month(month: int) -> int:
    return month - 3            # April = 1 ... December = 9 (pay dates after the 5th)


def _run_one(emp: dict, month: int, cash: dict, rsu: float, ytd: dict, flags: dict) -> dict:
    cc = emp["country"]
    if cc == "IE":
        res = ie.gross_to_net(month, pay_date("IE", month), cash, rsu, emp["pension_pct"], ytd,
                              emergency=flags.get("emergency", False),
                              exclusion_order=bool(emp["assignment"]))
    elif cc == "UK":
        res = uk.gross_to_net(uk_tax_month(month), cash, rsu, emp["pension_pct"], ytd,
                              week1_month1=flags.get("week1_month1", False),
                              student_loan=emp["student_loan_plan2"])
    else:
        res = nl.gross_to_net(cash, rsu, ytd, flex_contract=emp["flex_contract"])
    res["hypo_tax"] = 0.0
    if emp["assignment"]:
        h = mobility.hypothetical_tax_month(emp["annual_salary"])
        res["hypo_tax"] = r2(h["hypo_income_tax"] + h["hypo_usc"])
        res["net_pay"] = r2(res["net_pay"] - res["hypo_tax"])
    return res


def empty_ytd(cc: str) -> dict:
    return {"IE": {"taxable": 0.0, "tax": 0.0, "usc_pay": 0.0, "usc": 0.0},
            "UK": {"taxable": 0.0, "tax": 0.0}, "NL": {"sv": 0.0}}[cc]


def build_history(wf: pd.DataFrame, through_month: int = 11) -> tuple[dict, pd.DataFrame]:
    """Regular salary months up to `through_month`. Returns YTD state and the last month's results."""
    ytd, last = {}, []
    for emp in wf.to_dict("records"):
        cc, state = emp["country"], empty_ytd(emp["country"])
        first = 4 if cc == "UK" else 1
        for m in range(first, through_month + 1):
            cash = {"salary": emp["annual_salary"] / 12}
            if cc == "NL" and m == 5:
                cash["holiday_allowance"] = emp["annual_salary"] * 0.08
            res = _run_one(emp, m, cash, 0.0, state, {})
            state = res.pop("ytd")
            if m == through_month:
                row = _row(emp, m, cash, res)
                row["rsu_tax_cover"], row["status"] = 0.0, emp["status"]
                last.append(row)
        ytd[emp["employee_id"]] = state
    return ytd, pd.DataFrame(last)


def _row(emp: dict, month: int, cash: dict, res: dict) -> dict:
    row = {"employee_id": emp["employee_id"], "country": emp["country"], "entity": emp["entity"],
           "currency": ENTITIES[emp["country"]]["currency"], "period": f"{YEAR}-{month:02d}",
           "salary": r2(cash.get("salary", 0.0)), "overtime": r2(cash.get("overtime", 0.0)),
           "bonus": r2(cash.get("bonus", 0.0)), "holiday_pay": r2(cash.get("holiday_pay", 0.0)),
           "cash_gross": res["cash_gross"], "rsu_notional": res["rsu_notional"], "taxable_pay": res["taxable_pay"]}
    row.update({c: res.get(c, 0.0) for c in COLS})
    if "er_detail" in res:
        row.update({f"er_{k}": v for k, v in res["er_detail"].items() if k != "premium_base"})
    return row


def run_month(wf: pd.DataFrame, inputs: pd.DataFrame, ytd: dict, month: int = 12) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Applies the month's HR inputs and calculates every employee. Returns (results, updated workforce)."""
    wf = wf.copy()
    days_in_month = 31
    # joiners first, so they are in the population
    for j in inputs[inputs.type == "joiner"].itertuples():
        cc = j.employee_id[:2]
        wf.loc[len(wf)] = {"employee_id": j.employee_id, "country": cc, "entity": ENTITIES[cc]["entity"],
                           "name": "New Starter", "department": "Customer Operations", "grade": "L2",
                           "annual_salary": float(j.amount), "start_date": dt.date(YEAR, month, 1),
                           "pension_pct": 0.0, "student_loan_plan2": False, "flex_contract": False,
                           "rsu_eligible": False, "status": "joiner", "assignment": ""}
        if j.employee_id == "IE1141":                 # RPN carries pay and tax from the previous employer
            hist, _ = build_history(wf[wf.employee_id == j.employee_id], through_month=month - 1)
            ytd[j.employee_id] = hist[j.employee_id]
        else:
            ytd[j.employee_id] = empty_ytd(cc)

    rows = []
    by_emp = {k: g for k, g in inputs.groupby("employee_id")}
    for emp in wf.to_dict("records"):
        ev = by_emp.get(emp["employee_id"], pd.DataFrame(columns=inputs.columns))
        types = dict(zip(ev.type, ev.amount))
        daily = emp["annual_salary"] / WORKDAYS
        salary = emp["annual_salary"] / 12
        if "salary_change" in types:
            salary *= types["salary_change"]
        cash = {"salary": salary}
        if "leaver" in types:
            cash["salary"] = salary * 15 / days_in_month
            cash["holiday_pay"] = daily * types["leaver"]
        if "unpaid_leave" in types:
            cash["salary"] -= daily * types["unpaid_leave"]
        for k in ("overtime", "bonus"):
            if k in types:
                cash[k] = types[k]
        rsu = types.get("rsu_vest", 0.0)
        flags = {"emergency": emp["employee_id"] == "IE1142", "week1_month1": emp["employee_id"] == "UK1101"}
        res = _run_one(emp, month, cash, rsu, ytd[emp["employee_id"]], flags)
        cover = 0.0
        if rsu:   # sell-to-cover: the broker sells enough vested shares to fund the employee taxes on the RSU
            base = _run_one(emp, month, cash, 0.0, dict(ytd[emp["employee_id"]]), flags)
            ded = lambda r: r["income_tax"] + r["usc"] + r["ee_social"] + r["student_loan"]
            cover = r2(ded(res) - ded(base))
            res["net_pay"] = r2(res["net_pay"] + cover)
        ytd[emp["employee_id"]] = res.pop("ytd")
        row = _row(emp, month, cash, res)
        row["rsu_tax_cover"] = cover
        row["status"] = "leaver" if "leaver" in types else emp["status"]
        rows.append(row)
    return pd.DataFrame(rows), wf
