"""
Tests for proxy validator module.
"""
import pytest
import time
from ip_rotation import ProxyValidator, ValidatedProxy


class TestValidatedProxy:
    """Tests for ValidatedProxy dataclass."""
    
    def test_create_validated_proxy(self):
        """Should create a validated proxy with metrics."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=150.0,
            anonymity="anonymous"
        )
        assert proxy.host == "1.2.3.4"
        assert proxy.port == 8080
        assert proxy.latency_ms == 150.0
        assert proxy.anonymity == "anonymous"
    
    def test_url_property(self):
        """Should generate correct URL."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        assert proxy.url == "http://1.2.3.4:8080"
    
    def test_health_score_initial(self):
        """New proxy should have neutral health score."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        # With 0 success/fail, should be 0.5 base
        assert 0.4 <= proxy.health_score <= 0.6
    
    def test_health_score_improves_with_success(self):
        """Health score should improve with successes."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        initial_score = proxy.health_score
        
        proxy.record_success()
        proxy.record_success()
        proxy.record_success()
        
        assert proxy.health_score > initial_score
    
    def test_health_score_decreases_with_failures(self):
        """Health score should decrease with failures."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous",
            success_count=5
        )
        initial_score = proxy.health_score
        
        proxy.record_failure()
        proxy.record_failure()
        
        assert proxy.health_score < initial_score
    
    def test_latency_affects_health_score(self):
        """Lower latency should give better health score."""
        fast_proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous",
            success_count=5
        )
        slow_proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8081,
            protocol="http",
            latency_ms=4000.0,
            anonymity="anonymous",
            success_count=5
        )
        
        assert fast_proxy.health_score > slow_proxy.health_score
    
    def test_is_stale_property(self):
        """Should detect stale proxies (>10 min old)."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        
        # Fresh proxy
        assert proxy.is_stale is False
        
        # Simulate old last_checked
        proxy.last_checked = time.time() - 700  # 11+ minutes ago
        assert proxy.is_stale is True
    
    def test_record_success_updates_timestamp(self):
        """Recording success should update last_checked."""
        proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        proxy.last_checked = time.time() - 1000
        old_time = proxy.last_checked
        
        proxy.record_success()
        
        assert proxy.last_checked > old_time
        assert proxy.success_count == 1


class TestProxyValidator:
    """Tests for ProxyValidator class."""
    
    def test_has_test_urls(self):
        """Should have test URLs for validation."""
        assert len(ProxyValidator.TEST_URLS) > 0
    
    def test_initialize_with_custom_settings(self):
        """Should accept custom timeout and workers."""
        validator = ProxyValidator(timeout=5, max_workers=10)
        assert validator.timeout == 5
        assert validator.max_workers == 10
