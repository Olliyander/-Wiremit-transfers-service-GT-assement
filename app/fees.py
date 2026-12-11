"""Fee calculation: 3% of the amount, with a minimum fee of USD 2.00.

The colleague's version had four bugs. Here is what was wrong and how it is fixed:

    def calculate_fee(amount):
        fee = amount * 0.3        # BUG 1: 0.3 is 30%. The fee is 3%, so it must be 0.03
        if fee < 2:
            fee == 2              # BUG 2: '==' only COMPARES. '=' is needed to assign,
                                  #        so the USD 2 minimum was never applied
        return round(fee)         # BUG 3: round() gives whole dollars (and Python rounds
                                  #        .5 to the nearest EVEN number). We need cents, half-up.
    # BUG 4 (hidden): floats store 0.1 + 0.2 as 0.30000000000000004. Never use floats for money.
    #                 We use Decimal, which does exact decimal arithmetic.
"""
from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")   # 3%
MIN_FEE = Decimal("2.00")    # never charge less than USD 2.00
CENT = Decimal("0.01")       # we round to the nearest cent


def calculate_fee(amount) -> Decimal:
    """Return the fee in USD as a Decimal with 2 places, e.g. Decimal('3.00')."""
    # str() first: Decimal(66.67) would copy the float's hidden error, Decimal("66.67") is exact.
    amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("amount must be greater than zero")

    # 3% of the amount, rounded to the nearest cent (0.5 cent rounds up).
    fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)

    # Apply the minimum: whichever is bigger, the 3% fee or USD 2.00.
    return max(fee, MIN_FEE)
