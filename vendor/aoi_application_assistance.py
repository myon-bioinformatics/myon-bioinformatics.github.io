"""Aoi integration: apply a reviewed, versioned TOON procedure to known facts.

No submission, tax advice, person identifiers, network access or storage. The
national medical expense deduction is the first policy adapter; local procedure
variants are separate records. Money arithmetic reuses unitcalc's exact JPY
quantities; the procedure supplies the rules, not a second calculation engine.
"""
from fractions import Fraction
from urllib.parse import urlsplit

import unitcalc

SCHEMA = "application-assistance/1"
RECEIPT = "application-assistance-result/1"
_LIMIT = 10**15


def _integer(value, label, *, signed=False):
    if type(value) is not int or abs(value) > _LIMIT or (not signed and value < 0):
        raise ValueError(f"invalid {label}: bounded whole yen expected")
    return value


def _interval(value, label, *, signed=False):
    if value is None:
        return None
    if type(value) is int:
        one = _integer(value, label, signed=signed)
        return one, one
    if not isinstance(value, dict) or set(value) != {"min", "max"}:
        raise ValueError(f"invalid {label}: whole yen or explicit min/max")
    lo = _integer(value["min"], label, signed=signed)
    hi = _integer(value["max"], label, signed=signed)
    if hi < lo:
        raise ValueError(f"reversed range: {label}")
    return lo, hi


def _by_id(rows):
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get("id"), str) for r in rows):
        raise ValueError("invalid procedure table")
    result = {r["id"]: r for r in rows}
    if len(result) != len(rows):
        raise ValueError("duplicate procedure ID")
    return result


def _validate(rule):
    if (not isinstance(rule, dict) or rule.get("schema") != SCHEMA
            or rule.get("procedure") != "jp-medical-expense-deduction-ordinary"
            or rule.get("jurisdiction") != "JP" or type(rule.get("tax_year")) is not int
            or rule.get("source_state") not in ("verified", "changed", "unavailable")):
        raise ValueError("unsupported procedure definition")
    parameters = _by_id(rule.get("parameters"))
    if set(parameters) != {"threshold_cap", "income_rate", "deduction_cap"}:
        raise ValueError("invalid procedure parameters")
    for key in ("threshold_cap", "deduction_cap"):
        if parameters[key].get("unit") != "JPY":
            raise ValueError("invalid monetary parameter unit")
        _integer(parameters[key].get("value"), key)
    rate = Fraction(str(parameters["income_rate"]["value"]))
    if not 0 <= rate <= 1 or parameters["income_rate"].get("unit") != "1":
        raise ValueError("invalid income rate")
    sources = _by_id(rule.get("sources"))
    for entry in sources.values():
        url = urlsplit(entry["url"])
        if url.scheme != "https" or url.hostname != "www.nta.go.jp" or url.username is not None or url.password is not None:
            raise ValueError("unverified source hostname")
    if not sources:
        raise ValueError("missing official sources")
    return parameters, rate


def _quantity(m, reg):
    return unitcalc.Q(Fraction(m), d=reg.unit("JPY").d)


def _clip(value, low, high=None):
    # Domain rule chooses a boundary; arithmetic and dimensions are unitcalc's.
    if value.d != low.d or (high is not None and high.d != low.d):
        raise ValueError("incompatible monetary units")
    return low if value.m < low.m else high if high is not None and value.m > high.m else value


def _exact_number(value):
    return int(value) if value.denominator == 1 else str(value)


def _output(lo, hi):
    a, b = lo.m, hi.m
    return {"min": _exact_number(a), "max": _exact_number(b),
            "minimum_yen": a.numerator // a.denominator,
            "maximum_yen": -(-b.numerator // b.denominator),
            "exact_integer": a == b and a.denominator == 1}


def _finish(rule, result):
    # One procedure has no cross-candidate entropy to estimate. Its authored
    # order prioritizes decisive, easy questions before document-dependent ones.
    fields = _by_id(rule.get("inputs"))
    choices = []
    for index, path in enumerate(result["missing"]):
        field = fields.get(path.rsplit(".", 1)[-1])
        if field is None or type(field.get("ask_order")) is not int:
            raise ValueError("missing question definition")
        choices.append((field["ask_order"], index, path, field))
    result["next_question"] = None
    if choices:
        _, _, path, field = min(choices, key=lambda row: row[:2])
        result["next_question"] = {"path": path, "label": field["label"], "help": field["help"]}
    return result


def assess(rule, answers):
    """Evaluate the national source under stated facts; unknown is never zero.

    Range inputs are closed intervals of integer yen, not inferred estimates.
    One expense row groups only a matching reimbursement purpose. Confirmation
    of eligibility (payer, relation, payment year and eligible expense) belongs
    to the user/official guidance, not the amount. No personal data is accepted.
    """
    parameters, rate = _validate(rule)
    if not isinstance(answers, dict) or set(answers) - {"tax_year", "method", "total_income_yen", "expense_groups"}:
        raise ValueError("unknown answer field")
    result = {"schema": RECEIPT, "procedure": rule["procedure"], "tax_year": rule["tax_year"],
              "jurisdiction": rule["jurisdiction"], "source_state": rule["source_state"],
              "status": "needs-information", "applicability": "unknown", "missing": [], "notes": [], "worksheet": {}}
    if rule["source_state"] != "verified":
        result["status"] = "source-needs-review"
        return _finish(rule, result)
    year = answers.get("tax_year")
    method = answers.get("method")
    if year is not None and type(year) is not int:
        raise ValueError("invalid tax year")
    if method not in (None, "ordinary", "self-medication"):
        raise ValueError("invalid election")
    if (year is not None and year != rule["tax_year"]) or method == "self-medication":
        result["status"] = "unsupported"
        return _finish(rule, result)
    if year is None:
        result["missing"].append("tax_year"); result["notes"].append("conditional-on-definition-year")
    if method is None:
        result["missing"].append("method"); result["notes"].append("conditional-on-ordinary-election")
    income = _interval(answers.get("total_income_yen"), "total income", signed=True)
    if income is None: result["missing"].append("total_income_yen")
    groups = answers.get("expense_groups")
    if groups is None:
        result["missing"].append("expense_groups")
        return _finish(rule, result)
    if not isinstance(groups, list) or len(groups) > 256:
        raise ValueError("invalid expense groups")
    if not groups:
        result["missing"].append("expense_groups")
        return _finish(rule, result)
    reg = unitcalc.Reg(); reg.add_dim("JPY")
    yen = reg.unit("JPY")
    q = lambda v: _quantity(v, reg)
    zero = q(0)
    a = [zero, zero]; b = [zero, zero]; c = [zero, zero]
    incomplete = False
    for i, row in enumerate(groups):
        if not isinstance(row, dict) or set(row) - {"eligible", "paid_yen", "reimbursement_yen", "reimbursement_status"}:
            raise ValueError("invalid expense group")
        eligible = row.get("eligible")
        if eligible is not None and type(eligible) is not bool:
            raise ValueError("invalid eligibility confirmation")
        paid = _interval(row.get("paid_yen"), "paid expenses")
        reimburse = _interval(row.get("reimbursement_yen"), "reimbursement")
        status = row.get("reimbursement_status")
        if status not in (None, "confirmed", "estimated", "unknown"):
            raise ValueError("invalid reimbursement status")
        if eligible is False:
            continue
        key = f"expense_groups[{i}]"
        if eligible is None: result["missing"].append(key + ".eligible")
        if paid is None:
            result["missing"].append(key + ".paid_yen"); incomplete = True
            continue
        if status in (None, "unknown") or reimburse is None:
            # A missing reimbursement may absorb this whole purpose, not another.
            result["missing"].append(key + ".reimbursement_yen")
            reimburse = (0, paid[1]); result["notes"].append("benefit-unknown-bounded-by-purpose")
        if status == "estimated": result["notes"].append("benefit-estimated-recheck-when-final")
        plo, phi = map(q, paid); blo, bhi = map(q, reimburse)
        low_paid = plo if eligible else zero
        low_net = _clip(plo - bhi, zero) if eligible else zero
        high_net = _clip(phi - blo, zero)
        # B is capped per matching purpose; A/B ranges are not independent C bounds.
        low_b = _clip(blo, zero, plo) if eligible else zero
        high_b = _clip(bhi, zero, phi)
        for acc, lo, hi in ((a,low_paid,phi),(b,low_b,high_b),(c,low_net,high_net)):
            acc[0], acc[1] = acc[0]+lo, acc[1]+hi
    if incomplete:
        return _finish(rule, result)
    threshold_cap = q(parameters["threshold_cap"]["value"])
    deduction_cap = q(parameters["deduction_cap"]["value"])
    if income is None:
        # Threshold alone is bounded by the national rule even with no income data.
        threshold = zero, threshold_cap
        result["notes"].append("income-unknown-threshold-bounded")
    else:
        d = tuple(map(q, income))
        e = tuple(_clip(x * rate, zero) for x in d)
        threshold = tuple(_clip(x, zero, threshold_cap) for x in e)
        result["worksheet"].update(D=_output(*d), E=_output(*e))
    g = _clip(c[0] - threshold[1], zero, deduction_cap), _clip(c[1] - threshold[0], zero, deduction_cap)
    assert all(x.d == yen.d and not x.r for x in (*a,*b,*c,*threshold,*g))
    result["worksheet"].update(A=_output(*a), B=_output(*b), C=_output(*c), F=_output(*threshold), G=_output(*g))
    result["applicability"] = "positive-under-assumptions" if g[0].m > 0 else "zero-under-assumptions" if not g[1].m else "depends-on-range"
    if not result["worksheet"]["G"]["exact_integer"] and g[0].m == g[1].m:
        result["notes"].append("fractional-yen-confirm-official-rounding")
    if any(row["min"] != row["max"] for row in result["worksheet"].values()):
        result["notes"].append("explicit-input-or-output-range")
    result["notes"] = sorted(set(result["notes"]))
    result["status"] = "calculated" if not result["missing"] and not result["notes"] and result["worksheet"]["G"]["exact_integer"] else "estimate"
    return _finish(rule, result)
