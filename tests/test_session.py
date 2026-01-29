"""
Tests for rotating session module.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import requests
from ip_rotation import RotatingSession, create_session, ProxyPool, PoolConfig, ValidatedProxy


class TestRotatingSession:
    """Tests for RotatingSession class."""
    
    @pytest.fixture
    def mock_pool(self):
        """Create a mock proxy pool."""
        pool = Mock(spec=ProxyPool)
        pool._initialized = True
        pool.stats.return_value = {"size": 5, "healthy": 5}
        
        mock_proxy = ValidatedProxy(
            host="1.2.3.4",
            port=8080,
            protocol="http",
            latency_ms=100.0,
            anonymity="anonymous"
        )
        pool.get_next.return_value = mock_proxy
        pool.get_random.return_value = mock_proxy
        pool.get_best.return_value = mock_proxy
        
        return pool
    
    def test_create_session_with_defaults(self, mock_pool):
        """Should create session with default settings."""
        session = RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        )
        
        assert session.rotation_strategy == "round_robin"
        assert session.retry_on_fail is True
        assert session.max_retries == 3
    
    def test_custom_rotation_strategy(self, mock_pool):
        """Should accept custom rotation strategy."""
        session = RotatingSession(
            pool=mock_pool,
            rotation_strategy="random",
            auto_initialize=False,
            auto_refresh=False
        )
        
        assert session.rotation_strategy == "random"
    
    def test_uses_correct_strategy(self, mock_pool):
        """Should use the configured rotation strategy."""
        session = RotatingSession(
            pool=mock_pool,
            rotation_strategy="best",
            auto_initialize=False,
            auto_refresh=False
        )
        
        session._get_proxy()
        mock_pool.get_best.assert_called_once()
    
    def test_stats_returns_dict(self, mock_pool):
        """stats should return session and pool info."""
        session = RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        )
        
        stats = session.stats()
        
        assert "pool" in stats
        assert "rotation_strategy" in stats
        assert stats["rotation_strategy"] == "round_robin"
    
    def test_context_manager(self, mock_pool):
        """Should work as context manager."""
        with RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        ) as session:
            assert session is not None
        
        mock_pool.stop_auto_refresh.assert_called()
    
    def test_headers_accessible(self, mock_pool):
        """Should expose session headers."""
        session = RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        )
        
        session.headers["X-Custom"] = "test"
        assert session.headers["X-Custom"] == "test"
    
    def test_cookies_accessible(self, mock_pool):
        """Should expose session cookies."""
        session = RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        )
        
        assert session.cookies is not None


class TestCreateSession:
    """Tests for create_session convenience function."""
    
    def test_returns_rotating_session(self):
        """Should return a RotatingSession instance."""
        with patch.object(ProxyPool, 'initialize', return_value=5):
            with patch.object(ProxyPool, 'start_auto_refresh'):
                session = create_session(auto_initialize=False, auto_refresh=False)
                assert isinstance(session, RotatingSession)


class TestHTTPMethods:
    """Tests for HTTP method wrappers."""
    
    @pytest.fixture
    def session_with_mock_request(self, mock_pool):
        """Create session with mocked _make_request."""
        mock_pool = Mock(spec=ProxyPool)
        mock_pool._initialized = True
        
        session = RotatingSession(
            pool=mock_pool,
            auto_initialize=False,
            auto_refresh=False
        )
        session._make_request = Mock(return_value=Mock(spec=requests.Response))
        return session
    
    @pytest.fixture
    def mock_pool(self):
        pool = Mock(spec=ProxyPool)
        pool._initialized = True
        return pool
    
    def test_get_method(self, session_with_mock_request):
        """GET should call _make_request with GET method."""
        session_with_mock_request.get("http://example.com")
        session_with_mock_request._make_request.assert_called_with("GET", "http://example.com")
    
    def test_post_method(self, session_with_mock_request):
        """POST should call _make_request with POST method."""
        session_with_mock_request.post("http://example.com", json={"key": "value"})
        session_with_mock_request._make_request.assert_called_with(
            "POST", "http://example.com", json={"key": "value"}
        )
    
    def test_put_method(self, session_with_mock_request):
        """PUT should call _make_request with PUT method."""
        session_with_mock_request.put("http://example.com")
        session_with_mock_request._make_request.assert_called_with("PUT", "http://example.com")
    
    def test_delete_method(self, session_with_mock_request):
        """DELETE should call _make_request with DELETE method."""
        session_with_mock_request.delete("http://example.com")
        session_with_mock_request._make_request.assert_called_with("DELETE", "http://example.com")
    
    def test_patch_method(self, session_with_mock_request):
        """PATCH should call _make_request with PATCH method."""
        session_with_mock_request.patch("http://example.com")
        session_with_mock_request._make_request.assert_called_with("PATCH", "http://example.com")
    
    def test_head_method(self, session_with_mock_request):
        """HEAD should call _make_request with HEAD method."""
        session_with_mock_request.head("http://example.com")
        session_with_mock_request._make_request.assert_called_with("HEAD", "http://example.com")
    
    def test_options_method(self, session_with_mock_request):
        """OPTIONS should call _make_request with OPTIONS method."""
        session_with_mock_request.options("http://example.com")
        session_with_mock_request._make_request.assert_called_with("OPTIONS", "http://example.com")
