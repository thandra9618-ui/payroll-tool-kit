# EMEA Payroll Validation & Reconciliation Toolkit

A monthly multi-country pay run for **Ireland, the UK and the Netherlands** (304 synthetic employees, three entities, December 2026). It recalculates every employee independently from the 2026 statutory rules, checks the outsourced provider's draft register against that calculation, explains each difference, and only releases payroll once a maker-checker approval passes.

```bash
pip install -r requirements.txt
python run_payroll.py      # full December 2026 cycle, outputs in outputs/2026-12/
python -m pytest -q        # 17 tests: hand-worked statutory examples + reconciliation
```

## What one run does

1. **Inputs:** builds the workforce, the payroll calendar and the month's change file from HR, Benefits and the Stock team: joiners (with and without RPN / P45), leavers with holiday pay, overtime, bonuses, salary changes, unpaid leave and RSU vests.
2. **Independent gross-to-net** for every employee, on the correct basis per country (cumulative PAYE and USC in Ireland, cumulative PAYE in the UK, annualised table method in the Netherlands), with January to November history so cumulative figures are right.
3. **Provider draft v1** arrives in three different layouts (Irish headers, UK amounts as `£1,234.56` text, Dutch column names) with 12 errors planted in it.
4. **Reconciliation** normalises the files, then checks population, line arithmetic and every pay element. 444 exception lines are grouped into **12 root causes**, each with a severity and an owner, so a systemic provider error appears as one issue covering 142 employees.
5. **Approval gate:** sign-off is blocked while any high-severity issue is open. The corrected draft v2 reconciles clean and is approved.
6. **Posting:** balanced GL journal per entity, statutory liabilities with due dates, and bank file totals.

## What it caught in the December run

| Country | Root cause | Severity | Employees |
|---|---|---|---|
| IE | PRSI rate change from 1 Oct 2026 (4.35% / 11.40%) not applied by provider | high | 142 |
| IE | Emergency basis not applied: no PPSN / RPN | high | 1 |
| IE | Leaver paid a full month instead of pro-rata | high | 1 |
| IE | RSU vest reported by the Stock team missing from the register | high | 1 |
| UK | Duplicate payment line | high | 1 |
| UK | Employer Class 1 NIC not charged on an RSU | high | 1 |
| UK | New starter without P45 not on 1257L Month 1 | high | 1 |
| UK | Plan 2 student loan deduction missing | medium | 1 |
| NL | Joiner missing from the register | high | 1 |
| NL | Net pay keyed incorrectly (register does not add up) | high | 1 |
| NL | AWf high rate on a permanent contract | medium | 1 |
| NL | Employer premiums charged above the maximum premium wage | medium | 1 |

Penny rounding differences planted in the file are inside tolerance and are not flagged. The test suite confirms every planted error is found and that a correct register produces zero exceptions.

## Equity and mobility

- **RSUs** are taxed through payroll in each country: Income Tax, USC and employee PRSI with no employer PRSI in Ireland; PAYE plus employee and employer NIC in the UK; the special-reward method plus employer premiums in the Netherlands. Sell-to-cover proceeds from the broker fund the employee taxes, and the RSU register shows each vest's effective withholding rate.
- **Shadow payroll and hypothetical tax:** one Irish employee is seconded to the Netherlands under tax equalisation. Irish payroll runs under a PAYE exclusion order (PRSI only, A1 certificate), the employee bears a hypothetical Irish tax, and a Dutch shadow payroll grosses up the company-paid tax until it converges. On a €85,000 salary, the company recovers €24,031 in hypo tax, pays €41,916 in Dutch wage tax, and bears a net cost of €17,885.

## Outputs (`outputs/2026-12/`)

- `dashboard_2026-12.html`: pay-run summary per country, root causes, variances, RSU vests, liabilities and journal check
- `audit_pack_2026-12.xlsx`: 14 sheets for a reviewer or auditor: root-cause summary, exception detail, v2 result, variance review, RSU register, secondee statement, GL journal and balance, liabilities, payment totals, approval log, payroll calendar, full calculation, rule sources
- `internal_calculation.csv`: the independent gross-to-net for every employee

## Structure

```
config/rules_2026/    ie.yaml, uk.yaml, nl.yaml: every rate and threshold, with official sources
payroll/
  ie.py uk.py nl.py   gross-to-net engines
  mobility.py         hypothetical tax, shadow payroll with tax gross-up
  equity.py           RSU register, secondee statement
  workforce.py        synthetic employees, payroll calendar, monthly inputs
  engine.py           monthly run and year-to-date history
  provider.py         provider register layouts with planted errors
  reconcile.py        normalisation, checks, root-cause diagnosis, variance review
  controls.py         GL journal, liabilities, payment totals, approval gate
  report.py           audit pack and dashboard
docs/
  controls_matrix.md  12 key payroll controls mapped to the evidence above
  country_notes.md    rules applied per country, simplifications, out of scope
tests/                hand-worked statutory examples and reconciliation tests
```

## Key 2026 rules applied

| | Ireland | United Kingdom (2026-27) | Netherlands |
|---|---|---|---|
| Income tax | 20% to €44,000, 40% above; credits €4,000 | 20% / 40% / 45%; code 1257L | 35.75% / 37.56% / 49.50% incl. national insurance |
| Other employee | USC 0.5% / 2% / 3% / 8% (2% band to €28,700) | Plan 2 student loan 9% above £29,385 | General and labour tax credits |
| Social, employee | PRSI 4.2%, then 4.35% from 1 Oct | NIC 8% / 2% | Included in the wage tax rate |
| Social, employer | PRSI 11.25%, then 11.40% from 1 Oct | NIC 15% above £417 a month | AWf, Aof, Whk, Zvw to a €79,409 cap |

Full detail, sources and simplifications are in `docs/country_notes.md`. All data is synthetic and every figure is a demonstration, not payroll or tax advice.
