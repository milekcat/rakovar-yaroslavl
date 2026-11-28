"""Pure delivery policies. Server callers must enforce ownership and transactions."""
from math import isfinite
from decimal import Decimal, ROUND_HALF_UP

ACTIVE = frozenset(("picked_up", "en_route", "arrived", "awaiting_payment"))
CHAT_ACTIVE = frozenset(("en_route", "arrived", "awaiting_payment"))

def customer_chat_allowed(state, assignment_active, customer_owns_order):
    return bool(assignment_active and customer_owns_order and state in CHAT_ACTIVE)

def handover_allowed(state, method, invoice_revision, payment_revision,
                     total_minor, verified_paid_minor, payment_status, proof_verified):
    if state not in ("arrived", "awaiting_payment") or proof_verified is not True:
        return False
    if method not in ("online_prepaid", "online_at_door", "cash", "terminal"):
        return False
    return (type(total_minor) is int and total_minor >= 0
            and type(verified_paid_minor) is int and verified_paid_minor == total_minor
            and type(invoice_revision) is int and invoice_revision > 0
            and payment_revision == invoice_revision and payment_status == "settled")

def location_valid(lat, lon, accuracy_m, captured_at, now, seq, last_seq):
    values = (lat, lon, accuracy_m, captured_at, now)
    if any(type(v) not in (int, float) or not isfinite(v) for v in values):
        return False
    return (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < accuracy_m <= 1000
            and now-300 <= captured_at <= now+10
            and type(seq) is int and type(last_seq) is int and seq > last_seq)

def courier_earnings(fixed_minor, hourly_minor, minutes, per_order_minor, orders,
                     eligible_sales_minor, commission_bps):
    """Integer kopecks, basis points; gross accrual, not payroll or tax advice."""
    values = (fixed_minor, hourly_minor, minutes, per_order_minor, orders,
              eligible_sales_minor, commission_bps)
    if any(type(v) is not int or v < 0 for v in values) or commission_bps > 10000:
        raise ValueError("invalid_compensation")
    def rounded(n, d):
        return (n*2+d)//(2*d)
    return fixed_minor + rounded(hourly_minor*minutes,60) + per_order_minor*orders + rounded(eligible_sales_minor*commission_bps,10000)
