#include "../../../core/src/research/derived_fruit_certified.hpp"

#include <bit>
#include <cstdint>
#include <limits>

#include <catch2/catch_test_macros.hpp>

namespace {
using namespace cropsim::research::derived_fruit::certified;

std::uint64_t encoding(Number const& value) {
    return std::bit_cast<std::uint64_t>(value.binary64());
}

void inside(Number const& value, std::string_view lower, std::string_view upper) {
    REQUIRE(compare(Number::decimal(lower), value) < 0);
    REQUIRE(compare(value, Number::decimal(upper)) < 0);
}

TEST_CASE("derived fruit arithmetic preserves the exact request and chemical bases", "[derived_fruit][arithmetic]") {
    auto tenth = Number::decimal("0.10");
    REQUIRE(tenth.exact_fraction() == "1/10");
    REQUIRE(compare(Number::rational(0.1), tenth) == 1);
    REQUIRE(compare(tenth * Number::rational(100), Number::rational(10)) == 0);
    REQUIRE((tenth * Number::rational(100)).exact_integer() == 10);
    REQUIRE_FALSE(tenth.exact_integer());
    REQUIRE(compare(Number::decimal("0.000342297") + Number::decimal("1.8015e-5"),
                    Number::rational(2) * Number::decimal("0.000180156")) == 0);
    auto contact = ONE / (ONE + Number::power_of_two(-55));
    REQUIRE(compare(contact, ONE) == -1);
    REQUIRE(contact.binary64() == 1.0);
    REQUIRE(contact.exact_fraction() == "36028797018963968/36028797018963969");
    REQUIRE_THROWS_AS(Number::decimal("1e+"), Unresolved);
    REQUIRE_THROWS_AS(Number::rational(std::numeric_limits<double>::infinity()), Unresolved);
}

TEST_CASE("derived fruit arithmetic reports binary64 ties to even", "[derived_fruit][arithmetic]") {
    constexpr std::uint64_t one_bits = 0x3ff0000000000000;
    auto below_half = Number::power_of_two(-54);
    auto above_half = Number::power_of_two(-53);
    REQUIRE(encoding(ONE - below_half) == one_bits);
    REQUIRE(encoding(ONE - below_half * Number::rational(3)) == one_bits - 2);
    REQUIRE(encoding(ONE + above_half) == one_bits);
    REQUIRE(encoding(ONE + above_half * Number::rational(3)) == one_bits + 2);
    REQUIRE(encoding(ONE - below_half - Number::power_of_two(-108)) == one_bits - 1);
    REQUIRE(encoding(ONE + above_half + Number::power_of_two(-108)) == one_bits + 1);

    auto min_subnormal = Number::power_of_two(-1074);
    auto half_subnormal = Number::power_of_two(-1075);
    REQUIRE(encoding(min_subnormal) == 1);
    REQUIRE(encoding(half_subnormal) == 0);
    REQUIRE(encoding(half_subnormal * Number::rational(3)) == 2);
    REQUIRE(encoding(-Number::power_of_two(-1076)) == (std::uint64_t{1} << 63));
    REQUIRE(encoding(Number::power_of_two(-1022) - half_subnormal) == 0x0010000000000000);
    auto max = Number::rational((std::numeric_limits<double>::max)());
    REQUIRE(encoding(max + Number::power_of_two(969)) == 0x7fefffffffffffff);
    REQUIRE(encoding(max + Number::power_of_two(970)) == 0x7ff0000000000000);

    // Exercise both signs and all finite exponent fields across distinct significands.
    std::uint64_t state = 0xf304b5a98182ca03;
    for (std::uint64_t exponent = 0; exponent < 0x7ff; ++exponent) {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        auto pattern = (state & 0x800fffffffffffff) | (exponent << 52);
        CAPTURE(pattern);
        REQUIRE(encoding(Number::rational(std::bit_cast<double>(pattern))) == pattern);
    }
}

TEST_CASE("derived fruit exponentials and logarithms have directed bounds", "[derived_fruit][arithmetic]") {
    // Independent Decimal calculations at 176 significant digits, widened by
    // one adjacent decimal at 150 to 153 digits for comparisons with the bounds.
    inside(exp(ONE),
           "2.71828182845904523536028747135266249775724709369995957496696762772407663035354759457138217852516642742746639193200305992181741359662904357290033429526059",
           "2.71828182845904523536028747135266249775724709369995957496696762772407663035354759457138217852516642742746639193200305992181741359662904357290033429526061");
    auto two = Number::rational(2);
    auto log_two = ln(two);
    inside(log_two,
           "0.693147180559945309417232121458176568075500134360255254120680009493393621969694715605863326996418687542001481020570685733685520235758130557032670751635075",
           "0.693147180559945309417232121458176568075500134360255254120680009493393621969694715605863326996418687542001481020570685733685520235758130557032670751635077");
    inside(exp(Number::rational(-40000)) * Number::power_of_two(57708),
           "1.14739683333903478847089673024297374097971140282654131008067564382046494405020528058546089949492056863602301211909924069019326226418093427081352901361",
           "1.14739683333903478847089673024297374097971140282654131008067564382046494405020528058546089949492056863602301211909924069019326226418093427081352901363");
    inside(ln(Number::power_of_two(-1074)),
           "-744.440071921381262314107298446081634113087144302914142925610330195904749995452124560697213194153670420109590616092916477978248733204232218253088387256073",
           "-744.440071921381262314107298446081634113087144302914142925610330195904749995452124560697213194153670420109590616092916477978248733204232218253088387256071");
    REQUIRE(compare(ln(ONE - Number::power_of_two(-400))) == -1);
    REQUIRE(compare(ln(ONE + Number::power_of_two(-400))) == 1);
    REQUIRE_THROWS_AS(compare(ln(ONE - Number::power_of_two(-600)), ZERO), Unresolved);
    REQUIRE(exp(ZERO).exact_integer() == 1);
    REQUIRE(ln(ONE).exact_zero());
    REQUIRE_THROWS_AS(ln(ZERO), Unresolved);
    REQUIRE_THROWS_AS(exp(Number::rational(40001)), Unresolved);
    REQUIRE_THROWS_AS(compare(log_two, ln(two)), Unresolved);
    REQUIRE_THROWS_AS(ONE / (log_two - ln(two)), Unresolved);
    REQUIRE(compare(log_two, log_two) == 0);
}

TEST_CASE("derived fruit hydrolysis complements retain tiny positive effects", "[derived_fruit][arithmetic]") {
    auto z = Number::power_of_two(-1076);
    REQUIRE(compare(z) == 1);
    REQUIRE(z.binary64() == 0.0);
    REQUIRE(z.certainly_nonzero());
    auto factors = hydrolysis_factors(z);
    REQUIRE(compare(factors.phi_complement, z / Number::rational(4)) == 1);
    REQUIRE(compare(factors.phi_complement, z) == -1);
    REQUIRE(compare(one_minus_exp(z), z / Number::rational(2)) == 1);
    REQUIRE(compare(one_minus_exp(z), z * Number::rational(2)) == -1);
    auto eighth = Number::power_of_two(-3);
    inside(hydrolysis_factors(eighth).phi_complement,
           "0.0599752206767632229191371458324058897760385999252059341624745536648743616904698407948411786395475091625881201254542163652689997231581893855341802251748789",
           "0.0599752206767632229191371458324058897760385999252059341624745536648743616904698407948411786395475091625881201254542163652689997231581893855341802251748791");
    inside(one_minus_exp(eighth),
           "0.117503097415404597135107856770949263777995175009349258229690680791890704788691269900644852670056561354676484984318222954341375034605226326808227471853139",
           "0.117503097415404597135107856770949263777995175009349258229690680791890704788691269900644852670056561354676484984318222954341375034605226326808227471853141");
    auto remaining_water = Number::power_of_two(-1074) * Number::decimal("0.25");
    REQUIRE(compare(remaining_water, z) == 0);
    REQUIRE(remaining_water.certainly_nonzero());
    REQUIRE(encoding(remaining_water) == 0);
}

TEST_CASE("derived fruit roots retain strict brackets or proven exact equality", "[derived_fruit][arithmetic]") {
    auto two = Number::rational(2);
    auto evaluate = [&](Number const& t) { return two - exp(t); };
    auto root = decreasing_root(evaluate, ZERO, ONE);
    REQUIRE_FALSE(root.is_exact());
    auto bounds = root.enclosure();
    auto low = Number::decimal(bounds[0]);
    auto high = Number::decimal(bounds[1]);
    REQUIRE(compare(evaluate(low)) == 1);
    REQUIRE(compare(evaluate(high)) == -1);
    REQUIRE(compare(high - low, Number::decimal("1e-44")) <= 0);
    auto expected = Number::decimal("0.5");
    auto rational = decreasing_root([&](Number const& t) { return expected - t; }, ZERO, ONE);
    REQUIRE(compare(rational, expected) == 0);
    REQUIRE(rational.is_exact());
    REQUIRE_THROWS_AS(decreasing_root(evaluate, ONE, two), Unresolved);
}
} // namespace
