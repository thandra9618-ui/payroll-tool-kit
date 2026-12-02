"""Internationally mobile employees: hypothetical tax (tax equalisation) and host-country shadow payroll.

Scenario modelled: an Irish employee seconded to the Netherlands entity for 2026 under a tax
equalisation policy. The Irish payroll keeps paying the salary. A Revenue PAYE exclusion order
stops Irish Income Tax and USC; an A1 certificate keeps the employee in Irish PRSI and out of
Dutch national and employee insurance. The Netherlands taxes the salary (the cost is recharged to
the Dutch entity), so a Dutch shadow payroll reports the wage and withholds Dutch wage tax, which
the company pays. The employee bears only a hypothetical Irish tax, deducted through home payroll.
"""
from . import ie, nl
from .rules import r2


def hypothetical_tax_month(annual_base_salary: float) -> dict:
    """Monthly hypo tax: the Irish Income Tax and USC the employee would have paid at home."""
    annual = ie.annual_tax_liability(annual_base_salary)
    return {"hypo_income_tax": r2(annual["income_tax"] / 12), "hypo_usc": r2(annual["usc"] / 12),
            "annual": annual}


def shadow_payroll_month(month_salary: float, max_iter: int = 60) -> dict:
    """Dutch shadow payroll with tax gross-up.

    Because the company pays the Dutch tax, that payment is itself taxable wage. The wage is
    grossed up until the tax on (salary + company-paid tax) converges.
    """
    company_paid = 0.0
    for i in range(max_iter):
        reportable = month_salary + company_paid
        tax = nl.annual_wage_tax(reportable * 12, credits=True, tax_only=True) / 12
        if abs(tax - company_paid) < 0.005:
            break
        company_paid = tax
    return {"base_salary": r2(month_salary), "tax_gross_up": r2(company_paid),
            "reportable_wage": r2(month_salary + company_paid), "nl_wage_tax": r2(company_paid),
            "iterations": i + 1}


def assignment_cost_summary(annual_base_salary: float, months: int = 12) -> dict:
    hypo = hypothetical_tax_month(annual_base_salary)
    shadow = shadow_payroll_month(annual_base_salary / 12)
    hypo_m = hypo["hypo_income_tax"] + hypo["hypo_usc"]
    return {
        "hypo_tax_recovered_from_employee": r2(hypo_m * months),
        "actual_host_tax_paid_by_company": r2(shadow["nl_wage_tax"] * months),
        "net_tax_cost_to_company": r2((shadow["nl_wage_tax"] - hypo_m) * months),
    }
