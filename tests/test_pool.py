"""
Tests for proxy pool module.
"""
import pytest
from ip_rotation import ProxyPool, PoolConfig, ValidatedProxy


class TestPoolConfig:
    """Tests for PoolConfig dataclass."""
    
    def test_default_config(self):
        """Should have sensible defaults."""
        config = PoolConfig()
        assert config.min_proxies == 10
        assert config.max_proxies == 100
        assert config.max_failures == 3
    
    def test_custom_config(self):
        """Should accept custom values."""
        config = PoolConfig(
            min_proxies=5,
            max_proxies=50,
            max_failures=5
        )
        assert config.min_proxies == 5
        assert config.max_proxies == 50
        assert config.max_failures == 5


class TestProxyPool:
    """Tests for ProxyPool class."""
    
    @pytest.fixture
    def mock_proxy(self):
        """Create a mock validated proxy."""
        return ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
    
    @pytest.fixture
    def pool_with_proxies(self, mock_proxy):
        """Create a pool with pre-loaded proxies."""
        config = PoolConfig(min_proxies=1, max_proxies=10)
        pool = ProxyPool(config)
        pool._initialized = True
        pool.proxies = [
            ValidatedProxy(host="1.2.3.4", port=8080, protocol="http", latency_ms=100.0, anonymity="anonymous"),
            ValidatedProxy(host="5.6.7.8", port=8080, protocol="http", latency_ms=200.0, anonymity="anonymous"),
            ValidatedProxy(host="9.10.11.12", port=8080, protocol="http", latency_ms=300.0, anonymity="anonymous"),
        ]
        return pool
    
    def test_initialize_empty_pool(self):
        """Empty pool should have size 0."""
        pool = ProxyPool()
        assert pool.size == 0
    
    def test_get_next_empty_pool(self):
        """get_next on empty pool should return None."""
        pool = ProxyPool()
        assert pool.get_next() is None
    
    def test_get_next_rotation(self, pool_with_proxies):
        """get_next should rotate through proxies."""
        pool = pool_with_proxies
        
        ips_seen = set()
        for _ in range(6):  # 2 full rotations
            proxy = pool.get_next()
            ips_seen.add(proxy.host)
        
        assert len(ips_seen) == 3  # All 3 proxies were used
    
    def test_get_random_returns_proxy(self, pool_with_proxies):
        """get_random should return a proxy."""
        pool = pool_with_proxies
        proxy = pool.get_random()
        
        assert proxy is not None
        assert proxy in pool.proxies
    
    def test_get_best_returns_healthiest(self, pool_with_proxies):
        """get_best should return proxy with best health score."""
        pool = pool_with_proxies
        
        # Boost one proxy's health
        pool.proxies[1].success_count = 10
        
        best = pool.get_best()
        assert best == pool.proxies[1]
    
    def test_report_success_updates_proxy(self, pool_with_proxies):
        """report_success should update proxy health."""
        pool = pool_with_proxies
        proxy = pool.proxies[0]
        initial_count = proxy.success_count
        
        pool.report_success(proxy)
        
        assert proxy.success_count == initial_count + 1
    
    def test_report_failure_updates_proxy(self, pool_with_proxies):
        """report_failure should update proxy health."""
        pool = pool_with_proxies
        proxy = pool.proxies[0]
        
        pool.report_failure(proxy)
        
        assert proxy.fail_count == 1
    
    def test_proxy_removed_after_max_failures(self, pool_with_proxies):
        """Proxy should be removed after max_failures."""
        pool = pool_with_proxies
        pool.config.max_failures = 2
        proxy = pool.proxies[0]
        initial_size = pool.size
        
        pool.report_failure(proxy)
        pool.report_failure(proxy)
        
        assert pool.size == initial_size - 1
        assert proxy not in pool.proxies
    
    def test_stats_returns_dict(self, pool_with_proxies):
        """stats should return pool statistics."""
        pool = pool_with_proxies
        stats = pool.stats()
        
        assert "size" in stats
        assert "healthy" in stats
        assert "avg_latency_ms" in stats
        assert stats["size"] == 3
    
    def test_healthy_count(self, pool_with_proxies):
        """healthy_count should return non-failed proxies."""
        pool = pool_with_proxies
        pool.config.max_failures = 2
        
        assert pool.healthy_count == 3
        
        # Fail one proxy
        pool.proxies[0].fail_count = 3
        
        assert pool.healthy_count == 2
