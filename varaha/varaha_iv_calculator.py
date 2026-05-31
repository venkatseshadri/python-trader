"""
Black-Scholes Implied Volatility Calculator
============================================

Calculates implied volatility from option market prices using Newton-Raphson method.

Given: Option market price (LTP), spot, strike, time to expiry, risk-free rate
Finds: IV that makes Black-Scholes theoretical price = market price

Usage:
    from varaha_iv_calculator import calculate_iv

    iv = calculate_iv(
        option_price=341.0,      # Market LTP
        spot=24190.05,           # Current spot price
        strike=24000,            # Strike price
        time_to_expiry=0.0055,   # Years (1.99 days)
        risk_free_rate=0.06,     # 6% annual
        option_type='C'          # 'C' for call, 'P' for put
    )
    print(f"IV: {iv * 100:.2f}%")  # iv as decimal (0.20 = 20%)
"""

import math
from typing import Optional


def bs_price(spot: float, strike: float, time_to_expiry: float,
             risk_free_rate: float, volatility: float, option_type: str = 'C') -> float:
    """
    Calculate Black-Scholes option price.

    Args:
        spot: Current spot price
        strike: Strike price
        time_to_expiry: Time to expiry in years
        risk_free_rate: Risk-free rate (as decimal, e.g., 0.06 for 6%)
        volatility: Volatility (as decimal, e.g., 0.25 for 25%)
        option_type: 'C' for call, 'P' for put

    Returns:
        Option price (theoretical)
    """
    if time_to_expiry <= 0 or volatility <= 0 or spot <= 0 or strike <= 0:
        return 0.0

    try:
        from scipy.stats import norm

        d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / (
            volatility * math.sqrt(time_to_expiry)
        )
        d2 = d1 - volatility * math.sqrt(time_to_expiry)

        if option_type.upper() == 'C':
            price = spot * norm.cdf(d1) - strike * math.exp(-risk_free_rate * time_to_expiry) * norm.cdf(d2)
        else:  # Put
            price = strike * math.exp(-risk_free_rate * time_to_expiry) * norm.cdf(-d2) - spot * norm.cdf(-d1)

        return max(0.0, price)
    except Exception:
        return 0.0


def bs_vega(spot: float, strike: float, time_to_expiry: float,
            risk_free_rate: float, volatility: float) -> float:
    """
    Calculate vega (sensitivity to volatility change).

    Used in Newton-Raphson to solve for IV efficiently.
    Returns vega per unit change in volatility (not per 1%).
    """
    if time_to_expiry <= 0 or volatility <= 0 or spot <= 0 or strike <= 0:
        return 0.0

    try:
        from scipy.stats import norm

        d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / (
            volatility * math.sqrt(time_to_expiry)
        )

        # Vega per unit change in volatility (not divided by 100)
        vega = spot * norm.pdf(d1) * math.sqrt(time_to_expiry)
        return vega
    except Exception:
        return 0.0


def calculate_iv(option_price: float, spot: float, strike: float,
                time_to_expiry: float, risk_free_rate: float = 0.06,
                option_type: str = 'C', initial_guess: float = 0.20,
                max_iterations: int = 100, tolerance: float = 1e-6) -> Optional[float]:
    """
    Calculate implied volatility using Newton-Raphson method.

    Args:
        option_price: Market price of the option (LTP)
        spot: Current spot price
        strike: Strike price
        time_to_expiry: Time to expiry in years
        risk_free_rate: Risk-free rate (default 0.06 = 6%)
        option_type: 'C' for call, 'P' for put
        initial_guess: Starting IV guess (default 0.20 = 20%)
        max_iterations: Maximum iterations (default 100)
        tolerance: Convergence tolerance (default 1e-6)

    Returns:
        Implied volatility as decimal (e.g., 0.25 = 25%), or None if fails

    Algorithm:
        iv_{n+1} = iv_n - (BS_price(iv_n) - market_price) / vega(iv_n)
    """

    # Input validation
    if option_price <= 0 or spot <= 0 or strike <= 0 or time_to_expiry <= 0:
        return None

    # Intrinsic value check (option price can't be less than intrinsic)
    if option_type.upper() == 'C':
        intrinsic = max(0, spot - strike)
    else:
        intrinsic = max(0, strike - spot)

    if option_price < intrinsic:
        return None

    # Start Newton-Raphson iteration
    iv = initial_guess

    for iteration in range(max_iterations):
        # Calculate current price and vega at this IV
        current_price = bs_price(spot, strike, time_to_expiry, risk_free_rate, iv, option_type)
        vega = bs_vega(spot, strike, time_to_expiry, risk_free_rate, iv)

        # Price difference
        price_diff = current_price - option_price

        # Check convergence
        if abs(price_diff) < tolerance:
            return iv

        # Avoid division by zero
        if vega < 1e-10:
            return None

        # Newton-Raphson update
        iv = iv - price_diff / vega

        # Keep IV in reasonable bounds (0.01% to 500%)
        iv = max(0.0001, min(5.0, iv))

    # If converged
    final_price = bs_price(spot, strike, time_to_expiry, risk_free_rate, iv, option_type)
    if abs(final_price - option_price) < 0.1:  # Within 0.1 rupees
        return iv

    return None


def calculate_iv_batch(options: list, spot: float, time_to_expiry: float,
                       risk_free_rate: float = 0.06) -> list:
    """
    Calculate IV for multiple options at once.

    Args:
        options: List of dicts with keys: 'price', 'strike', 'type' ('C' or 'P')
        spot: Current spot price
        time_to_expiry: Time to expiry in years
        risk_free_rate: Risk-free rate

    Returns:
        List of IV values (or None if calculation fails)
    """
    results = []
    for opt in options:
        iv = calculate_iv(
            option_price=opt['price'],
            spot=spot,
            strike=opt['strike'],
            time_to_expiry=time_to_expiry,
            risk_free_rate=risk_free_rate,
            option_type=opt.get('type', 'C')
        )
        results.append(iv)

    return results
