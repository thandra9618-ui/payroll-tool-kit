# Country rules and simplifications

All rates are in `config/rules_2026/` with the official source for each table. The engines never hard-code a rate.

## Ireland (calendar year 2026)
- **Income tax:** cumulative basis; 20% up to €44,000 (single), 40% above; personal and employee credits €2,000 each. No changes in Budget 2026.
- **USC:** cumulative; 0.5% to €12,012, 2% to €28,700 (raised from €27,382), 3% to €70,044, 8% above; exempt at €13,000 or less.
- **PRSI Class A:** per period. Employee 4.2% and employer 11.25% / 9.0% until 30 Sep 2026; **4.35% and 11.40% / 9.15% from 1 Oct 2026.** Exempt at €352 a week or less, tapered credit (subclass AX) to €424, reduced employer rate at €552 or less. Weekly limits are converted with 52/12 for monthly pay.
- **Emergency basis:** no PPSN: 40% tax, no credits, 8% USC.
- **RSUs (share-settled, group shares):** Income Tax, USC and employee PRSI through payroll; no employer PRSI; Form ESA by 31 March.
- **Pension:** employee contributions relieved for income tax only.

## United Kingdom (tax year 2026-27, rest-of-UK rates)
- **PAYE:** cumulative, code 1257L (free pay £12,579 a year as in HMRC tables); 20% / 40% / 45%; taxable pay rounded down to whole pounds. New starters without a P45 on 1257L Month 1.
- **Class 1 NIC (category A), monthly:** employee 8% between £1,048 and £4,189, 2% above; employer 15% above £417.
- **Student loan Plan 2:** 9% above £29,385 a year, rounded down.
- **RSUs over listed shares:** readily convertible assets, so PAYE, employee and employer NIC apply.
- **Pension:** net pay arrangement (relief for tax, not NIC).

## Netherlands (2026, employee under AOW age)
- **Loonheffing:** 35.75% to €38,883 (of which 8.10% tax, 27.65% national insurance), 37.56% to €78,426, 49.50% above.
- **Credits applied by the employer:** general tax credit (max €3,115, phased out above €29,736) and labour tax credit (max €5,685 at €45,592, phased out at 6.51%).
- **Regular wage:** the annualised formula the white monthly table is built from. Published tables use income bands, so results can differ from the table by a few euros.
- **Special rewards (bonus, RSU, holiday allowance):** marginal method, which is how the special-rewards percentages are derived.
- **Employer premiums (capped at €79,409 a year, cumulatively):** AWf 2.74% permanent / 7.74% flexible, Aof 7.63% (large employer) plus 0.50% childcare surcharge, Zvw 6.10%, Whk 1.52% sector average as a placeholder for the employer's own rate.

## Mobility scenario
An Irish employee is seconded to the Dutch entity for 2026 under tax equalisation. Irish payroll keeps paying the salary under a Revenue PAYE exclusion order (no Income Tax or USC), and Irish PRSI continues because an A1 certificate keeps the employee in Irish social insurance. The Netherlands taxes the salary, so a Dutch shadow payroll withholds wage tax on the tax-only rates and the tax share of credits (8.10 / 35.75). Because the company pays that tax, it is grossed up until it converges. The employee bears a hypothetical Irish tax deducted through home payroll.

## Out of scope
Scottish and Welsh rates, the 30% ruling, Dutch pension schemes, benefits in kind, statutory leave pay, salary sacrifice, USC reduced rates, PRSI classes other than A, NIC categories other than A, and year-end returns (P60, jaaropgaaf, tax equalisation true-up). Treat every figure as a demonstration, not payroll advice.
