"""
Rotating session - drop-in replacement for requests.Session with automatic proxy rotation.
"""
import requests
from typing import Optional, Any
from .pool import ProxyPool, PoolConfig
from .validator import ValidatedProxy


class RotatingSession:
    """
    A requests.Session replacement that automatically rotates through proxies.
    
    Usage:
        session = RotatingSession()
        response = session.get('https://example.com')  # Uses rotating proxy
    """
    
    def __init__(
        self,
        pool: Optional[ProxyPool] = None,
        pool_config: Optional[PoolConfig] = None,
        rotation_strategy: str = "round_robin",  # round_robin, random, best
        auto_initialize: bool = True,
        auto_refresh: bool = True,
        retry_on_fail: bool = True,
        max_retries: int = 3,
    ):
        """
        Initialize a rotating session.
        
        Args:
            pool: Pre-configured ProxyPool (creates one if not provided)
            pool_config: Configuration for the pool (if creating new)
            rotation_strategy: How to pick proxies (round_robin, random, best)
            auto_initialize: Automatically discover and validate proxies
            auto_refresh: Automatically refresh proxies in background
            retry_on_fail: Retry with different proxy on failure
            max_retries: Maximum retries per request
        """
        self.pool = pool or ProxyPool(pool_config)
        self.rotation_strategy = rotation_strategy
        self.retry_on_fail = retry_on_fail
        self.max_retries = max_retries
        self._session = requests.Session()
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        
        if auto_initialize and not self.pool._initialized:
            self.pool.initialize()
        
        if auto_refresh:
            self.pool.start_auto_refresh()
    
    def _get_proxy(self) -> Optional[ValidatedProxy]:
        """Get next proxy based on rotation strategy."""
        if self.rotation_strategy == "random":
            return self.pool.get_random()
        elif self.rotation_strategy == "best":
            return self.pool.get_best()
        else:  # round_robin
            return self.pool.get_next()
    
    def _make_request(
        self,
        method: str,
        url: str,
        **kwargs
    ) -> requests.Response:
        """Make a request with proxy rotation and retry logic."""
        last_error = None
        
        for attempt in range(self.max_retries):
            proxy = self._get_proxy()
            
            if proxy:
                kwargs["proxies"] = {
                    "http": proxy.url,
                    "https": proxy.url,
                }
            
            try:
                response = self._session.request(method, url, **kwargs)
                
                # Success! Update proxy health
                if proxy:
                    self.pool.report_success(proxy)
                
                return response
                
            except requests.RequestException as e:
                last_error = e
                
                # Report failure
                if proxy:
                    self.pool.report_failure(proxy)
                
                # Retry with different proxy?
                if not self.retry_on_fail:
                    raise
                
                # Last attempt failed
                if attempt == self.max_retries - 1:
                    raise
        
        # Should not reach here, but just in case
        raise last_error or requests.RequestException("All retries failed")
    
    def get(self, url: str, **kwargs) -> requests.Response:
        """Send a GET request."""
        return self._make_request("GET", url, **kwargs)
    
    def post(self, url: str, **kwargs) -> requests.Response:
        """Send a POST request."""
        return self._make_request("POST", url, **kwargs)
    
    def put(self, url: str, **kwargs) -> requests.Response:
        """Send a PUT request."""
        return self._make_request("PUT", url, **kwargs)
    
    def delete(self, url: str, **kwargs) -> requests.Response:
        """Send a DELETE request."""
        return self._make_request("DELETE", url, **kwargs)
    
    def patch(self, url: str, **kwargs) -> requests.Response:
        """Send a PATCH request."""
        return self._make_request("PATCH", url, **kwargs)
    
    def head(self, url: str, **kwargs) -> requests.Response:
        """Send a HEAD request."""
        return self._make_request("HEAD", url, **kwargs)
    
    def options(self, url: str, **kwargs) -> requests.Response:
        """Send an OPTIONS request."""
        return self._make_request("OPTIONS", url, **kwargs)
    
    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        """Send a request with the given method."""
        return self._make_request(method, url, **kwargs)
    
    @property
    def headers(self):
        """Access session headers."""
        return self._session.headers
    
    @property
    def cookies(self):
        """Access session cookies."""
        return self._session.cookies
    
    def close(self):
        """Close the session and stop background tasks."""
        self.pool.stop_auto_refresh()
        self._session.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
    
    def stats(self) -> dict:
        """Get session and pool statistics."""
        return {
            "pool": self.pool.stats(),
            "rotation_strategy": self.rotation_strategy,
            "retry_on_fail": self.retry_on_fail,
            "max_retries": self.max_retries,
        }


# Convenience function
def create_session(**kwargs) -> RotatingSession:
    """Create a new rotating session with sensible defaults."""
    return RotatingSession(**kwargs)


# Quick test
if __name__ == "__main__":
    print("Creating rotating session...")
    
    with RotatingSession() as session:
        print("\nSession stats:", session.stats())
        
        print("\nMaking 5 requests to httpbin.org/ip:")
        for i in range(5):
            try:
                resp = session.get("https://httpbin.org/ip", timeout=10)
                ip = resp.json().get("origin", "unknown")
                print(f"  {i+1}. IP: {ip}")
            except Exception as e:
                print(f"  {i+1}. Error: {e}")
