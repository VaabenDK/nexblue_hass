"""Minimal stub of the fcntl module for Windows-based test runs."""

LOCK_EX = 0
LOCK_NB = 0
LOCK_UN = 0


def flock(_fd, _flags):
    """No-op flock replacement for non-POSIX platforms."""
    return None
