#pragma once

#include <boost/multiprecision/cpp_int.hpp>

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <limits>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>

namespace cropsim::research::derived_fruit::certified {

struct Unresolved : std::runtime_error {
    using std::runtime_error::runtime_error;
};

namespace detail {

using Int = boost::multiprecision::cpp_int;
using Ratio = boost::multiprecision::cpp_rational;
inline constexpr int precision = 544;
inline constexpr int exponent_limit = 131072;
inline constexpr int exact_bits_limit = 131072;
inline constexpr int series_limit = 256;

inline int bits(Int const& magnitude) {
    return magnitude == 0 ? 0 : static_cast<int>(boost::multiprecision::msb(magnitude)) + 1;
}

inline int floor_log_ratio(Int const& num, Int const& den) {
    int shift = bits(num) - bits(den);
    bool below = shift >= 0 ? num < (den << shift) : (num << -shift) < den;
    return shift - static_cast<int>(below);
}

struct IntegerDivision {
    Int quotient;
    Int remainder;
    Int denominator;
};

// Both operands are positive magnitudes. Boost's integer division is exact.
inline IntegerDivision divide_scaled(Int num, Int den, int shift) {
    if (shift >= 0) {
        num <<= shift;
    } else {
        den <<= -shift;
    }
    IntegerDivision result;
    boost::multiprecision::divide_qr(num, den, result.quotient, result.remainder);
    result.denominator = std::move(den);
    return result;
}

inline Int power(unsigned base, int exponent) {
    Int result(1);
    Int factor(base);
    while (exponent != 0) {
        if ((exponent & 1) != 0) {
            result *= factor;
        }
        exponent /= 2;
        if (exponent != 0) {
            factor *= factor;
        }
    }
    return result;
}

// Represents significand * 2^exponent. Bounds are rounded to precision bits,
// with a separate exponent so the relative resolution also applies below binary64.
struct Dyadic {
    Int significand = 0;
    int exponent = 0;

    Dyadic() = default;
    Dyadic(Int coefficient, int scale = 0) : significand(std::move(coefficient)), exponent(scale) {
        if (significand == 0) {
            exponent = 0;
            return;
        }
        Int magnitude = boost::multiprecision::abs(significand);
        int zeros = static_cast<int>(boost::multiprecision::lsb(magnitude));
        if (zeros != 0) {
            magnitude >>= zeros;
            significand = significand < 0 ? -magnitude : magnitude;
            exponent += zeros;
        }
        if (exponent < -exponent_limit || exponent + bits(magnitude) > exponent_limit) {
            throw Unresolved("dyadic exponent enclosure exceeds the work limit");
        }
    }

    int leading_exponent() const {
        return exponent + bits(boost::multiprecision::abs(significand)) - 1;
    }

    Dyadic scaled(int shift) const {
        return Dyadic(significand, exponent + shift);
    }

    Ratio rational() const {
        if (exponent >= 0) {
            return Ratio(Int(significand << exponent));
        }
        return Ratio(significand, Int(Int(1) << -exponent));
    }

    std::string decimal() const {
        if (exponent >= 0) {
            return Int(significand << exponent).str();
        }
        // n * 2^-k = (n * 5^k) * 10^-k, so the endpoint text is exact.
        return Int(significand * power(5, -exponent)).str() + "e" + std::to_string(exponent);
    }
};

inline Dyadic operator-(Dyadic const& value) {
    return Dyadic(-value.significand, value.exponent);
}

inline int compare(Dyadic const& lhs, Dyadic const& rhs) {
    if (lhs.exponent == rhs.exponent) {
        return lhs.significand.compare(rhs.significand);
    }
    int lsign = lhs.significand.sign();
    int rsign = rhs.significand.sign();
    if (lsign != rsign || lsign == 0) {
        return (lsign > rsign) - (lsign < rsign);
    }
    int le = lhs.leading_exponent();
    int re = rhs.leading_exponent();
    if (le != re) {
        return lsign * ((le > re) - (le < re));
    }
    if (lhs.exponent > rhs.exponent) {
        return Int(lhs.significand << (lhs.exponent - rhs.exponent)).compare(rhs.significand);
    }
    return lhs.significand.compare(Int(rhs.significand << (rhs.exponent - lhs.exponent)));
}

inline bool operator<(Dyadic const& lhs, Dyadic const& rhs) { return compare(lhs, rhs) < 0; }
inline bool operator==(Dyadic const& lhs, Dyadic const& rhs) { return compare(lhs, rhs) == 0; }

inline Dyadic exact_sum(Dyadic const& lhs, Dyadic const& rhs) {
    if (lhs.significand == 0) {
        return rhs;
    }
    if (rhs.significand == 0) {
        return lhs;
    }
    int scale = std::min(lhs.exponent, rhs.exponent);
    Int first = lhs.significand << (lhs.exponent - scale);
    Int second = rhs.significand << (rhs.exponent - scale);
    return Dyadic(first + second, scale);
}

// Truncation on a positive integer gives the lower quotient; nonzero
// discarded bits give the adjacent upper quotient. Swap directions for negatives.
inline Dyadic round(Dyadic const& value, bool upward) {
    Int magnitude = boost::multiprecision::abs(value.significand);
    int discarded = bits(magnitude) - precision;
    if (discarded <= 0) {
        return value;
    }
    bool negative = value.significand < 0;
    Int truncated = magnitude >> discarded;
    // The normalized magnitude is odd, so at least one discarded bit is set.
    if (upward != negative) {
        ++truncated;
    }
    return Dyadic(negative ? -truncated : truncated, value.exponent + discarded);
}

inline Dyadic quotient(Int const& signed_num, Int const& signed_den, int exponent, bool upward) {
    if (signed_den == 0) {
        throw Unresolved("division denominator is zero");
    }
    if (signed_num == 0) {
        return {};
    }
    bool negative = (signed_num < 0) != (signed_den < 0);
    Int num = boost::multiprecision::abs(signed_num);
    Int den = boost::multiprecision::abs(signed_den);
    int shift = precision - 1 - floor_log_ratio(num, den);
    auto division = divide_scaled(std::move(num), std::move(den), shift);
    if (division.remainder != 0 && upward != negative) {
        ++division.quotient;
    }
    return Dyadic(negative ? -division.quotient : division.quotient, exponent - shift);
}

struct Bounds {
    Dyadic lo;
    Dyadic hi;

    Bounds() = default;
    explicit Bounds(Dyadic value) : lo(value), hi(std::move(value)) {}
    Bounds(Dyadic lower, Dyadic upper) : lo(std::move(lower)), hi(std::move(upper)) {}

    Bounds scaled(int shift) const { return {lo.scaled(shift), hi.scaled(shift)}; }
    bool excludes_zero() const { return lo.significand > 0 || hi.significand < 0; }
};

inline Bounds point(int coefficient, int exponent = 0) {
    return Bounds(Dyadic(Int(coefficient), exponent));
}

inline Bounds operator-(Bounds const& value) { return {-value.hi, -value.lo}; }

inline Bounds operator+(Bounds const& lhs, Bounds const& rhs) {
    return {round(exact_sum(lhs.lo, rhs.lo), false), round(exact_sum(lhs.hi, rhs.hi), true)};
}

inline Bounds operator-(Bounds const& lhs, Bounds const& rhs) { return lhs + -rhs; }

inline Bounds operator*(Bounds const& lhs, Bounds const& rhs) {
    auto product = [](Dyadic const& a, Dyadic const& b) {
        return Dyadic(a.significand * b.significand, a.exponent + b.exponent);
    };
    if (lhs.lo.significand >= 0 && rhs.lo.significand >= 0) {
        return {round(product(lhs.lo, rhs.lo), false), round(product(lhs.hi, rhs.hi), true)};
    }
    std::array corners{product(lhs.lo, rhs.lo), product(lhs.lo, rhs.hi),
                       product(lhs.hi, rhs.lo), product(lhs.hi, rhs.hi)};
    auto [minimum, maximum] = std::minmax_element(corners.begin(), corners.end());
    return {round(*minimum, false), round(*maximum, true)};
}

inline Bounds operator/(Bounds const& lhs, Bounds const& rhs) {
    if (!rhs.excludes_zero()) {
        throw Unresolved("division denominator includes zero");
    }
    auto bound = [](Dyadic const& a, Dyadic const& b, bool up) {
        return quotient(a.significand, b.significand, a.exponent - b.exponent, up);
    };
    if (lhs.lo.significand >= 0 && rhs.lo.significand > 0) {
        return {bound(lhs.lo, rhs.hi, false), bound(lhs.hi, rhs.lo, true)};
    }
    return {
        std::min({bound(lhs.lo, rhs.lo, false), bound(lhs.lo, rhs.hi, false),
                  bound(lhs.hi, rhs.lo, false), bound(lhs.hi, rhs.hi, false)}),
        std::max({bound(lhs.lo, rhs.lo, true), bound(lhs.lo, rhs.hi, true),
                  bound(lhs.hi, rhs.lo, true), bound(lhs.hi, rhs.hi, true)})
    };
}

inline Bounds ratio_bounds(Ratio const& exact) {
    Int num = numerator(exact);
    Int den = denominator(exact);
    if (bits(boost::multiprecision::abs(num)) > exact_bits_limit || bits(den) > exact_bits_limit) {
        throw Unresolved("exact rational exceeds the work limit");
    }
    if (den == 1) {
        Dyadic integer(std::move(num));
        return {round(integer, false), round(integer, true)};
    }
    if (boost::multiprecision::lsb(den) == boost::multiprecision::msb(den)) {
        Dyadic dyadic(std::move(num), -static_cast<int>(boost::multiprecision::lsb(den)));
        return {round(dyadic, false), round(dyadic, true)};
    }
    return {quotient(num, den, 0, false), quotient(num, den, 0, true)};
}

inline double binary64(Int num, Int den, int exponent = 0) {
    static_assert(sizeof(double) == sizeof(std::uint64_t) && std::numeric_limits<double>::is_iec559 &&
                  std::numeric_limits<double>::digits == 53);
    constexpr std::uint64_t sign_bit = std::uint64_t{1} << 63;
    constexpr std::uint64_t infinity = std::uint64_t{0x7ff} << 52;
    constexpr std::uint64_t hidden_bit = std::uint64_t{1} << 52;
    std::uint64_t sign = num < 0 ? sign_bit : 0;
    if (num == 0) {
        return 0.0;
    }
    num = boost::multiprecision::abs(num);
    int leading = floor_log_ratio(num, den) + exponent;
    if (leading < -1075) {
        return std::bit_cast<double>(sign);
    }
    if (leading > 1023) {
        return std::bit_cast<double>(sign | infinity);
    }
    int unit = std::max(-1074, leading - 52);
    auto division = divide_scaled(std::move(num), std::move(den), exponent - unit);
    auto significand = division.quotient.convert_to<std::uint64_t>();
    int half = Int(division.remainder << 1).compare(division.denominator);
    if (half > 0 || (half == 0 && (significand & 1) != 0)) {
        ++significand;
    }
    if (significand == (hidden_bit << 1)) {
        significand >>= 1;
        ++unit;
    }
    if (significand < hidden_bit) {
        return std::bit_cast<double>(sign | significand);
    }
    // A carry at the largest normal maps to the IEEE infinity encoding.
    auto field = static_cast<std::uint64_t>(unit + 1075);
    return std::bit_cast<double>(sign | (field << 52) | (significand - hidden_bit));
}

inline Bounds exponential(Dyadic const& x) {
    if (x.significand == 0) {
        return point(1);
    }
    if (x < Dyadic(Int(-40000)) || Dyadic(Int(40000)) < x) {
        throw Unresolved("exponential argument exceeds the work limit");
    }
    bool negative = x.significand < 0;
    auto magnitude = negative ? -x : x;
    int halvings = std::max(0, magnitude.leading_exponent() + 4);
    auto reduced = Bounds(magnitude.scaled(-halvings));
    auto sum = point(1);
    auto term = sum;
    auto limit = Dyadic(Int(1), -precision - 8);
    for (int n = 1; n <= series_limit; ++n) {
        term = term * reduced / point(n);
        if (term.hi < limit) {
            // Every remaining term is at most 1/8 times its predecessor.
            sum = {sum.lo, (sum + Bounds(term.hi.scaled(1))).hi};
            // Reciprocal before squaring keeps negative arguments in (0,1].
            if (negative) {
                sum = point(1) / sum;
            }
            for (int i = 0; i < halvings; ++i) {
                sum = sum * sum;
            }
            return sum;
        }
        sum = sum + term;
    }
    throw Unresolved("exponential series exhausted its work limit");
}

inline Bounds logarithm_near_one(Dyadic const& x) {
    auto one = point(1);
    if (x == one.lo) {
        return point(0);
    }
    auto y = Bounds(x);
    bool negative = x < one.lo;
    auto base = (negative ? one - y : y - one) / (y + one);
    auto square = base * base;
    auto power_term = base;
    Bounds sum;
    auto limit = base.hi.scaled(-precision - 8);
    for (int n = 0; n < series_limit; ++n) {
        auto term = power_term / point(2 * n + 1);
        if (term.hi < limit) {
            // True |(x-1)/(x+1)| <= 1/3 on [1/2,2]. The tail is at most
            // (1 - 1/9)^-1 times the first omitted term, bounded by twice it.
            sum = {sum.lo, (sum + Bounds(term.hi.scaled(1))).hi};
            return (negative ? -sum : sum).scaled(1);
        }
        sum = sum + term;
        power_term = power_term * square;
    }
    throw Unresolved("logarithm series exhausted its work limit");
}

inline Bounds logarithm(Dyadic const& x) {
    if (x.significand <= 0) {
        throw Unresolved("logarithm argument is not certified positive");
    }
    if (!(x < Dyadic(Int(1), -1)) && !(Dyadic(Int(2)) < x)) {
        return logarithm_near_one(x);
    }
    int exponent = x.leading_exponent();
    static Bounds const ln_two = logarithm_near_one(Dyadic(Int(2)));
    return logarithm_near_one(x.scaled(-exponent)) + point(exponent) * ln_two;
}

inline Bounds complement(Bounds const& z, int first_denominator) {
    auto term = z / point(first_denominator);
    if (term.lo.significand == 0 && term.hi.significand == 0) {
        return term;
    }
    auto limit = term.hi.scaled(-precision - 8);
    Bounds sum;
    for (int n = first_denominator + 1; n <= first_denominator + series_limit; ++n) {
        sum = sum + term;
        term = term * (-z) / point(n);
        auto remainder = std::max(-term.lo, term.hi);
        if (remainder < limit) {
            // The terms alternate and decrease pointwise for 0 <= z <= 1/8.
            auto padding = Bounds(remainder);
            return {(sum - padding).lo, (sum + padding).hi};
        }
    }
    throw Unresolved("hydrolysis series exhausted its work limit");
}

} // namespace detail

struct HydrolysisFactors;

class Number {
public:
    Number() = default;

    static Number rational(int value) { return rational(static_cast<std::int64_t>(value)); }
    static Number rational(std::int64_t value) { return Number(detail::Ratio(value)); }
    static Number rational(double value) {
        auto encoded = std::bit_cast<std::uint64_t>(value);
        auto exponent = static_cast<int>((encoded >> 52) & 0x7ff);
        if (exponent == 0x7ff) {
            throw Unresolved("exact binary64 input is nonfinite");
        }
        constexpr std::uint64_t hidden_bit = std::uint64_t{1} << 52;
        detail::Int significand(encoded & (hidden_bit - 1));
        if (exponent != 0) {
            significand += hidden_bit;
        }
        if ((encoded >> 63) != 0) {
            significand = -significand;
        }
        int scale = exponent == 0 ? -1074 : exponent - 1075;
        return from_dyadic(detail::Dyadic(std::move(significand), scale));
    }

    static Number power_of_two(int exponent) {
        if (exponent < -detail::exponent_limit || exponent >= detail::exponent_limit) {
            throw Unresolved("power of two exponent exceeds the work limit");
        }
        return from_dyadic(detail::Dyadic(detail::Int(1), exponent));
    }

    static Number decimal(std::string_view text) {
        // The helper accepts decimal constants, including scientific notation.
        constexpr int limit = 4096;
        if (text.empty() || text.size() > static_cast<std::size_t>(limit)) {
            throw Unresolved("invalid exact decimal constant length");
        }
        bool negative = text.front() == '-';
        std::size_t i = negative || text.front() == '+' ? 1 : 0;
        detail::Int coefficient(0);
        int scale = 0;
        bool point_seen = false;
        int digits = 0;
        for (; i < text.size() && text[i] != 'e' && text[i] != 'E'; ++i) {
            char ch = text[i];
            if (ch == '.' && !point_seen) {
                point_seen = true;
                continue;
            }
            if (ch < '0' || ch > '9') {
                throw Unresolved("invalid exact decimal constant");
            }
            coefficient = coefficient * 10 + (ch - '0');
            ++digits;
            scale -= static_cast<int>(point_seen);
        }
        if (digits == 0) {
            throw Unresolved("exact decimal constant has no digits");
        }
        if (i != text.size()) {
            ++i;
            bool minus_exponent = i < text.size() && text[i] == '-';
            if (i < text.size() && (text[i] == '+' || text[i] == '-')) {
                ++i;
            }
            if (i == text.size()) {
                throw Unresolved("exact decimal exponent has no digits");
            }
            int exponent = 0;
            for (; i < text.size(); ++i) {
                char ch = text[i];
                if (ch < '0' || ch > '9' || exponent > limit) {
                    throw Unresolved("invalid exact decimal exponent");
                }
                exponent = exponent * 10 + (ch - '0');
            }
            scale += minus_exponent ? -exponent : exponent;
            if (scale < -limit || scale > limit) {
                throw Unresolved("exact decimal exponent exceeds the work limit");
            }
        }
        if (negative) {
            coefficient = -coefficient;
        }
        if (scale >= 0) {
            return Number(detail::Ratio(detail::Int(coefficient * detail::power(10, scale))));
        }
        return Number(detail::Ratio(coefficient, detail::power(10, -scale)));
    }

    bool is_exact() const { return exact_.has_value(); }
    bool exact_zero() const { return exact_ && *exact_ == 0; }
    bool certainly_nonzero() const { return bounds_.excludes_zero(); }

    std::optional<std::int64_t> exact_integer() const {
        if (!exact_ || denominator(*exact_) != 1 ||
            *exact_ < (std::numeric_limits<std::int64_t>::min)() ||
            *exact_ > (std::numeric_limits<std::int64_t>::max)()) {
            return std::nullopt;
        }
        return numerator(*exact_).convert_to<std::int64_t>();
    }

    std::optional<std::string> exact_fraction() const {
        if (!exact_) {
            return std::nullopt;
        }
        return exact_->str();
    }

    std::array<std::string, 2> enclosure() const {
        return {bounds_.lo.decimal(), bounds_.hi.decimal()};
    }

    double binary64() const {
        if (exact_) {
            return detail::binary64(numerator(*exact_), denominator(*exact_));
        }
        auto center = detail::exact_sum(bounds_.lo, bounds_.hi).scaled(-1);
        return detail::binary64(std::move(center.significand), detail::Int(1), center.exponent);
    }

    friend Number operator-(Number const& value) {
        Number result(-value.bounds_);
        if (value.exact_) {
            result.exact_ = -*value.exact_;
        }
        return result;
    }

    friend Number operator+(Number const& lhs, Number const& rhs) {
        if (lhs.exact_ && rhs.exact_) {
            return Number(detail::Ratio(*lhs.exact_ + *rhs.exact_));
        }
        return Number(lhs.bounds_ + rhs.bounds_);
    }

    friend Number operator-(Number const& lhs, Number const& rhs) {
        return &lhs == &rhs ? Number() : lhs + -rhs;
    }

    friend Number operator*(Number const& lhs, Number const& rhs) {
        if (lhs.exact_zero() || rhs.exact_zero()) {
            return Number();
        }
        if (lhs.exact_ && rhs.exact_) {
            return Number(detail::Ratio(*lhs.exact_ * *rhs.exact_));
        }
        return Number(lhs.bounds_ * rhs.bounds_);
    }

    friend Number operator/(Number const& lhs, Number const& rhs) {
        if (!rhs.certainly_nonzero()) {
            throw Unresolved("division denominator includes zero");
        }
        if (lhs.exact_zero()) {
            return Number();
        }
        if (lhs.exact_ && rhs.exact_) {
            return Number(detail::Ratio(*lhs.exact_ / *rhs.exact_));
        }
        return Number(lhs.bounds_ / rhs.bounds_);
    }

private:
    detail::Bounds bounds_;
    std::optional<detail::Ratio> exact_{detail::Ratio(0)};

    explicit Number(detail::Ratio value) : bounds_(detail::ratio_bounds(value)), exact_(std::move(value)) {}
    explicit Number(detail::Bounds bounds) : bounds_(std::move(bounds)), exact_(std::nullopt) {}
    static Number from_dyadic(detail::Dyadic const& value) { return Number(value.rational()); }

    friend int compare(Number const&, Number const&);
    friend Number exp(Number const&);
    friend Number ln(Number const&);
    friend Number one_minus_exp(Number const&);
    friend HydrolysisFactors hydrolysis_factors(Number const&);
    template<typename Evaluate>
    friend Number decreasing_root(Evaluate&&, Number const&, Number const&);
};

inline Number const ZERO;
inline Number const ONE = Number::rational(1);

inline int compare(Number const& lhs, Number const& rhs = ZERO) {
    if (&lhs == &rhs) {
        return 0;
    }
    if (lhs.exact_ && rhs.exact_) {
        return lhs.exact_->compare(*rhs.exact_);
    }
    if (lhs.bounds_.hi < rhs.bounds_.lo) {
        return -1;
    }
    if (rhs.bounds_.hi < lhs.bounds_.lo) {
        return 1;
    }
    throw Unresolved("overlapping enclosures cannot establish sign or equality");
}

inline Number exp(Number const& value) {
    if (value.exact_zero()) {
        return ONE;
    }
    auto lo = detail::exponential(value.bounds_.lo);
    auto hi = value.bounds_.lo == value.bounds_.hi ? lo : detail::exponential(value.bounds_.hi);
    return Number(detail::Bounds(std::move(lo.lo), std::move(hi.hi)));
}

inline Number ln(Number const& value) {
    if (value.exact_ && *value.exact_ == 1) {
        return ZERO;
    }
    auto lo = detail::logarithm(value.bounds_.lo);
    auto hi = value.bounds_.lo == value.bounds_.hi ? lo : detail::logarithm(value.bounds_.hi);
    return Number(detail::Bounds(std::move(lo.lo), std::move(hi.hi)));
}

struct HydrolysisFactors {
    Number exponential;
    Number phi;
    Number phi_complement;
};

inline HydrolysisFactors hydrolysis_factors(Number const& z) {
    if (z.exact_zero()) {
        return {ONE, ONE, ZERO};
    }
    if (z.bounds_.lo.significand < 0) {
        throw Unresolved("hydrolysis argument is not certified nonnegative");
    }
    auto exponential = exp(-z);
    if (!(detail::Dyadic(detail::Int(1), -3) < z.bounds_.hi)) {
        auto complement = Number(detail::complement(z.bounds_, 2));
        return {std::move(exponential), ONE - complement, complement};
    }
    auto phi = (ONE - exponential) / z;
    return {std::move(exponential), phi, ONE - phi};
}

inline Number one_minus_exp(Number const& z) {
    if (z.exact_zero()) {
        return ZERO;
    }
    if (z.bounds_.lo.significand < 0) {
        throw Unresolved("hydrolysis argument is not certified nonnegative");
    }
    if (!(detail::Dyadic(detail::Int(1), -3) < z.bounds_.hi)) {
        return Number(detail::complement(z.bounds_, 1));
    }
    return ONE - exp(-z);
}

// The caller establishes continuity and strict decrease on the interval.
// A positive lower probe and negative upper probe certify the root enclosure.
template<typename Evaluate>
Number decreasing_root(Evaluate&& evaluate, Number const& left, Number const& right) {
    using namespace detail;
    constexpr int max_bisections = 192;
    static Number const root_width = Number::decimal("1e-44");
    auto low = left.bounds_.hi;
    auto high = right.bounds_.lo;
    auto at = [&](Dyadic const& t) { return compare(evaluate(Number::from_dyadic(t))); };
    auto midpoint = [](Dyadic const& a, Dyadic const& b) {
        return round(exact_sum(a, b).scaled(-1), false);
    };
    if (!(low < high) || at(low) <= 0 || at(high) >= 0) {
        throw Unresolved("could not initialize a strict decreasing root bracket");
    }
    for (int i = 0; i < max_bisections; ++i) {
        if (!(root_width.bounds_.lo < exact_sum(high, -low))) {
            return Number(Bounds(std::move(low), std::move(high)));
        }
        auto middle = midpoint(low, high);
        if (!(low < middle) || !(middle < high)) {
            throw Unresolved("decreasing root bracket cannot be subdivided");
        }
        int sign;
        try {
            sign = at(middle);
        } catch (Unresolved const&) {
            auto low_probe = midpoint(low, middle);
            auto high_probe = midpoint(middle, high);
            if (!(low < low_probe) || !(high_probe < high) || at(low_probe) <= 0 || at(high_probe) >= 0) {
                throw Unresolved("could not tighten root bracket");
            }
            low = std::move(low_probe);
            high = std::move(high_probe);
            continue;
        }
        if (sign == 0) {
            return Number::from_dyadic(middle);
        }
        if (sign > 0) {
            low = std::move(middle);
        } else {
            high = std::move(middle);
        }
    }
    throw Unresolved("decreasing root bisection limit exhausted");
}

} // namespace cropsim::research::derived_fruit::certified
