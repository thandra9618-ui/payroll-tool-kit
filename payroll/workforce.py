"""Synthetic workforce, payroll calendar and monthly HR inputs (no real people)."""
import datetime as dt

import numpy as np
import pandas as pd

ENTITIES = {
    "IE": {"entity": "Northwind Marketplaces Ireland Ltd", "currency": "EUR", "pay_day": 23, "headcount": 140},
    "UK": {"entity": "Northwind Marketplaces UK Ltd", "currency": "GBP", "pay_day": 24, "headcount": 100},
    "NL": {"entity": "Northwind Marketplaces Netherlands BV", "currency": "EUR", "pay_day": 25, "headcount": 60},
}
FIRST = ["Aoife", "Sean", "Niamh", "Ciaran", "Emma", "Oliver", "Amelia", "Harry", "Sophie", "Daan", "Lotte",
         "Sem", "Julia", "Liam", "Priya", "Arjun", "Mei", "Lucas", "Zara", "Tom", "Eva", "Finn", "Isla", "Noah"]
LAST = ["Murphy", "Kelly", "Byrne", "Walsh", "Smith", "Jones", "Taylor", "Brown", "de Jong", "Jansen", "Visser",
        "Bakker", "O'Brien", "Ryan", "Patel", "Khan", "Chen", "Novak", "Silva", "Evans", "Mulder", "Doyle"]
DEPTS = ["Engineering", "Customer Operations", "Finance", "Sales", "Product", "Trust & Safety", "HR"]


def build_workforce(seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for cc, meta in ENTITIES.items():
        for i in range(meta["headcount"]):
            band = rng.choice(["L1", "L2", "L3", "L4"], p=[0.30, 0.35, 0.25, 0.10])
            base = {"L1": 34000, "L2": 52000, "L3": 78000, "L4": 120000}[band]
            salary = round(base * rng.uniform(0.85, 1.25) / 100) * 100
            if cc == "UK":
                salary = round(salary * 0.86 / 100) * 100
            rows.append({
                "employee_id": f"{cc}{1001 + i}", "country": cc, "entity": meta["entity"],
                "name": f"{rng.choice(FIRST)} {rng.choice(LAST)}", "department": rng.choice(DEPTS),
                "grade": band, "annual_salary": float(salary), "start_date": dt.date(2022, 1, 1),
                "pension_pct": float(rng.choice([0.0, 0.03, 0.05, 0.08])) if cc != "NL" else 0.0,
                "student_loan_plan2": bool(cc == "UK" and rng.random() < 0.2),
                "flex_contract": bool(cc == "NL" and rng.random() < 0.15),
                "rsu_eligible": bool(band in ("L3", "L4")),
                "status": "active", "assignment": "",
            })
    wf = pd.DataFrame(rows)
    # internationally mobile employee: Irish employee seconded to the Netherlands for 2026
    wf.loc[wf.employee_id == "IE1001", ["name", "grade", "annual_salary", "assignment", "rsu_eligible"]] = \
        ["Ciaran Doyle", "L3", 85000.0, "IE->NL secondment 2026 (tax equalised)", False]
    return wf


def payroll_calendar(year: int = 2026, month: int = 12) -> pd.DataFrame:
    rows = []
    for cc, meta in ENTITIES.items():
        pay = dt.date(year, month, meta["pay_day"])
        while pay.weekday() >= 5:
            pay -= dt.timedelta(days=1)
        rows += [
            {"country": cc, "step": "HR and variable-pay inputs cut-off", "date": pay - dt.timedelta(days=12)},
            {"country": cc, "step": "Inputs sent to payroll provider", "date": pay - dt.timedelta(days=11)},
            {"country": cc, "step": "Provider returns draft register", "date": pay - dt.timedelta(days=7)},
            {"country": cc, "step": "Validation and reconciliation (this toolkit)", "date": pay - dt.timedelta(days=6)},
            {"country": cc, "step": "Corrections back from provider", "date": pay - dt.timedelta(days=4)},
            {"country": cc, "step": "Payroll approval (maker-checker sign-off)", "date": pay - dt.timedelta(days=3)},
            {"country": cc, "step": "Bank payment file released", "date": pay - dt.timedelta(days=2)},
            {"country": cc, "step": "Pay date", "date": pay},
        ]
    filing = {"IE": "Revenue payroll submission on or before pay date; liabilities paid by 23 Jan 2027 (ROS)",
              "UK": "FPS on or before pay date; PAYE/NIC paid by 22 Jan 2027",
              "NL": "Loonaangifte and payment by 31 Jan 2027"}
    for cc, text in filing.items():
        rows.append({"country": cc, "step": f"Statutory: {text}", "date": None})
    return pd.DataFrame(rows)


def december_inputs(wf: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    """Monthly change file from HR, Benefits and the Stock team for December 2026."""
    rng = np.random.default_rng(seed)
    ev = []
    pick = lambda cc, n, cond=None: (wf[(wf.country == cc) & (wf.assignment == "") & (cond if cond is not None else True)]
                                     .sample(n, random_state=int(rng.integers(1e6))).employee_id.tolist())
    for cc in ENTITIES:
        for e in pick(cc, 6):
            ev.append({"employee_id": e, "type": "overtime", "amount": float(rng.integers(150, 900))})
        for e in pick(cc, 4):
            ev.append({"employee_id": e, "type": "bonus", "amount": float(rng.integers(10, 60) * 100)})
        for e in pick(cc, 5, wf.rsu_eligible):
            ev.append({"employee_id": e, "type": "rsu_vest", "amount": float(rng.integers(30, 160) * 100)})
        for e in pick(cc, 2):
            ev.append({"employee_id": e, "type": "leaver", "amount": float(rng.integers(2, 9)),
                       "note": "last day 15 Dec; amount = untaken holiday days to pay"})
        for e in pick(cc, 2):
            ev.append({"employee_id": e, "type": "salary_change", "amount": 1.05, "note": "5% increase from 1 Dec"})
        for e in pick(cc, 1):
            ev.append({"employee_id": e, "type": "unpaid_leave", "amount": 3.0, "note": "working days"})
    ev.append({"employee_id": "IE1141", "type": "joiner", "amount": 58000.0,
               "note": "starts 1 Dec; RPN received, previous employment pay to date carried on RPN"})
    ev.append({"employee_id": "IE1142", "type": "joiner", "amount": 46000.0,
               "note": "starts 1 Dec; no PPSN yet -> emergency basis"})
    ev.append({"employee_id": "UK1101", "type": "joiner", "amount": 41000.0, "note": "starts 1 Dec; no P45 -> 1257L M1"})
    ev.append({"employee_id": "NL1061", "type": "joiner", "amount": 52000.0, "note": "starts 1 Dec; loonheffingskorting claimed"})
    ev.append({"employee_id": "IE1001", "type": "hypo_tax", "amount": 0.0, "note": "tax-equalised secondee"})
    return pd.DataFrame(ev)
