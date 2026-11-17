def round_ratio(numerator, denominator):
    quotient = numerator // denominator
    remainder = numerator % denominator
    twice = 2 * remainder
    if twice < denominator:
        return quotient
    if twice > denominator:
        return quotient + 1
    if quotient % 2 == 0:
        return quotient
    return quotient + 1
