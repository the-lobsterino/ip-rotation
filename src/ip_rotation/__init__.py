"""
IP Rotation - Self-maintaining proxy rotation for Python.

Simple API (like Carlos's autoproxy):
    import ip_rotation
    response = ip_rotation.get('https://example.com')

Session API (more control):
    from ip_rotation import RotatingSession
    session = RotatingSession()
    response = session.get('https://example.com')
"""

from .discovery import ProxyDiscovery, RawProxy, ProxyCache
from .validator import ProxyValidator, ValidatedProxy
from .pool import ProxyPool, PoolConfig
from .session import RotatingSession, create_session

# Simple API (module-level functions)
from .simple import (
    get, post, put, delete, patch, head, options, request,
    stats, refresh, close
)

from ip_rotation._version import __version__
__all__ = [
    # Classes
    "ProxyDiscovery",
    "RawProxy",
    "ProxyCache",
    "ProxyValidator", 
    "ValidatedProxy",
    "ProxyPool",
    "PoolConfig",
    "RotatingSession",
    "create_session",
    # Simple API
    "get", "post", "put", "delete", "patch", "head", "options", "request",
    "stats", "refresh", "close",
]
