"""Post-validation outputs: GL journal, statutory liabilities, payment totals and the approval log."""
import datetime as dt

import pandas as pd

from .rules import r2
from .workforce import ENTITIES

AUTHORITY = {"IE": "Revenue Commissioners", "UK": "HM Revenue & Customs", "NL": "Belastingdienst"}
DUE = {"IE": dt.date(2027, 1, 23), "UK": dt.date(2027, 1, 22), "NL": dt.date(2027, 1, 31)}


def gl_journal(internal: pd.DataFrame, shadow_tax_nl: float = 0.0) -> pd.DataFrame:
    lines = []
    for cc, g in internal.groupby("country"):
        ent, cur = ENTITIES[cc]["entity"], ENTITIES[cc]["currency"]
        emp_tax = g.income_tax.sum() + g.usc.sum() + g.ee_social.sum() + g.student_loan.sum()
        L = lambda acc, name, dr=0.0, cr=0.0: lines.append(
            {"entity": ent, "currency": cur, "account": acc, "description": name, "debit": r2(dr), "credit": r2(cr)})
        L("6000", "Salaries and wages (cash gross)", dr=g.cash_gross.sum())
        L("6010", "Employer social security", dr=g.er_social.sum())
        L("1290", "Broker receivable: RSU sell-to-cover", dr=g.rsu_tax_cover.sum())
        L("2200", "Net pay payable (bank file)", cr=g.net_pay.sum())
        L("2210", f"{AUTHORITY[cc]}: employee taxes and social", cr=emp_tax)
        L("2211", f"{AUTHORITY[cc]}: employer social", cr=g.er_social.sum())
        L("2220", "Pension contributions payable", cr=g.pension_ee.sum())
        L("6025", "Hypothetical tax recovered from assignees", cr=g.hypo_tax.sum())
        if cc == "NL" and shadow_tax_nl:
            L("6020", "Assignment tax cost (shadow payroll, tax equalised)", dr=shadow_tax_nl)
            L("2210", "Belastingdienst: shadow payroll wage tax", cr=shadow_tax_nl)
    j = pd.DataFrame(lines)
    return j[(j.debit != 0) | (j.credit != 0)].reset_index(drop=True)


def journal_balances(j: pd.DataFrame) -> pd.DataFrame:
    b = j.groupby("entity")[["debit", "credit"]].sum().round(2)
    b["balanced"] = (b.debit - b.credit).abs() < 0.01
    return b


def liabilities(internal: pd.DataFrame, shadow_tax_nl: float = 0.0) -> pd.DataFrame:
    rows = []
    for cc, g in internal.groupby("country"):
        amount = (g.income_tax.sum() + g.usc.sum() + g.ee_social.sum() + g.student_loan.sum() + g.er_social.sum()
                  + (shadow_tax_nl if cc == "NL" else 0.0))
        rows.append({"country": cc, "authority": AUTHORITY[cc], "currency": ENTITIES[cc]["currency"],
                     "amount_due": r2(amount), "due_date": DUE[cc]})
    return pd.DataFrame(rows)


def payment_totals(internal: pd.DataFrame) -> pd.DataFrame:
    p = internal.groupby(["country", "currency"]).agg(payees=("employee_id", "count"), net_pay=("net_pay", "sum"))
    return p.round(2).reset_index()


def approval_log(open_high_v1: int, open_high_v2: int, run_ts: dt.datetime) -> pd.DataFrame:
    """Maker-checker sign-off. Approval is blocked while any high-severity exception is open."""
    t = lambda h: run_ts + dt.timedelta(hours=h)
    rows = [
        {"time": t(0), "actor": "Payroll analyst (maker)", "action": "Ran independent calculation and reconciliation, draft v1",
         "result": f"{open_high_v1} high-severity root causes open"},
        {"time": t(0.5), "actor": "System control", "action": "Approval gate",
         "result": "BLOCKED: high-severity exceptions open" if open_high_v1 else "passed"},
        {"time": t(1), "actor": "Payroll analyst (maker)", "action": "Exceptions sent to provider with evidence", "result": "sent"},
        {"time": t(48), "actor": "Payroll provider", "action": "Corrected register returned, draft v2", "result": "received"},
        {"time": t(49), "actor": "Payroll analyst (maker)", "action": "Re-ran reconciliation on v2",
         "result": f"{open_high_v2} high-severity root causes open"},
        {"time": t(50), "actor": "Payroll lead (checker)", "action": "Reviewed reconciliation, variances, journal, liabilities",
         "result": "approved" if open_high_v2 == 0 else "rejected"},
        {"time": t(51), "actor": "Treasury", "action": "Bank payment file released",
         "result": "released" if open_high_v2 == 0 else "held"},
    ]
    return pd.DataFrame(rows)
