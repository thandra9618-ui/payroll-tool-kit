"""Equity and mobility reporting: RSU vest register and the secondee's shadow payroll / hypo tax statement."""
import pandas as pd

from . import mobility
from .rules import r2

FILING = {
    "IE": "Report on payroll submission; Form ESA to Revenue by 31 March 2027",
    "UK": "PAYE/NIC via FPS; ERS annual return to HMRC by 6 July 2027",
    "NL": "Wage in loonaangifte; special-reward rate applied",
}
EMPLOYER_SOCIAL_ON_RSU = {"IE": "No employer PRSI (share-settled, group shares)",
                          "UK": "Employer Class 1 NIC 15% (readily convertible asset)",
                          "NL": "Employer premiums on SV wage up to the maximum premium wage"}


def rsu_register(internal: pd.DataFrame) -> pd.DataFrame:
    v = internal[internal.rsu_notional > 0].copy()
    v["employee_taxes_on_rsu"] = v.rsu_tax_cover
    v["effective_rate_pct"] = (100 * v.rsu_tax_cover / v.rsu_notional).round(1)
    v["employer_social_treatment"] = v.country.map(EMPLOYER_SOCIAL_ON_RSU)
    v["reporting"] = v.country.map(FILING)
    v["sell_to_cover_funded"] = v.rsu_tax_cover > 0
    return v[["country", "employee_id", "currency", "rsu_notional", "employee_taxes_on_rsu", "effective_rate_pct",
              "employer_social_treatment", "reporting", "sell_to_cover_funded"]]


def secondee_statement(annual_salary: float, months: int = 12) -> pd.DataFrame:
    """Month-by-month view for the tax-equalised IE -> NL secondee."""
    hypo = mobility.hypothetical_tax_month(annual_salary)
    shadow = mobility.shadow_payroll_month(annual_salary / 12)
    rows = []
    for m in range(1, months + 1):
        rows.append({
            "period": f"2026-{m:02d}", "home_salary_EUR": r2(annual_salary / 12),
            "hypo_income_tax": hypo["hypo_income_tax"], "hypo_usc": hypo["hypo_usc"],
            "nl_shadow_reportable_wage": shadow["reportable_wage"], "nl_wage_tax_paid_by_company": shadow["nl_wage_tax"],
            "company_net_tax_cost": r2(shadow["nl_wage_tax"] - hypo["hypo_income_tax"] - hypo["hypo_usc"]),
        })
    return pd.DataFrame(rows)
