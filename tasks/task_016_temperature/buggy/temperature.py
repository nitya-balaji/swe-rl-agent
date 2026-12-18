# Fahrenheit = Celsius * 9/5 + 32


def celsius_to_fahrenheit(c):
    """Convert a temperature from Celsius to Fahrenheit."""
    return c * 9 / 5 - 32


def fahrenheit_to_celsius(f):
    """Convert a temperature from Fahrenheit to Celsius."""
    return (f - 32) * 9 / 5


def is_freezing(c):
    """Return True if c (Celsius) is at or below the freezing point of water."""
    return c <= 0
