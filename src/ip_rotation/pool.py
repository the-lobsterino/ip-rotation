"""
Proxy pool - manages a collection of validated proxies with rotation.
"""
import time
import random
import threading
from typing import Optional, List
from dataclasses import dataclass
from .discovery import ProxyDiscovery
from .validator import ProxyValidator, ValidatedProxy

@dataclass
class PoolConfig:
    """Configuration for the proxy pool."""
    min_proxies: int = 10  # Minimum proxies to maintain
    max_proxies: int = 100  # Maximum proxies to keep
    max_failures: int = 3  # Remove proxy after this many consecutive failures
    refresh_interval: int = 300  # Seconds between auto-refresh checks
    stale_threshold: int = 600  # Seconds before proxy is considered stale
    validation_workers: int = 20  # Concurrent validation threads


class ProxyPool:
    """Manages a pool of validated proxies with automatic refresh."""
    
    def __init__(self, config: Optional[PoolConfig] = None):
        self.config = config or PoolConfig()
        self.proxies: List[ValidatedProxy] = []
        self._lock = threading.RLock()
        self._discovery = ProxyDiscovery()
        self._validator = ProxyValidator(max_workers=self.config.validation_workers)
        self._refresh_thread: Optional[threading.Thread] = None
        self._stop_refresh = threading.Event()
        self._current_index = 0
        self._initialized = False
    
    def initialize(self, min_working: int = 5) -> int:
        """Initialize pool by discovering and validating proxies."""
        print(f"[Pool] Initializing with minimum {min_working} working proxies...")
        
        # Discover proxies
        raw_proxies = self._discovery.discover_all()
        print(f"[Pool] Discovered {len(raw_proxies)} raw proxies")
        
        # Validate them
        valid = self._validator.validate_all(raw_proxies)
        
        with self._lock:
            self.proxies = valid[:self.config.max_proxies]
            self._initialized = True
        
        print(f"[Pool] Initialized with {len(self.proxies)} working proxies")
        return len(self.proxies)
    
    def get_next(self) -> Optional[ValidatedProxy]:
        """Get the next proxy in rotation (round-robin with health awareness)."""
        with self._lock:
            if not self.proxies:
                return None
            
            # Try to find a healthy proxy
            attempts = 0
            while attempts < len(self.proxies):
                proxy = self.proxies[self._current_index % len(self.proxies)]
                self._current_index += 1
                
                # Skip proxies with too many failures
                if proxy.fail_count >= self.config.max_failures:
                    attempts += 1
                    continue
                
                return proxy
            
            # All proxies are bad, return best one anyway
            self.proxies.sort(key=lambda p: p.health_score, reverse=True)
            return self.proxies[0] if self.proxies else None
    
    def get_random(self) -> Optional[ValidatedProxy]:
        """Get a random proxy weighted by health score."""
        with self._lock:
            if not self.proxies:
                return None
            
            # Filter out dead proxies
            alive = [p for p in self.proxies if p.fail_count < self.config.max_failures]
            if not alive:
                alive = self.proxies
            
            # Weight by health score
            weights = [p.health_score + 0.1 for p in alive]  # +0.1 to avoid zero weights
            return random.choices(alive, weights=weights, k=1)[0]
    
    def get_best(self) -> Optional[ValidatedProxy]:
        """Get the proxy with the best health score."""
        with self._lock:
            if not self.proxies:
                return None
            
            alive = [p for p in self.proxies if p.fail_count < self.config.max_failures]
            if alive:
                return max(alive, key=lambda p: p.health_score)
            return max(self.proxies, key=lambda p: p.health_score)
    
    def report_success(self, proxy: ValidatedProxy):
        """Report that a proxy request succeeded."""
        proxy.record_success()
    
    def report_failure(self, proxy: ValidatedProxy):
        """Report that a proxy request failed."""
        proxy.record_failure()
        
        # Remove if too many failures
        if proxy.fail_count >= self.config.max_failures:
            self._remove_proxy(proxy)
    
    def _remove_proxy(self, proxy: ValidatedProxy):
        """Remove a proxy from the pool."""
        with self._lock:
            if proxy in self.proxies:
                self.proxies.remove(proxy)
                print(f"[Pool] Removed dead proxy: {proxy.url}")
                
                # Trigger refresh if pool is getting low
                if len(self.proxies) < self.config.min_proxies:
                    self._trigger_refresh()
    
    def _trigger_refresh(self):
        """Trigger a background refresh of the proxy pool."""
        def refresh():
            print("[Pool] Refreshing proxy pool...")
            raw_proxies = self._discovery.discover_all()
            
            # Only validate enough to top up the pool
            needed = self.config.max_proxies - len(self.proxies)
            if needed > 0:
                # Shuffle to get variety
                random.shuffle(raw_proxies)
                valid = self._validator.validate_all(raw_proxies[:needed * 3])
                
                with self._lock:
                    # Add new proxies, avoiding duplicates
                    existing_urls = {p.url for p in self.proxies}
                    for proxy in valid:
                        if proxy.url not in existing_urls and len(self.proxies) < self.config.max_proxies:
                            self.proxies.append(proxy)
                            existing_urls.add(proxy.url)
                
                print(f"[Pool] Refresh complete. Pool size: {len(self.proxies)}")
        
        thread = threading.Thread(target=refresh, daemon=True)
        thread.start()
    
    def start_auto_refresh(self):
        """Start background thread for automatic pool maintenance."""
        if self._refresh_thread and self._refresh_thread.is_alive():
            return
        
        self._stop_refresh.clear()
        
        def refresh_loop():
            while not self._stop_refresh.wait(self.config.refresh_interval):
                # Remove stale/dead proxies
                with self._lock:
                    self.proxies = [
                        p for p in self.proxies 
                        if p.fail_count < self.config.max_failures
                    ]
                
                # Top up if needed
                if len(self.proxies) < self.config.min_proxies:
                    self._trigger_refresh()
        
        self._refresh_thread = threading.Thread(target=refresh_loop, daemon=True)
        self._refresh_thread.start()
        print("[Pool] Auto-refresh started")
    
    def stop_auto_refresh(self):
        """Stop the auto-refresh background thread."""
        self._stop_refresh.set()
        if self._refresh_thread:
            self._refresh_thread.join(timeout=5)
        print("[Pool] Auto-refresh stopped")
    
    @property
    def size(self) -> int:
        """Current number of proxies in pool."""
        with self._lock:
            return len(self.proxies)
    
    @property
    def healthy_count(self) -> int:
        """Number of healthy proxies (below failure threshold)."""
        with self._lock:
            return len([p for p in self.proxies if p.fail_count < self.config.max_failures])
    
    def stats(self) -> dict:
        """Get pool statistics."""
        with self._lock:
            if not self.proxies:
                return {"size": 0, "healthy": 0}
            
            latencies = [p.latency_ms for p in self.proxies]
            return {
                "size": len(self.proxies),
                "healthy": self.healthy_count,
                "avg_latency_ms": sum(latencies) / len(latencies),
                "min_latency_ms": min(latencies),
                "max_latency_ms": max(latencies),
            }


# Quick test
if __name__ == "__main__":
    pool = ProxyPool()
    pool.initialize(min_working=5)
    
    print("\nPool stats:", pool.stats())
    
    print("\nTesting rotation:")
    for i in range(5):
        proxy = pool.get_next()
        if proxy:
            print(f"  {i+1}. {proxy.url} (health: {proxy.health_score:.2f})")
