"""Minimal stub of the POSIX resource module for test execution on Windows."""

RLIMIT_NOFILE = 0

_LIMITS = [512, 512]


def getrlimit(_limit):
    """Return the current (soft, hard) limits."""
    return tuple(_LIMITS)


def setrlimit(_limit, limits):
    """Update the stored (soft, hard) limits."""
    _LIMITS[0], _LIMITS[1] = limits
