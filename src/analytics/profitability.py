"""Refund-adjusted financial sensitivity (kept strictly separate from official Q06/Q07)."""

from __future__ import annotations


def compute_refund_adjusted_contribution(
    official_operating_contribution_inr: float,
    refunded_gmv_abs_inr: float,
    assumed_economic_loss_fraction: float,
) -> float:
    """Compute sensitivity: official_contribution - (loss_fraction * refunded_GMV).

    NOTE: Refund funding, goods recovery, fee reversal, and supplier reimbursement
    are NOT present in source data. Always display alongside official contribution.
    """
    if not (0.0 <= assumed_economic_loss_fraction <= 1.0):
        raise ValueError("assumed_economic_loss_fraction must be between 0.0 and 1.0")
    return round(
        official_operating_contribution_inr - (assumed_economic_loss_fraction * refunded_gmv_abs_inr),
        2,
    )
