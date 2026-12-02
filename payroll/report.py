"""Audit pack (Excel) and pay-run dashboard (self-contained HTML)."""
import html

import pandas as pd

SYMBOL = {"EUR": "€", "GBP": "£"}


def audit_pack(path, sheets: dict[str, pd.DataFrame]) -> None:
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name[:31], index=False)
            ws = xw.sheets[name[:31]]
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(60, max(10, width + 2))
            ws.freeze_panes = "A2"


def _bars(items: list[tuple[str, float, str]], unit: str = "") -> str:
    """Horizontal bar chart as inline SVG. items: (label, value, css colour var)."""
    top = max((v for _, v, _ in items), default=1) or 1
    h, rows = 26, []
    for i, (label, v, colour) in enumerate(items):
        w = max(4.0, 300 * v / top)
        y = i * h
        rows.append(f'<text x="0" y="{y + 17}" class="lbl">{html.escape(label)}</text>'
                    f'<rect x="600" y="{y + 5}" width="{w:.1f}" height="16" rx="3" fill="var({colour})"/>'
                    f'<text x="{606 + w:.1f}" y="{y + 17}" class="val">{unit}{v:,.0f}</text>')
    return f'<svg viewBox="0 0 960 {len(items) * h}" role="img" class="chart">{"".join(rows)}</svg>'


def _table(df: pd.DataFrame, money: tuple = ()) -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    body = []
    for r in df.itertuples(index=False):
        cells = []
        for c, v in zip(df.columns, r):
            if isinstance(v, float) and v != v:
                cells.append('<td class="num">–</td>')
            elif c in money and isinstance(v, (int, float)):
                cells.append(f'<td class="num">{v:,.2f}</td>')
            else:
                cls = f' class="sev-{v}"' if c == "severity" else ""
                cells.append(f"<td{cls}>{html.escape(str(v))}</td>")
        body.append(f"<tr>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def dashboard(path, period: str, internal: pd.DataFrame, summary_v1: pd.DataFrame, n_lines_v1: int,
              open_v2: int, variance: pd.DataFrame, liab: pd.DataFrame, rsu: pd.DataFrame,
              balances: pd.DataFrame) -> None:
    kpi = internal.groupby(["country", "currency"]).agg(
        headcount=("employee_id", "count"), gross=("cash_gross", "sum"), net=("net_pay", "sum"),
        er=("er_social", "sum")).reset_index()
    cards = "".join(
        f'<div class="card"><div class="cc">{r.country}</div><div class="big">{SYMBOL[r.currency]}{r.gross:,.0f}</div>'
        f'<div class="sub">cash gross · {r.headcount} employees</div>'
        f'<div class="row"><span>Net pay</span><b>{SYMBOL[r.currency]}{r.net:,.0f}</b></div>'
        f'<div class="row"><span>Employer social</span><b>{SYMBOL[r.currency]}{r.er:,.0f}</b></div></div>'
        for r in kpi.itertuples())
    by_cause = [(f"{r.country} · {r.root_cause}", r.employees, "--high" if r.severity == "high" else "--med") for r in summary_v1.itertuples()]
    status = ("APPROVED: all high-severity issues resolved in provider draft v2" if open_v2 == 0
              else f"BLOCKED: {open_v2} high-severity issues still open")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>EMEA Pay Run {period}</title>
<style>
:root{{--bg:#f6f7f9;--fg:#1d2430;--muted:#5b6675;--card:#fff;--line:#e3e6ea;--high:#c2410c;--med:#b7791f;--ok:#15803d;--accent:#1f4e79}}
@media (prefers-color-scheme:dark){{:root{{--bg:#12161c;--fg:#e8ebef;--muted:#9aa5b1;--card:#1b2129;--line:#2c343e;--high:#f97316;--med:#eab308;--ok:#22c55e;--accent:#7fb3e6}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:24px 16px 48px}}
h1{{font-size:24px;margin:0 0 4px}} h2{{font-size:17px;margin:32px 0 10px}}
.muted{{color:var(--muted)}} .status{{display:inline-block;margin:12px 0;padding:8px 12px;border-radius:6px;font-weight:600;
 background:color-mix(in srgb,var(--ok) 14%,transparent);color:var(--ok)}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px}}
.cc{{font-weight:700;color:var(--accent)}} .big{{font-size:26px;font-weight:700}} .sub{{color:var(--muted);font-size:13px;margin-bottom:8px}}
.row{{display:flex;justify-content:space-between;font-size:14px;border-top:1px solid var(--line);padding-top:4px}}
.chart{{width:100%;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px;box-sizing:border-box}}
.lbl,.val{{font-size:13px;fill:var(--fg)}}
.wrap{{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{padding:6px 10px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}}
th{{color:var(--muted);font-weight:600}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
.sev-high{{color:var(--high);font-weight:600}} .sev-medium{{color:var(--med);font-weight:600}}
</style></head><body><main>
<h1>EMEA pay run validation · {period}</h1>
<div class="muted">Ireland · United Kingdom · Netherlands. Synthetic data; independent recalculation of the provider's draft register.</div>
<div class="status">{html.escape(status)}</div>
<div class="cards">{cards}</div>
<h2>Provider draft v1: {n_lines_v1} exception lines grouped into {len(summary_v1)} root causes</h2>
{_bars(by_cause)}
<div class="wrap">{_table(summary_v1, money=("total_difference",))}</div>
<h2>Month-on-month net pay movements above 15%</h2>
<div class="wrap">{_table(variance.assign(change_pct=(variance.change_pct * 100).round(1)).rename(columns={"change_pct": "change_%"}),
                          money=("net_pay_prev", "net_pay"))}</div>
<h2>RSU vests through payroll</h2>
<div class="wrap">{_table(rsu.drop(columns=["reporting"]), money=("rsu_notional", "employee_taxes_on_rsu"))}</div>
<h2>Statutory liabilities and journal check</h2>
<div class="wrap">{_table(liab, money=("amount_due",))}</div>
<div class="wrap" style="margin-top:12px">{_table(balances.reset_index(), money=("debit", "credit"))}</div>
</main></body></html>"""
    with open(path, "w") as fh:
        fh.write(page)
