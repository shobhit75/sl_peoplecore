import pytest

from peoplecore.errors import Conflict, ValidationError
from peoplecore.money import add_money, format_inr, parse_inr, percent_of
from peoplecore.payroll import Adjustment, PayrollInput, calculate_payslip, snapshot_sha256
from peoplecore.workspace import Workspace


def test_parse_and_format_are_exact():
    assert parse_inr("184265.50") == 18_426_550
    assert parse_inr("0.5") == 50
    assert format_inr(18_426_550) == "₹1,84,265.50"
    assert format_inr(1_842_650_000, decimals=False) == "₹1,84,26,500"
    assert format_inr(99_999, symbol=False) == "999.99"


@pytest.mark.parametrize("bad", ["1.239", "-1", "01", "1,000", "", "abc", " 5"])
def test_parse_rejects_malformed_strings(bad):
    with pytest.raises(ValidationError):
        parse_inr(bad)


def test_parse_rejects_non_strings():
    with pytest.raises(ValidationError):
        parse_inr(12.5)  # type: ignore[arg-type]


def test_money_rejects_floats_negatives_and_bools():
    for bad in (1.5, -1, True):
        with pytest.raises(ValidationError):
            add_money(bad)  # type: ignore[arg-type]


def test_percent_of_rounds_half_up():
    assert percent_of(10_000, 1200) == 1_200
    assert percent_of(1, 5000) == 1  # 0.5 paisa rounds up
    assert percent_of(1, 4999) == 0
    assert percent_of(12_345, 1200) == 1_481  # 1481.4 -> 1481


def test_payslip_totals_are_exact():
    slip = calculate_payslip(PayrollInput("e1", parse_inr("50000"), (parse_inr("10000"),)))
    assert slip.gross == parse_inr("60000")
    assert slip.provident_fund == parse_inr("6000")
    assert slip.professional_tax == parse_inr("200")
    assert slip.net == slip.gross - slip.deductions == parse_inr("53800")


def test_professional_tax_only_above_threshold():
    slip = calculate_payslip(PayrollInput("e1", parse_inr("15000")))
    assert slip.professional_tax == 0


def test_adjustments_apply_and_deductions_cannot_exceed_gross():
    inp = PayrollInput(
        "e1",
        parse_inr("20000"),
        adjustments=(Adjustment("earning", parse_inr("1000"), "bonus"), Adjustment("deduction", parse_inr("500"), "advance")),
    )
    slip = calculate_payslip(inp)
    assert slip.gross == parse_inr("21000")
    assert slip.adjustments_deduction == parse_inr("500")
    with pytest.raises(ValidationError):
        calculate_payslip(PayrollInput("e1", parse_inr("1000"), adjustments=(Adjustment("deduction", parse_inr("5000"), "oops"),)))


def test_adjustment_requires_known_kind_and_reason():
    with pytest.raises(ValidationError):
        Adjustment("bonus", 1, "x")
    with pytest.raises(ValidationError):
        Adjustment("earning", 1, "  ")


def test_snapshot_hash_is_stable_and_order_independent():
    a = PayrollInput("e1", 100, (5,))
    b = PayrollInput("e2", 200)
    assert snapshot_sha256("P", "v1", [a, b]) == snapshot_sha256("P", "v1", [b, a])
    assert snapshot_sha256("P", "v1", [a, b]) != snapshot_sha256("P", "v2", [a, b])
    assert snapshot_sha256("P", "v1", [a, b]) != snapshot_sha256("P", "v1", [a, PayrollInput("e2", 201)])


def test_payroll_review_is_idempotent_and_detects_changed_inputs():
    ws = Workspace.seeded()
    hr = ws.actor_for("HR officer")
    first = ws.open_payroll_review(hr)
    again = ws.open_payroll_review(hr)
    assert again is first
    assert sum(1 for e in ws.audit if e.action == "Opened payroll review") == 1
    assert len(ws.outbox) == 1
    ws.payroll_adjustments["EMP-1120"] = ()
    with pytest.raises(Conflict):
        ws.open_payroll_review(hr)
