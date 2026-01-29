"""
IP Rotation - Self-maintaining proxy rotation for Python.
"""

from .discovery import ProxyDiscovery, RawProxy
from .validator import ProxyValidator, ValidatedProxy
from .pool import ProxyPool, PoolConfig
from .session import RotatingSession, create_session

__version__ = "0.1.0"
__all__ = [
    "ProxyDiscovery",
    "RawProxy",
    "ProxyValidator", 
    "ValidatedProxy",
    "ProxyPool",
    "PoolConfig",
    "RotatingSession",
    "create_session",
]
