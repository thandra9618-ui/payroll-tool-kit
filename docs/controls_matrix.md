# Payroll controls matrix

SOX-style key controls over the monthly multi-country pay run. Each control maps to the code or output that evidences it.

| ID | Control | Type | Frequency | Owner | Evidence in this toolkit |
|---|---|---|---|---|---|
| PR-01 | HR, Benefits and Stock inputs are complete and agreed to source before cut-off | Preventive, manual | Monthly | Payroll analyst | `data/inputs_<period>.csv`, payroll calendar sheet |
| PR-02 | Statutory rates and thresholds are reviewed at each legislative change (1 Jan, 6 Apr, 1 Oct) and signed off | Preventive, manual | On change | Payroll lead | `config/rules_2026/*.yaml` with sources; unit tests |
| PR-03 | Provider register is recalculated independently and differences above tolerance are explained | Detective, automated | Monthly | Payroll analyst | `Summary v1 root causes`, `Exceptions v1 detail` |
| PR-04 | Population check: every active employee paid once, no leavers paid after leaving, all joiners set up | Detective, automated | Monthly | Payroll analyst | Population exceptions (missing, unexpected, duplicate) |
| PR-05 | Provider register arithmetic: gross minus deductions equals net for every line | Detective, automated | Monthly | Payroll analyst | Arithmetic exceptions |
| PR-06 | Net pay movements above 15% month on month are explained by an input | Detective, automated | Monthly | Payroll analyst | `Variance review` sheet |
| PR-07 | Equity events from the Stock team (RSU vests) are in payroll, taxed, and funded by sell-to-cover | Detective, automated | Monthly | Payroll + Stock | `RSU register` sheet |
| PR-08 | Payroll cannot be approved while a high-severity exception is open (maker-checker) | Preventive, automated | Monthly | Payroll lead | `Approval log` sheet |
| PR-09 | Bank payment file total agrees to approved net pay | Detective, automated | Monthly | Treasury | `Payment totals` sheet |
| PR-10 | Payroll journal balances per entity and agrees to the register | Detective, automated | Monthly | Finance | `GL journal`, `Journal balance` sheets |
| PR-11 | Statutory liabilities are calculated, approved and paid by the due date | Preventive, manual | Monthly | Payroll lead | `Liabilities` sheet |
| PR-12 | Mobile employees: shadow payroll, hypothetical tax and A1 / PAYE exclusion documents are in place | Detective, manual | Monthly | Payroll + Mobility | `Secondee statement` sheet |
