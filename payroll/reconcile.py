"""Validates the provider's draft register against the independent calculation.

Checks: population (missing, unexpected, duplicate lines), element-by-element differences,
the provider register's own arithmetic, and month-on-month variances. Each exception gets a
likely root cause, a severity and an owner, and exceptions are grouped so a systemic provider
error shows up as one issue rather than 140 lines.
"""
import pandas as pd

from .provider import LAYOUT
from .rules import load

TOL = 0.05
ELEMENTS = ["cash_gross", "rsu_notional", "income_tax", "usc", "ee_social", "pension_ee", "student_loan",
            "hypo_tax", "rsu_tax_cover", "net_pay", "er_social"]
OWNER = {"population": "Payroll + HR", "gross": "Payroll + HR", "tax": "Payroll provider",
         "social": "Payroll provider", "equity": "Payroll + Stock team", "arithmetic": "Payroll provider",
         "variance": "Payroll"}


def normalise(cc: str, reg: pd.DataFrame) -> pd.DataFrame:
    """Provider layout -> standard columns; text amounts such as '£1,234.56' -> numbers."""
    d = reg.rename(columns={v: k for k, v in LAYOUT[cc].items()}).copy()
    for c in ELEMENTS:
        d[c] = pd.to_numeric(d[c].astype(str).str.replace(r"[£€,\s]", "", regex=True), errors="coerce")
    d["country"] = cc
    return d


def _diagnose(cc: str, element: str, ours: pd.Series, theirs: pd.Series, inputs: pd.DataFrame) -> tuple[str, str]:
    diff = theirs[element] - ours[element]
    emp = ours["employee_id"]
    ev = set(inputs.loc[inputs.employee_id == emp, "type"])
    notes = " ".join(inputs.loc[inputs.employee_id == emp, "note"].fillna("").astype(str)).lower()
    if cc == "IE" and element in ("ee_social", "er_social") and ours["ee_social"] > 0:
        old_ee = round((ours["cash_gross"] + ours["rsu_notional"]) * 0.042, 2)
        old_er = round(ours["cash_gross"] * 0.1125, 2)
        if abs(theirs["ee_social"] - old_ee) < TOL or abs(theirs["er_social"] - old_er) < TOL:
            return "PRSI rate change from 1 Oct 2026 (4.35% / 11.40%) not applied by provider", "high"
    if element == "rsu_notional" and diff < 0:
        return "RSU vest reported by Stock team is missing from the register", "high"
    if ours["rsu_notional"] > 0 and theirs["rsu_notional"] == 0 and element in ("income_tax", "usc", "ee_social",
                                                                                 "rsu_tax_cover"):
        return "Follows from the missing RSU vest (tax on notional pay and sell-to-cover)", "info"
    if element == "cash_gross" and "leaver" in ev and diff > 0:
        return "Leaver paid beyond leaving date (full month instead of pro-rata)", "high"
    if element in ("income_tax", "usc") and "joiner" in ev and "emergency" in notes and diff < 0:
        return "Emergency basis not applied: employee has no PPSN / RPN", "high"
    if element == "income_tax" and "joiner" in ev and "m1" in notes and diff < 0:
        return "New starter without P45 must be on 1257L Month 1 basis", "high"
    if element == "student_loan" and diff < 0:
        return "Plan 2 student loan deduction missing", "medium"
    if cc == "UK" and element == "er_social" and ours["rsu_notional"] > 0 and abs(diff + ours["rsu_notional"] * 0.15) < 1:
        return "Employer Class 1 NIC not charged on RSU (readily convertible asset)", "high"
    if cc == "NL" and element == "er_social" and ours["er_social"] == 0 and diff > 0:
        return "Employer premiums charged above the annual maximum premium wage", "medium"
    if cc == "NL" and element == "er_social" and abs(diff - ours["cash_gross"] * 0.05) < 1:
        return "AWf high rate applied to an employee on a permanent contract", "medium"
    if element == "net_pay":
        return "Net pay differs as a result of the element differences above", "info"
    return "Unexplained difference: investigate with provider", "high"


def reconcile(internal: pd.DataFrame, registers: dict, inputs: pd.DataFrame, previous: pd.DataFrame) -> pd.DataFrame:
    ex = []
    add = lambda **k: ex.append(k)
    for cc, raw in registers.items():
        prov = normalise(cc, raw)
        ours = internal[internal.country == cc].set_index("employee_id")

        # population
        dups = prov[prov.duplicated("employee_id", keep="first")]
        for e in dups.employee_id:
            add(country=cc, employee_id=e, check="population", element="*", ours=None,
                provider=float(dups.loc[dups.employee_id == e, "net_pay"].iloc[0]),
                root_cause="Duplicate payment line in register", severity="high")
        prov = prov.drop_duplicates("employee_id", keep="first").set_index("employee_id")
        for e in ours.index.difference(prov.index):
            add(country=cc, employee_id=e, check="population", element="*", ours=float(ours.loc[e, "net_pay"]),
                provider=None, root_cause="Employee missing from register (joiner not set up?)", severity="high")
        for e in prov.index.difference(ours.index):
            add(country=cc, employee_id=e, check="population", element="*", ours=None,
                provider=float(prov.loc[e, "net_pay"]), root_cause="Unexpected employee in register", severity="high")

        # provider arithmetic: gross - deductions + sell-to-cover = net
        calc = (prov.cash_gross - prov.income_tax - prov.usc - prov.ee_social - prov.pension_ee
                - prov.student_loan - prov.hypo_tax + prov.rsu_tax_cover)
        for e in prov.index[(calc - prov.net_pay).abs() > TOL]:
            add(country=cc, employee_id=e, check="arithmetic", element="net_pay", ours=round(float(calc[e]), 2),
                provider=float(prov.loc[e, "net_pay"]), root_cause="Register does not add up: net pay keyed incorrectly",
                severity="high")

        # element by element
        common = ours.index.intersection(prov.index)
        for e in common:
            o = ours.loc[e].copy(); o["employee_id"] = e
            p = prov.loc[e]
            for el in ELEMENTS:
                if abs(float(p[el]) - float(o[el])) > TOL:
                    cause, sev = _diagnose(cc, el, o, p, inputs)
                    check = ("equity" if el in ("rsu_notional", "rsu_tax_cover") else "gross" if el == "cash_gross"
                             else "tax" if el in ("income_tax", "usc", "student_loan") else "social"
                             if el in ("ee_social", "er_social") else "net")
                    add(country=cc, employee_id=e, check=check, element=el, ours=float(o[el]),
                        provider=float(p[el]), root_cause=cause, severity=sev)

    out = pd.DataFrame(ex)
    if out.empty:
        return out
    out["difference"] = (out.provider.fillna(0) - out.ours.fillna(0)).round(2)
    out["owner"] = out.check.map(OWNER).fillna("Payroll provider")
    out["status"] = "open"
    return out.reset_index(drop=True)


def variance_review(internal: pd.DataFrame, previous: pd.DataFrame, inputs: pd.DataFrame, threshold: float = 0.15) -> pd.DataFrame:
    """Net pay movement vs last month above `threshold`, with the HR input that explains it."""
    m = internal.merge(previous[["employee_id", "net_pay"]], on="employee_id", how="left", suffixes=("", "_prev"))
    m["change_pct"] = (m.net_pay - m.net_pay_prev) / m.net_pay_prev
    reasons = inputs.groupby("employee_id").type.agg(lambda s: ", ".join(sorted(set(s))))
    m["explained_by"] = m.employee_id.map(reasons).fillna("")
    v = m[(m.change_pct.abs() > threshold) | m.net_pay_prev.isna()].copy()
    v["result"] = v.apply(lambda r: "new starter" if pd.isna(r.net_pay_prev) else
                          ("explained" if r.explained_by else "UNEXPLAINED - investigate"), axis=1)
    return v[["country", "employee_id", "net_pay_prev", "net_pay", "change_pct", "explained_by", "result"]]


def summarise(exceptions: pd.DataFrame) -> pd.DataFrame:
    """One line per root cause: systemic issues stand out by employee count."""
    if exceptions.empty:
        return exceptions
    return (exceptions[exceptions.severity != "info"]
            .groupby(["country", "root_cause", "severity", "owner"])
            .agg(employees=("employee_id", "nunique"), total_difference=("difference", "sum"))
            .reset_index().sort_values(["severity", "employees"], ascending=[True, False]))
