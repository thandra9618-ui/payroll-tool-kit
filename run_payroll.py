"""End-to-end December 2026 pay run: calculate, validate the provider register, correct, approve, post.

    python run_payroll.py
"""
import datetime as dt
from pathlib import Path

import pandas as pd

from payroll import controls, engine, equity, mobility, provider, reconcile, report, workforce

PERIOD = "2026-12"
OUT = Path(__file__).parent / "outputs" / PERIOD
DATA = Path(__file__).parent / "data"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DATA.mkdir(exist_ok=True)

    # 1. population, calendar, HR/benefits/stock inputs
    wf = workforce.build_workforce()
    inputs = workforce.december_inputs(wf)
    calendar = workforce.payroll_calendar()
    wf.to_csv(DATA / "employees.csv", index=False)
    inputs.to_csv(DATA / f"inputs_{PERIOD}.csv", index=False)

    # 2. independent calculation (with Jan-Nov history for the cumulative basis)
    ytd, november = engine.build_history(wf)
    internal, wf_dec = engine.run_month(wf, inputs, ytd)
    internal.to_csv(OUT / "internal_calculation.csv", index=False)

    # 3. provider draft v1 -> validate
    regs_v1 = provider.build_register(internal)
    for cc, r in regs_v1.items():
        r.to_csv(DATA / f"provider_register_{cc}_{PERIOD}_v1.csv", index=False)
    ex_v1 = reconcile.reconcile(internal, regs_v1, inputs, november)
    summary_v1 = reconcile.summarise(ex_v1)
    high_v1 = int((summary_v1.severity == "high").sum())

    # 4. provider corrects -> draft v2 -> validate again
    regs_v2 = {cc: internal[internal.country == cc][list(lay)].rename(columns=lay)
               for cc, lay in provider.LAYOUT.items()}
    ex_v2 = reconcile.reconcile(internal, regs_v2, inputs, november)
    high_v2 = 0 if ex_v2.empty else int((ex_v2.severity == "high").sum())
    ex_v1["status"] = "resolved in v2" if high_v2 == 0 else "open"

    # 5. reviews, mobility, equity
    variance = reconcile.variance_review(internal, november, inputs)
    secondee = wf[wf.assignment != ""].iloc[0]
    statement = equity.secondee_statement(secondee.annual_salary)
    shadow_dec = float(statement.iloc[-1].nl_wage_tax_paid_by_company)
    rsu = equity.rsu_register(internal)
    cost = mobility.assignment_cost_summary(secondee.annual_salary)

    # 6. approval, journal, liabilities, payments
    log = controls.approval_log(high_v1, high_v2, dt.datetime(2026, 12, 15, 9, 0))
    journal = controls.gl_journal(internal, shadow_tax_nl=shadow_dec)
    balances = controls.journal_balances(journal)
    liab = controls.liabilities(internal, shadow_tax_nl=shadow_dec)
    payments = controls.payment_totals(internal)

    # 7. outputs
    rules = pd.DataFrame([
        {"country": "IE", "source": "Revenue / gov.ie: Budget 2026 bands, USC, PRSI Class A rates, RSU manual"},
        {"country": "UK", "source": "HMRC rates and thresholds for employers 2026 to 2027; EIM11930 (RSUs)"},
        {"country": "NL", "source": "Belastingdienst 2026 tariffs and credits; premiums werknemersverzekeringen 2026"},
    ])
    report.audit_pack(OUT / f"audit_pack_{PERIOD}.xlsx", {
        "Summary v1 root causes": summary_v1, "Exceptions v1 detail": ex_v1,
        "Exceptions v2": ex_v2 if not ex_v2.empty else pd.DataFrame({"result": ["no exceptions"]}),
        "Variance review": variance, "RSU register": rsu, "Secondee statement": statement,
        "GL journal": journal, "Journal balance": balances.reset_index(), "Liabilities": liab,
        "Payment totals": payments, "Approval log": log, "Payroll calendar": calendar,
        "Calculation": internal, "Rule sources": rules,
    })
    report.dashboard(OUT / f"dashboard_{PERIOD}.html", PERIOD, internal, summary_v1, len(ex_v1),
                     high_v2, variance, liabilities_fmt(liab), rsu, balances)

    print(f"Pay run {PERIOD}: {len(internal)} employees in 3 countries")
    print(f"Provider draft v1: {len(ex_v1)} exception lines -> {len(summary_v1)} root causes "
          f"({high_v1} high severity). Draft v2: {high_v2} open. Approval: {log.iloc[-2].result}")
    print(summary_v1[["country", "root_cause", "severity", "employees"]].to_string(index=False))
    print("\nJournal balanced:", bool(balances.balanced.all()))
    print("Secondee (tax equalised):", cost)
    print(f"\nOutputs in {OUT}")


def liabilities_fmt(liab: pd.DataFrame) -> pd.DataFrame:
    return liab.assign(due_date=liab.due_date.astype(str))


if __name__ == "__main__":
    main()
