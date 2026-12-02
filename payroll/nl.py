"""Netherlands gross-to-net. Regular wage: annualised formula behind the white monthly table.
Special rewards (bonus, RSU, holiday allowance): marginal method behind the special-rewards table."""
from .rules import load, r2

R = load("NL")


def _bracket_tax(annual: float, tax_only: bool = False) -> float:
    t, lower = 0.0, 0.0
    for b in R["wage_tax"]["brackets"]:
        upper = b["up_to"] if b["up_to"] is not None else float("inf")
        rate = b["of_which_tax"] if tax_only else b["rate"]
        if annual > lower:
            t += (min(annual, upper) - lower) * rate
        lower = upper
    return t


def algemene_heffingskorting(annual: float) -> float:
    a = R["credits"]["algemene_heffingskorting"]
    return max(0.0, a["max"] - max(0.0, annual - a["phase_out_from"]) * a["phase_out_rate"])


def arbeidskorting(annual: float) -> float:
    for seg in R["credits"]["arbeidskorting"]:
        if seg["from"] <= annual < seg["to"]:
            return max(0.0, seg["base"] + seg["rate"] * (annual - seg["above"]))
    return 0.0


def annual_wage_tax(annual: float, credits: bool = True, tax_only: bool = False) -> float:
    """Annual loonheffing. tax_only=True: employee exempt from Dutch national insurance (e.g. A1 certificate)."""
    gross = _bracket_tax(annual, tax_only)
    cred = algemene_heffingskorting(annual) + arbeidskorting(annual) if credits else 0.0
    if tax_only:
        cred *= R["credits"]["tax_share_of_credits"]
    return max(0.0, gross - cred)


def employer_costs(sv_pay: float, ytd_sv: float, flex: bool = False) -> dict:
    """Employer premiums on SV wage, capped cumulatively at the annual maximumpremieloon."""
    e = R["employer_contributions"]
    base = max(0.0, min(ytd_sv + sv_pay, e["max_premium_wage"]) - min(ytd_sv, e["max_premium_wage"]))
    awf = base * (e["awf_high"] if flex else e["awf_low"])
    aof = base * (e["aof_large_employer"] + e["wko_childcare_surcharge"])
    whk = base * e["whk_sector_average"]
    zvw = base * e["zvw_employer_levy"]
    return {"awf": r2(awf), "aof": r2(aof), "whk": r2(whk), "zvw": r2(zvw), "premium_base": r2(base)}


def gross_to_net(cash: dict, rsu: float = 0.0, ytd: dict | None = None, flex_contract: bool = False,
                 apply_credits: bool = True, a1_exempt: bool = False) -> dict:
    """cash: {"salary": .., "bonus": .., "holiday_allowance": ..}; salary is the regular monthly wage."""
    ytd = ytd or {"sv": 0.0}
    regular = cash.get("salary", 0.0) + cash.get("overtime", 0.0)
    special = sum(v for k, v in cash.items() if k not in ("salary", "overtime")) + rsu
    annual_regular = cash.get("salary", 0.0) * 12        # table wage: regular monthly wage annualised

    regular_tax = annual_wage_tax(annual_regular + cash.get("overtime", 0.0) * 12,
                                  credits=apply_credits, tax_only=a1_exempt) / 12
    special_tax = 0.0
    if special:
        special_tax = (annual_wage_tax(annual_regular + special, credits=apply_credits, tax_only=a1_exempt)
                       - annual_wage_tax(annual_regular, credits=apply_credits, tax_only=a1_exempt))
    tax = r2(regular_tax + special_tax)

    cash_gross = sum(cash.values())
    if a1_exempt:                                        # insured in the home country: no Dutch premiums
        er = {"awf": 0.0, "aof": 0.0, "whk": 0.0, "zvw": 0.0, "premium_base": 0.0}
    else:
        er = employer_costs(cash_gross + rsu, ytd["sv"], flex=flex_contract)
    out = {
        "cash_gross": r2(cash_gross), "rsu_notional": r2(rsu), "taxable_pay": r2(cash_gross + rsu),
        "income_tax": tax, "usc": 0.0, "ee_social": 0.0, "pension_ee": 0.0, "student_loan": 0.0,
        "net_pay": r2(cash_gross - tax), "er_social": r2(er["awf"] + er["aof"] + er["whk"] + er["zvw"]),
        "er_detail": er,
    }
    out["ytd"] = {"sv": ytd["sv"] + cash_gross + rsu}
    return out
