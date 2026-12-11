"""Deterministic payroll calculation, snapshots and run state.

The rules here are *illustrative demo rules* (12% provident fund on basic, a flat
professional tax above a threshold). They are not statutory advice.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date

from .errors import ValidationError
from .money import add_money, percent_of

RULE_VERSION = "demo-2024.09"
PF_RATE_BPS = 1200  # 12.00% of basic
PROFESSIONAL_TAX_PAISE = 20_000  # flat Rs 200 ...
PROFESSIONAL_TAX_THRESHOLD_PAISE = 1_500_000  # ... when gross exceeds Rs 15,000


@dataclass(frozen=True)
class Adjustment:
    kind: str  # "earning" | "deduction"
    amount: int
    reason: str

    def __post_init__(self) -> None:
        if self.kind not in ("earning", "deduction"):
            raise ValidationError("Adjustment kind must be 'earning' or 'deduction'")
        if not self.reason.strip():
            raise ValidationError("Adjustments require a reason")


@dataclass(frozen=True)
class PayrollInput:
    employee_id: str
    basic: int
    allowances: tuple[int, ...] = ()
    adjustments: tuple[Adjustment, ...] = ()


@dataclass(frozen=True)
class Payslip:
    employee_id: str
    basic: int
    allowances: int
    adjustments_earning: int
    gross: int
    provident_fund: int
    professional_tax: int
    adjustments_deduction: int
    deductions: int
    net: int


def calculate_payslip(inp: PayrollInput) -> Payslip:
    allowances = add_money(*inp.allowances)
    earning_adj = add_money(*[a.amount for a in inp.adjustments if a.kind == "earning"])
    deduction_adj = add_money(*[a.amount for a in inp.adjustments if a.kind == "deduction"])
    gross = add_money(inp.basic, allowances, earning_adj)
    pf = percent_of(inp.basic, PF_RATE_BPS)
    ptax = PROFESSIONAL_TAX_PAISE if gross > PROFESSIONAL_TAX_THRESHOLD_PAISE else 0
    deductions = add_money(pf, ptax, deduction_adj)
    if deductions > gross:
        raise ValidationError("Deductions cannot exceed gross earnings")
    return Payslip(
        employee_id=inp.employee_id,
        basic=inp.basic,
        allowances=allowances,
        adjustments_earning=earning_adj,
        gross=gross,
        provident_fund=pf,
        professional_tax=ptax,
        adjustments_deduction=deduction_adj,
        deductions=deductions,
        net=gross - deductions,
    )


def snapshot_sha256(period: str, rule_version: str, inputs: list[PayrollInput]) -> str:
    """Stable hash of everything that determines a run's output."""
    payload = {
        "period": period,
        "rule_version": rule_version,
        "inputs": [
            {
                "employee_id": i.employee_id,
                "basic": i.basic,
                "allowances": list(i.allowances),
                "adjustments": [[a.kind, a.amount, a.reason] for a in i.adjustments],
            }
            for i in sorted(inputs, key=lambda x: x.employee_id)
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PayrollRun:
    id: str
    period_label: str
    period_start: date
    period_end: date
    rule_version: str
    status: str  # "review" -> "approved"
    input_sha256: str
    payslips: tuple[Payslip, ...]

    @property
    def total_gross(self) -> int:
        return add_money(*[p.gross for p in self.payslips])

    @property
    def total_deductions(self) -> int:
        return add_money(*[p.deductions for p in self.payslips])

    @property
    def total_net(self) -> int:
        return add_money(*[p.net for p in self.payslips])
