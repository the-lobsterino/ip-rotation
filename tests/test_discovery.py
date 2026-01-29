"""
Tests for proxy discovery module.
"""
import pytest
from ip_rotation import ProxyDiscovery, RawProxy, ProxyCache


class TestRawProxy:
    """Tests for RawProxy dataclass."""
    
    def test_create_http_proxy(self):
        """Should create an HTTP proxy with correct URL."""
        proxy = RawProxy(host="1.2.3.4", port=8080)
        assert proxy.host == "1.2.3.4"
        assert proxy.port == 8080
        assert proxy.protocol == "http"
        assert proxy.url == "http://1.2.3.4:8080"
    
    def test_create_socks5_proxy(self):
        """Should create a SOCKS5 proxy with correct URL."""
        proxy = RawProxy(host="1.2.3.4", port=1080, protocol="socks5")
        assert proxy.url == "socks5://1.2.3.4:1080"
    
    def test_proxy_equality(self):
        """Proxies with same host/port/protocol should be equal."""
        p1 = RawProxy(host="1.2.3.4", port=8080, protocol="http")
        p2 = RawProxy(host="1.2.3.4", port=8080, protocol="http")
        p3 = RawProxy(host="1.2.3.4", port=8080, protocol="socks5")
        
        assert p1 == p2
        assert p1 != p3
    
    def test_proxy_hashable(self):
        """Proxies should be hashable for use in sets."""
        p1 = RawProxy(host="1.2.3.4", port=8080)
        p2 = RawProxy(host="1.2.3.4", port=8080)
        p3 = RawProxy(host="5.6.7.8", port=8080)
        
        proxy_set = {p1, p2, p3}
        assert len(proxy_set) == 2  # p1 and p2 are duplicates


class TestProxyDiscovery:
    """Tests for ProxyDiscovery class."""
    
    def test_has_static_sources(self):
        """Should have predefined proxy sources."""
        assert len(ProxyDiscovery.STATIC_SOURCES) > 0
        assert "proxyscrape_http" in ProxyDiscovery.STATIC_SOURCES
    
    def test_ip_pattern_matches_valid_ips(self):
        """IP pattern should match valid IP:port pairs."""
        text = "Proxy: 192.168.1.1:8080 and 10.0.0.1:3128"
        matches = ProxyDiscovery.IP_PATTERN.findall(text)
        
        assert len(matches) == 2
        assert ("192.168.1.1", "8080") in matches
        assert ("10.0.0.1", "3128") in matches
    
    def test_initialize_with_timeout(self):
        """Should accept custom timeout."""
        discovery = ProxyDiscovery(timeout=5)
        assert discovery.timeout == 5
    
    def test_initialize_with_google_search_disabled(self):
        """Should have Google Search disabled by default."""
        discovery = ProxyDiscovery()
        assert discovery.use_google_search is False


class TestProxyCache:
    """Tests for ProxyCache class."""
    
    def test_initialize_with_path(self, tmp_path):
        """Should accept custom cache path."""
        cache_file = tmp_path / "test_cache.json"
        cache = ProxyCache(path=str(cache_file))
        assert cache.path == cache_file
    
    def test_load_nonexistent_cache(self, tmp_path):
        """Should return None for nonexistent cache."""
        cache = ProxyCache(path=str(tmp_path / "nonexistent.json"))
        assert cache.load() is None
    
    def test_save_and_load(self, tmp_path):
        """Should save and load proxies correctly."""
        cache_file = tmp_path / "cache.json"
        cache = ProxyCache(path=str(cache_file), ttl_seconds=3600)
        
        proxies = [{"host": "1.2.3.4", "port": 8080}]
        cache.save(proxies)
        
        loaded = cache.load()
        assert loaded is not None
        assert loaded["proxies"] == proxies
