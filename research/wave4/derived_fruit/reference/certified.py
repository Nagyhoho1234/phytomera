"""Exact rationals and directed Decimal enclosures for branch decisions."""

from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN
from fractions import Fraction

PRECISION = 160
MAX_BISECTIONS = 192
ROOT_WIDTH = Decimal("1e-44")
DOWN = Context(prec=PRECISION, rounding=ROUND_FLOOR)
UP = Context(prec=PRECISION, rounding=ROUND_CEILING)
NEAREST = Context(prec=PRECISION, rounding=ROUND_HALF_EVEN)


class Unresolved(ArithmeticError):
    """Bounds do not certify a required sign, root or ordering."""


@dataclass(frozen=True)
class Number:
    lo: Decimal
    hi: Decimal
    exact: Fraction | None = None

    @classmethod
    def rational(cls, source):
        ratio = Fraction(source)
        numerator, denominator = Decimal(ratio.numerator), Decimal(ratio.denominator)
        return cls(DOWN.divide(numerator, denominator), UP.divide(numerator, denominator), ratio)

    def __add__(self, value):
        other = as_number(value)
        if self.exact is not None and other.exact is not None:
            return self.rational(self.exact + other.exact)
        return Number(DOWN.add(self.lo, other.lo), UP.add(self.hi, other.hi))

    __radd__ = __add__

    def __neg__(self):
        exact = None if self.exact is None else -self.exact
        return Number(self.hi.copy_negate(), self.lo.copy_negate(), exact)

    def __sub__(self, value):
        if self is value:
            return ZERO
        return self + -as_number(value)

    def __rsub__(self, value):
        return as_number(value) - self

    def __mul__(self, value):
        other = as_number(value)
        if self.exact == 0 or other.exact == 0:
            return ZERO
        if self.exact is not None and other.exact is not None:
            return self.rational(self.exact * other.exact)
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Number(min(DOWN.multiply(a, b) for a, b in pairs), max(UP.multiply(a, b) for a, b in pairs))

    __rmul__ = __mul__

    def __truediv__(self, value):
        other = as_number(value)
        if other.lo <= 0 <= other.hi:
            raise Unresolved("division denominator includes zero")
        if self.exact == 0:
            return ZERO
        if self.exact is not None and other.exact is not None:
            return self.rational(self.exact / other.exact)
        pairs = [(a, b) for a in (self.lo, self.hi) for b in (other.lo, other.hi)]
        return Number(min(DOWN.divide(a, b) for a, b in pairs), max(UP.divide(a, b) for a, b in pairs))

    def __rtruediv__(self, value):
        return as_number(value) / self

    @property
    def center(self):
        return NEAREST.divide(NEAREST.add(self.lo, self.hi), Decimal(2))

    def __float__(self):
        return float(self.exact) if self.exact is not None else float(self.center)


def as_number(value):
    return value if isinstance(value, Number) else Number.rational(value)


ZERO = Number.rational(0)
ONE = Number.rational(1)


def compare(left, right=ZERO):
    left, right = as_number(left), as_number(right)
    if left is right:
        return 0
    if left.exact is not None and right.exact is not None:
        return (left.exact > right.exact) - (left.exact < right.exact)
    if left.hi < right.lo:
        return -1
    if left.lo > right.hi:
        return 1
    raise Unresolved("overlapping enclosures cannot establish sign or equality")


def exp(value):
    if value.exact == 0:
        return ONE
    # Decimal exp and ln round to nearest. The next lattice values enclose
    # the exact endpoint results, then monotonicity encloses the input interval.
    return Number(
        NEAREST.next_minus(NEAREST.exp(value.lo)), NEAREST.next_plus(NEAREST.exp(value.hi)),
    )


def ln(value):
    if value.exact == 1:
        return ZERO
    if value.lo <= 0:
        raise Unresolved("logarithm argument is not certified positive")
    return Number(
        NEAREST.next_minus(NEAREST.ln(value.lo)), NEAREST.next_plus(NEAREST.ln(value.hi)),
    )


def _series_complement(z, first_denominator):
    """Enclose 1-exp(-z) (denominator 1) or 1-phi(z) (denominator 2)."""
    term = z / first_denominator
    total = ZERO
    for denominator in range(first_denominator + 1, first_denominator + PRECISION + 1):
        total += term
        term *= -z / denominator
        remainder = max(term.lo.copy_abs(), term.hi.copy_abs())
        if remainder < Decimal("1e-145"):
            return Number(DOWN.subtract(total.lo, remainder), UP.add(total.hi, remainder))
    raise Unresolved("hydrolysis series did not meet its enclosure bound")


def hydrolysis_factors(z):
    """Return exp(-z), phi(z), and the cancellation-safe complement of phi."""
    if z.exact == 0:
        return ONE, ONE, ZERO
    exponential = exp(-z)
    if z.hi <= Decimal("0.125"):
        complement = _series_complement(z, 2)
        return exponential, ONE - complement, complement
    phi = (ONE - exponential) / z
    return exponential, phi, ONE - phi


def one_minus_exp(z):
    if z.exact == 0:
        return ZERO
    if z.hi <= Decimal("0.125"):
        return _series_complement(z, 1)
    return ONE - exp(-z)


def decreasing_root(evaluate, left: Number, right: Number) -> Number:
    """Bracket the first crossing on a strictly decreasing interval."""
    low, high = left.hi, right.lo
    if not low < high or compare(evaluate(as_number(low))) <= 0 or compare(evaluate(as_number(high))) >= 0:
        raise Unresolved("could not initialize a strict decreasing root bracket")
    for _ in range(MAX_BISECTIONS):
        if UP.subtract(high, low) <= ROOT_WIDTH:
            return Number(low, high)
        middle = NEAREST.divide(NEAREST.add(low, high), Decimal(2))
        value = evaluate(as_number(middle))
        try:
            sign = compare(value)
        except Unresolved:
            # A midpoint enclosing zero does not establish that it is the root.
            # Two additional interior points can still improve the strict bracket.
            low_probe = NEAREST.divide(NEAREST.add(low, middle), Decimal(2))
            high_probe = NEAREST.divide(NEAREST.add(middle, high), Decimal(2))
            if compare(evaluate(as_number(low_probe))) <= 0 or compare(evaluate(as_number(high_probe))) >= 0:
                raise Unresolved("could not tighten root bracket")
            low, high = low_probe, high_probe
            continue
        if sign == 0:
            return as_number(middle)
        if sign > 0:
            low = middle
        else:
            high = middle
    raise Unresolved("decreasing root bisection limit exhausted")
