"""
Tests for simple API module.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
import ip_rotation
from ip_rotation import simple


class TestSimpleAPI:
    """Tests for module-level simple API."""
    
    @pytest.fixture(autouse=True)
    def reset_session(self):
        """Reset global session before each test."""
        simple._session = None
        yield
        simple._session = None
    
    def test_module_exports_http_methods(self):
        """Module should export all HTTP method functions."""
        assert hasattr(ip_rotation, 'get')
        assert hasattr(ip_rotation, 'post')
        assert hasattr(ip_rotation, 'put')
        assert hasattr(ip_rotation, 'delete')
        assert hasattr(ip_rotation, 'patch')
        assert hasattr(ip_rotation, 'head')
        assert hasattr(ip_rotation, 'options')
        assert hasattr(ip_rotation, 'request')
    
    def test_module_exports_utility_functions(self):
        """Module should export utility functions."""
        assert hasattr(ip_rotation, 'stats')
        assert hasattr(ip_rotation, 'refresh')
        assert hasattr(ip_rotation, 'close')
    
    @patch.object(simple, '_get_session')
    def test_get_delegates_to_session(self, mock_get_session):
        """get() should delegate to session.get()."""
        mock_session = Mock()
        mock_get_session.return_value = mock_session
        
        simple.get("http://example.com", timeout=10)
        
        mock_session.get.assert_called_with("http://example.com", timeout=10)
    
    @patch.object(simple, '_get_session')
    def test_post_delegates_to_session(self, mock_get_session):
        """post() should delegate to session.post()."""
        mock_session = Mock()
        mock_get_session.return_value = mock_session
        
        simple.post("http://example.com", json={"key": "value"})
        
        mock_session.post.assert_called_with("http://example.com", json={"key": "value"})
    
    @patch.object(simple, '_get_session')
    def test_stats_returns_session_stats(self, mock_get_session):
        """stats() should return session stats."""
        mock_session = Mock()
        mock_session.stats.return_value = {"pool": {"size": 10}}
        mock_get_session.return_value = mock_session
        
        result = simple.stats()
        
        assert result == {"pool": {"size": 10}}
    
    def test_close_resets_session(self):
        """close() should reset global session to None."""
        # Set up a mock session
        simple._session = Mock()
        
        simple.close()
        
        assert simple._session is None


class TestSimpleAPIIntegration:
    """Integration tests for simple API (requires working session)."""
    
    @pytest.fixture(autouse=True)
    def reset_session(self):
        """Reset global session before each test."""
        simple._session = None
        yield
        if simple._session:
            simple._session.close()
        simple._session = None
    
    @pytest.mark.skip(reason="Integration test - requires network")
    def test_lazy_initialization(self):
        """Session should be lazily initialized on first use."""
        assert simple._session is None
        
        # This would trigger initialization
        # simple.stats()
        
        # assert simple._session is not None
