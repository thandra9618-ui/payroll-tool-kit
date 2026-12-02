"""Simulates the outsourced provider's draft payroll register, in each provider's own file layout,
with realistic errors planted in it. The toolkit has to find them without being told where they are."""
import numpy as np
import pandas as pd

from .rules import r2

# provider layouts: our standard element -> the provider's column name
LAYOUT = {
    "IE": {"employee_id": "EmpNo", "cash_gross": "Gross Pay", "rsu_notional": "Notional Pay (Shares)",
           "income_tax": "PAYE", "usc": "USC", "ee_social": "PRSI EE", "pension_ee": "Pension EE",
           "student_loan": "Student Loan", "hypo_tax": "Hypo Tax", "rsu_tax_cover": "Sell To Cover",
           "net_pay": "Net Pay", "er_social": "PRSI ER"},
    "UK": {"employee_id": "Employee Ref", "cash_gross": "Total Gross", "rsu_notional": "RCA Notional Pay",
           "income_tax": "Tax", "usc": "USC", "ee_social": "Ees NIC", "pension_ee": "Pension (NPA)",
           "student_loan": "Student Loan Plan 2", "hypo_tax": "Hypo Tax", "rsu_tax_cover": "Broker Remittance",
           "net_pay": "Net Pay", "er_social": "Ers NIC"},
    "NL": {"employee_id": "Personeelsnummer", "cash_gross": "Brutoloon", "rsu_notional": "Loon in natura (RSU)",
           "income_tax": "Loonheffing", "usc": "USC", "ee_social": "Premie werknemer", "pension_ee": "Pensioen",
           "student_loan": "Studieschuld", "hypo_tax": "Hypo Tax", "rsu_tax_cover": "Sell To Cover",
           "net_pay": "Nettoloon", "er_social": "Werkgeverslasten"},
}

PLANTED = []   # filled when the register is built, kept only for the test suite (never read by reconcile)


def _first(df, cond):
    return df.index[cond][0]


def build_register(internal: pd.DataFrame, seed: int = 11) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    PLANTED.clear()
    regs = {}
    for cc, lay in LAYOUT.items():
        d = internal[internal.country == cc][list(lay)].copy().reset_index(drop=True)
        d[d.columns[1:]] = d[d.columns[1:]].astype(float)

        if cc == "IE":
            # 1 systemic: provider did not load the 1 Oct 2026 PRSI rate change
            base_ee = d.cash_gross + d.rsu_notional
            exempt = d.ee_social == 0
            d.loc[~exempt, "ee_social"] = (base_ee[~exempt] * 0.042).round(2)
            high = d.cash_gross > 552 * 52 / 12
            d.loc[high, "er_social"] = (d.cash_gross[high] * 0.1125).round(2)
            PLANTED.append(("IE", "*", "ee_social", "PRSI rate change not applied"))
            # 2 RSU vest missing from the register
            i = _first(d, d.rsu_notional > 0)
            rsu_emp = d.loc[i, "employee_id"]
            d.loc[i, ["income_tax", "usc", "rsu_tax_cover"]] = [r2(d.loc[i, "income_tax"] - d.loc[i, "rsu_notional"] * 0.4),
                                                                 r2(d.loc[i, "usc"] - d.loc[i, "rsu_notional"] * 0.08), 0.0]
            d.loc[i, "rsu_notional"] = 0.0
            PLANTED.append(("IE", rsu_emp, "rsu_notional", "RSU vest missing"))
            # 3 emergency basis not applied to the joiner with no PPSN
            i = _first(d, d.employee_id == "IE1142")
            d.loc[i, ["income_tax", "usc"]] = [r2(d.loc[i, "income_tax"] - 600.0), r2(d.loc[i, "usc"] - 190.0)]
            PLANTED.append(("IE", "IE1142", "income_tax", "emergency tax not applied"))
            # 4 leaver paid the full month
            leaver = internal[(internal.country == "IE") & (internal.status == "leaver")].employee_id.iloc[0]
            i = _first(d, d.employee_id == leaver)
            extra = r2(internal.set_index("employee_id").loc[leaver, "salary"] * 16 / 15)
            d.loc[i, ["cash_gross", "net_pay"]] = [r2(d.loc[i, "cash_gross"] + extra), r2(d.loc[i, "net_pay"] + extra * 0.5)]
            PLANTED.append(("IE", leaver, "cash_gross", "leaver paid full month"))
            # the provider's own net pay follows its (wrong) elements
            d["net_pay"] = (d.cash_gross - d.income_tax - d.usc - d.ee_social - d.pension_ee - d.student_loan
                            - d.hypo_tax + d.rsu_tax_cover).round(2)

        # rounding noise within tolerance on a few rows (must NOT be flagged)
        for i in rng.choice(len(d), 5, replace=False):
            d.loc[i, "net_pay"] = r2(d.loc[i, "net_pay"] + 0.01)

        if cc == "UK":
            # 5 student loan deduction missing
            i = _first(d, d.student_loan > 0)
            PLANTED.append(("UK", d.loc[i, "employee_id"], "student_loan", "student loan not deducted"))
            d.loc[i, "net_pay"] = r2(d.loc[i, "net_pay"] + d.loc[i, "student_loan"])
            d.loc[i, "student_loan"] = 0.0
            # 6 new starter without P45 taxed cumulatively instead of 1257L M1
            i = _first(d, d.employee_id == "UK1101")
            d.loc[i, "income_tax"] = r2(d.loc[i, "income_tax"] - 230.0)
            d.loc[i, "net_pay"] = r2(d.loc[i, "net_pay"] + 230.0)
            PLANTED.append(("UK", "UK1101", "income_tax", "wrong tax basis for new starter"))
            # 7 employer NIC not charged on the RSU
            i = _first(d, d.rsu_notional > 0)
            d.loc[i, "er_social"] = r2(d.loc[i, "er_social"] - d.loc[i, "rsu_notional"] * 0.15)
            PLANTED.append(("UK", d.loc[i, "employee_id"], "er_social", "employer NIC missing on RSU"))
            # 8 duplicate payment line
            j = d.index[(d.rsu_notional == 0) & (d.student_loan == 0)][3]
            d = pd.concat([d, d.loc[[j]]], ignore_index=True)
            PLANTED.append(("UK", d.loc[j, "employee_id"], "*", "duplicate payment"))
            # amounts arrive as text, e.g. "£1,234.56"
            for c in d.columns[1:]:
                d[c] = d[c].map(lambda v: f"£{v:,.2f}")

        if cc == "NL":
            # 9 AWf high rate used for a permanent employee
            perm = internal[(internal.country == "NL") & (internal.er_awf > 0)]
            emp = perm[perm.cash_gross < 6000].employee_id.iloc[0]
            i = _first(d, d.employee_id == emp)
            d.loc[i, "er_social"] = r2(d.loc[i, "er_social"] + d.loc[i, "cash_gross"] * 0.05)
            PLANTED.append(("NL", emp, "er_social", "AWf high rate on permanent contract"))
            # 10 maximum premium wage not applied for a high earner already over the cap
            capped = internal[(internal.country == "NL") & (internal.er_social == 0) & (internal.cash_gross > 0)]
            emp = capped.employee_id.iloc[0]
            i = _first(d, d.employee_id == emp)
            d.loc[i, "er_social"] = r2(d.loc[i, "cash_gross"] * 0.1849)
            PLANTED.append(("NL", emp, "er_social", "premium cap not applied"))
            # 11 joiner missing from the register
            d = d[d.employee_id != "NL1061"].reset_index(drop=True)
            PLANTED.append(("NL", "NL1061", "*", "joiner missing"))
            # 12 net pay keyed incorrectly (register does not add up)
            i = d.index[20]
            d.loc[i, "net_pay"] = r2(d.loc[i, "net_pay"] + 100.0)
            PLANTED.append(("NL", d.loc[i, "employee_id"], "net_pay", "register arithmetic break"))

        regs[cc] = d.rename(columns=lay)
    return regs
