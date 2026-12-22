from __future__ import annotations

from dataclasses import dataclass

FREE_DELIVERY_THRESHOLD_INR = 500
NEAR_DELIVERY_DISTANCE_KM = 5.0
NEAR_DELIVERY_FEE_INR = 20
FAR_DELIVERY_FEE_INR = 30
GST_RATE = 0.05


@dataclass(frozen=True, slots=True)
class PriceBreakdown:
    """Server-computed cart and order monetary breakdown in integer rupees."""

    subtotal: int
    delivery_fee: int
    taxes: int
    total_amount: int


def calculate_order_pricing(
    subtotal: int,
    *,
    distance_km: float | None = None,
) -> PriceBreakdown:
    """Calculate deterministic delivery fee, GST, and grand total from item subtotal."""
    if subtotal <= 0:
        return PriceBreakdown(subtotal=0, delivery_fee=0, taxes=0, total_amount=0)

    if subtotal >= FREE_DELIVERY_THRESHOLD_INR:
        delivery_fee = 0
    elif distance_km is not None and distance_km > NEAR_DELIVERY_DISTANCE_KM:
        delivery_fee = FAR_DELIVERY_FEE_INR
    else:
        delivery_fee = NEAR_DELIVERY_FEE_INR

    taxes = round(subtotal * GST_RATE)
    return PriceBreakdown(
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        taxes=taxes,
        total_amount=subtotal + delivery_fee + taxes,
    )
