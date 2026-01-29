"""
Proxy discovery - scrapes free proxy lists from various sources.
Now with Google Search discovery from Carlos's original autoproxy!
"""
import re
import json
import requests
from typing import List, Set, Optional
from dataclasses import dataclass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

@dataclass
class RawProxy:
    """A discovered proxy before validation."""
    host: str
    port: int
    protocol: str = "http"  # http, https, socks4, socks5
    source: str = ""
    
    @property
    def url(self) -> str:
        return f"{self.protocol}://{self.host}:{self.port}"
    
    def __hash__(self):
        return hash((self.host, self.port, self.protocol))
    
    def __eq__(self, other):
        return self.host == other.host and self.port == other.port and self.protocol == other.protocol


class ProxyDiscovery:
    """Discovers proxies from multiple free sources including Google Search."""
    
    # Hardcoded reliable sources
    STATIC_SOURCES = {
        "proxyscrape_http": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all",
        "proxyscrape_socks4": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks4&timeout=10000&country=all",
        "proxyscrape_socks5": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all",
        "free_proxy_list": "https://free-proxy-list.net/",
        "sslproxies": "https://www.sslproxies.org/",
        "us_proxy": "https://www.us-proxy.org/",
        "geonode": "https://proxylist.geonode.com/api/proxy-list?limit=500&page=1&sort_by=lastChecked&sort_type=desc",
    }
    
    # Google search queries for finding proxy lists (from Carlos's autoproxy)
    SEARCH_QUERIES = ('proxy ip list', 'proxy https list', 'free proxy list txt')
    
    # Regex to find IP:Port patterns
    IP_PATTERN = re.compile(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})[\s:]+(\d{2,5})')
    
    def __init__(self, timeout: int = 10, use_google_search: bool = False):
        """
        Initialize discovery.
        
        Args:
            timeout: Request timeout in seconds
            use_google_search: Whether to use Google Search to find proxy lists
                              (requires `googlesearch-python` package)
        """
        self.timeout = timeout
        self.use_google_search = use_google_search
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def discover_all(self, max_workers: int = 5) -> List[RawProxy]:
        """Discover proxies from all sources concurrently."""
        all_proxies: Set[RawProxy] = set()
        
        # Get URLs to fetch
        urls_to_fetch = dict(self.STATIC_SOURCES)
        
        # Optionally add Google Search results
        if self.use_google_search:
            google_urls = self._google_search_proxy_lists()
            for i, url in enumerate(google_urls):
                urls_to_fetch[f"google_{i}"] = url
        
        # Fetch all sources concurrently
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self._fetch_source, name, url): name 
                for name, url in urls_to_fetch.items()
            }
            
            for future in as_completed(futures):
                source = futures[future]
                try:
                    proxies = future.result()
                    all_proxies.update(proxies)
                    print(f"[+] {source}: found {len(proxies)} proxies")
                except Exception as e:
                    print(f"[-] {source}: failed - {e}")
        
        return list(all_proxies)
    
    def _google_search_proxy_lists(self) -> List[str]:
        """Use Google Search to find proxy list URLs."""
        try:
            from googlesearch import search
        except ImportError:
            print("[-] googlesearch-python not installed, skipping Google Search")
            return []
        
        urls = set()
        for query in self.SEARCH_QUERIES:
            try:
                for url in search(query, num_results=10):
                    urls.add(url)
            except Exception as e:
                print(f"[-] Google search '{query}' failed: {e}")
        
        print(f"[+] Google Search found {len(urls)} potential proxy list URLs")
        return list(urls)
    
    def _fetch_source(self, name: str, url: str) -> List[RawProxy]:
        """Fetch proxies from a specific source."""
        if "proxyscrape" in name:
            return self._parse_proxyscrape(url, name)
        elif "geonode" in name:
            return self._parse_geonode(url)
        elif "google_" in name:
            return self._parse_generic_page(url, name)
        else:
            return self._parse_html_table(url, name)
    
    def _parse_proxyscrape(self, url: str, name: str) -> List[RawProxy]:
        """Parse proxyscrape plain text format."""
        protocol = "socks5" if "socks5" in name else "socks4" if "socks4" in name else "http"
        
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        
        proxies = []
        for line in resp.text.strip().split("\n"):
            line = line.strip()
            if ":" in line:
                try:
                    host, port = line.split(":")
                    proxies.append(RawProxy(host=host, port=int(port), protocol=protocol, source=name))
                except ValueError:
                    continue
        
        return proxies
    
    def _parse_geonode(self, url: str) -> List[RawProxy]:
        """Parse geonode JSON API."""
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        
        proxies = []
        for item in data.get("data", []):
            protocol = item.get("protocols", ["http"])[0].lower()
            proxies.append(RawProxy(
                host=item["ip"],
                port=int(item["port"]),
                protocol=protocol,
                source="geonode"
            ))
        
        return proxies
    
    def _parse_html_table(self, url: str, name: str) -> List[RawProxy]:
        """Parse HTML table format (free-proxy-list style sites)."""
        resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        
        # Extract IP:Port pairs using regex
        pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td><td>(\d+)'
        matches = re.findall(pattern, resp.text)
        
        proxies = []
        for ip, port in matches:
            protocol = "https" if "ssl" in name.lower() else "http"
            proxies.append(RawProxy(host=ip, port=int(port), protocol=protocol, source=name))
        
        return proxies
    
    def _parse_generic_page(self, url: str, name: str) -> List[RawProxy]:
        """Parse any page for IP:Port patterns (for Google Search results)."""
        try:
            resp = self.session.get(url, timeout=self.timeout)
            resp.raise_for_status()
            
            # Find all IP:Port patterns
            matches = self.IP_PATTERN.findall(resp.text)
            
            proxies = []
            for ip, port in matches:
                # Validate IP octets
                octets = ip.split('.')
                if all(0 <= int(o) <= 255 for o in octets):
                    proxies.append(RawProxy(host=ip, port=int(port), protocol="http", source=name))
            
            return proxies
        except Exception:
            return []


class ProxyCache:
    """Persistent cache for discovered proxies (from Carlos's autoproxy)."""
    
    def __init__(self, path: str = ".proxy_cache.json", ttl_seconds: int = 86400):
        """
        Initialize cache.
        
        Args:
            path: Path to cache file
            ttl_seconds: Time-to-live for cached proxies (default: 24 hours)
        """
        self.path = Path(path)
        self.ttl = ttl_seconds
    
    def load(self) -> Optional[dict]:
        """Load cached state if valid."""
        if not self.path.exists():
            return None
        
        try:
            import time
            data = json.loads(self.path.read_text())
            
            # Check TTL
            if time.time() - data.get("timestamp", 0) > self.ttl:
                print("[Cache] Expired, will refresh")
                return None
            
            print(f"[Cache] Loaded {len(data.get('proxies', []))} proxies")
            return data
        except Exception as e:
            print(f"[Cache] Load failed: {e}")
            return None
    
    def save(self, proxies: List[dict]):
        """Save proxies to cache."""
        import time
        data = {
            "timestamp": time.time(),
            "proxies": proxies,
        }
        self.path.write_text(json.dumps(data, indent=2))
        print(f"[Cache] Saved {len(proxies)} proxies")


# Quick test
if __name__ == "__main__":
    discovery = ProxyDiscovery(use_google_search=False)  # Set True if googlesearch installed
    proxies = discovery.discover_all()
    print(f"\nTotal unique proxies: {len(proxies)}")
