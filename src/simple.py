"""
Simple API for IP rotation - inspired by Carlos's autoproxy.

Usage:
    import ip_rotation
    response = ip_rotation.get('https://example.com')
    response = ip_rotation.post('https://api.example.com', json={'key': 'value'})
"""
from typing import Optional
from .session import RotatingSession
from .pool import PoolConfig

# Global session (lazy-initialized)
_session: Optional[RotatingSession] = None


def _get_session() -> RotatingSession:
    """Get or create the global rotating session."""
    global _session
    if _session is None:
        print("[ip_rotation] Initializing proxy pool (first use)...")
        config = PoolConfig(
            min_proxies=5,
            max_proxies=50,
            validation_workers=30,
        )
        _session = RotatingSession(
            pool_config=config,
            auto_initialize=True,
            auto_refresh=True,
        )
    return _session


def get(url: str, **kwargs):
    """Send a GET request through rotating proxy."""
    return _get_session().get(url, **kwargs)


def post(url: str, **kwargs):
    """Send a POST request through rotating proxy."""
    return _get_session().post(url, **kwargs)


def put(url: str, **kwargs):
    """Send a PUT request through rotating proxy."""
    return _get_session().put(url, **kwargs)


def delete(url: str, **kwargs):
    """Send a DELETE request through rotating proxy."""
    return _get_session().delete(url, **kwargs)


def patch(url: str, **kwargs):
    """Send a PATCH request through rotating proxy."""
    return _get_session().patch(url, **kwargs)


def head(url: str, **kwargs):
    """Send a HEAD request through rotating proxy."""
    return _get_session().head(url, **kwargs)


def options(url: str, **kwargs):
    """Send an OPTIONS request through rotating proxy."""
    return _get_session().options(url, **kwargs)


def request(method: str, url: str, **kwargs):
    """Send a request with custom method through rotating proxy."""
    return _get_session().request(method, url, **kwargs)


def stats() -> dict:
    """Get current proxy pool statistics."""
    return _get_session().stats()


def refresh():
    """Force refresh the proxy pool."""
    _get_session().pool._trigger_refresh()


def close():
    """Close the session and cleanup."""
    global _session
    if _session:
        _session.close()
        _session = None
