"""
Proxy validation - tests proxies for connectivity, speed, and anonymity.
"""
import time
import requests
from typing import Optional, List, Tuple
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from .discovery import RawProxy

@dataclass
class ValidatedProxy:
    """A validated proxy with health metrics."""
    host: str
    port: int
    protocol: str
    latency_ms: float  # Response time in milliseconds
    anonymity: str  # transparent, anonymous, elite
    country: str = ""
    last_checked: float = field(default_factory=time.time)
    success_count: int = 0
    fail_count: int = 0
    
    @property
    def url(self) -> str:
        return f"{self.protocol}://{self.host}:{self.port}"
    
    @property
    def health_score(self) -> float:
        """Calculate health score (0-1) based on success rate and latency."""
        if self.success_count + self.fail_count == 0:
            return 0.5
        
        success_rate = self.success_count / (self.success_count + self.fail_count)
        # Penalize high latency (>5000ms = 0 score, <500ms = full score)
        latency_score = max(0, 1 - (self.latency_ms - 500) / 4500)
        
        return success_rate * 0.7 + latency_score * 0.3
    
    @property
    def is_stale(self) -> bool:
        """Check if proxy needs re-validation (>10 minutes old)."""
        return time.time() - self.last_checked > 600
    
    def record_success(self):
        self.success_count += 1
        self.last_checked = time.time()
    
    def record_failure(self):
        self.fail_count += 1
        self.last_checked = time.time()


class ProxyValidator:
    """Validates proxies for connectivity and anonymity."""
    
    # Test URLs
    TEST_URLS = [
        "http://httpbin.org/ip",
        "https://api.ipify.org?format=json",
    ]
    
    def __init__(self, timeout: int = 10, max_workers: int = 20):
        self.timeout = timeout
        self.max_workers = max_workers
        self._my_ip: Optional[str] = None
    
    @property
    def my_ip(self) -> str:
        """Get our real IP for anonymity checking."""
        if self._my_ip is None:
            try:
                resp = requests.get("https://api.ipify.org?format=json", timeout=10)
                self._my_ip = resp.json().get("ip", "")
            except:
                self._my_ip = ""
        return self._my_ip
    
    def validate_all(self, proxies: List[RawProxy]) -> List[ValidatedProxy]:
        """Validate a list of proxies concurrently."""
        validated = []
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self.validate_one, proxy): proxy 
                for proxy in proxies
            }
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    validated.append(result)
        
        # Sort by health score (best first)
        validated.sort(key=lambda p: p.health_score, reverse=True)
        return validated
    
    def validate_one(self, proxy: RawProxy) -> Optional[ValidatedProxy]:
        """Validate a single proxy. Returns None if invalid."""
        proxy_dict = {
            "http": proxy.url,
            "https": proxy.url,
        }
        
        # For SOCKS proxies, we need different handling
        if proxy.protocol.startswith("socks"):
            proxy_dict = {
                "http": proxy.url,
                "https": proxy.url,
            }
        
        for test_url in self.TEST_URLS:
            try:
                start = time.time()
                resp = requests.get(
                    test_url,
                    proxies=proxy_dict,
                    timeout=self.timeout,
                    headers={"User-Agent": "Mozilla/5.0"}
                )
                latency = (time.time() - start) * 1000
                
                if resp.status_code == 200:
                    # Check anonymity
                    anonymity = self._check_anonymity(resp)
                    
                    return ValidatedProxy(
                        host=proxy.host,
                        port=proxy.port,
                        protocol=proxy.protocol,
                        latency_ms=latency,
                        anonymity=anonymity,
                        success_count=1,
                    )
            except Exception:
                continue
        
        return None
    
    def _check_anonymity(self, resp: requests.Response) -> str:
        """Determine proxy anonymity level from response."""
        try:
            data = resp.json()
            proxy_ip = data.get("ip", data.get("origin", ""))
            
            if not proxy_ip:
                return "unknown"
            
            # If our real IP appears, it's transparent
            if self.my_ip and self.my_ip in str(data):
                return "transparent"
            
            # If proxy IP is different from ours, it's at least anonymous
            if proxy_ip != self.my_ip:
                # Elite proxies don't reveal they're proxies
                # (We'd need to check headers for this, simplified here)
                return "anonymous"
            
        except:
            pass
        
        return "unknown"
    
    def revalidate(self, proxy: ValidatedProxy) -> bool:
        """Re-validate an existing proxy. Returns True if still working."""
        raw = RawProxy(host=proxy.host, port=proxy.port, protocol=proxy.protocol)
        result = self.validate_one(raw)
        
        if result:
            proxy.latency_ms = result.latency_ms
            proxy.record_success()
            return True
        else:
            proxy.record_failure()
            return False


# Quick test
if __name__ == "__main__":
    from .discovery import ProxyDiscovery
    
    print("Discovering proxies...")
    discovery = ProxyDiscovery()
    raw_proxies = discovery.discover_all()
    
    print(f"\nValidating {len(raw_proxies)} proxies...")
    validator = ProxyValidator()
    valid = validator.validate_all(raw_proxies[:50])  # Test first 50
    
    print(f"\nWorking proxies: {len(valid)}")
    for p in valid[:10]:
        print(f"  {p.url} - {p.latency_ms:.0f}ms - {p.anonymity}")
