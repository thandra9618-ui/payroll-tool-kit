"""The reconciliation must find every planted provider error and flag nothing else."""
from payroll import engine as E
from payroll import provider as P
from payroll import reconcile as R
from payroll import workforce as W


def _run():
    wf = W.build_workforce()
    inputs = W.december_inputs(wf)
    ytd, nov = E.build_history(wf)
    dec, _ = E.run_month(wf, inputs, ytd)
    regs = P.build_register(dec)
    return dec, nov, inputs, R.reconcile(dec, regs, inputs, nov)


def test_every_planted_error_found_and_diagnosed():
    dec, nov, inputs, ex = _run()
    flagged = ex[ex.severity != "info"]
    assert not flagged.root_cause.str.startswith("Unexplained").any()
    for cc, emp, _element, _what in P.PLANTED:
        rows = flagged[flagged.country == cc]
        assert len(rows if emp == "*" else rows[rows.employee_id == emp]) > 0, (cc, emp, _what)
    assert len(R.summarise(ex)) == len(P.PLANTED)        # one root cause per planted error


def test_correct_register_is_clean():
    wf = W.build_workforce()
    inputs = W.december_inputs(wf)
    ytd, nov = E.build_history(wf)
    dec, _ = E.run_month(wf, inputs, ytd)
    regs = {cc: dec[dec.country == cc][list(lay)].rename(columns=lay) for cc, lay in P.LAYOUT.items()}
    assert R.reconcile(dec, regs, inputs, nov).empty


def test_no_negative_net_pay_and_variances_explained():
    dec, nov, inputs, _ = _run()
    assert (dec.net_pay >= 0).all()
    v = R.variance_review(dec, nov, inputs)
    assert not (v.result == "UNEXPLAINED - investigate").any()
