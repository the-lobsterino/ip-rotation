"""
Proxy discovery - scrapes free proxy lists from various sources.
"""
import re
import requests
from typing import List, Dict, Set
from dataclasses import dataclass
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
    """Discovers proxies from multiple free sources."""
    
    SOURCES = {
        "proxyscrape_http": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=10000&country=all",
        "proxyscrape_socks4": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks4&timeout=10000&country=all",
        "proxyscrape_socks5": "https://api.proxyscrape.com/v2/?request=getproxies&protocol=socks5&timeout=10000&country=all",
        "free_proxy_list": "https://free-proxy-list.net/",
        "sslproxies": "https://www.sslproxies.org/",
        "us_proxy": "https://www.us-proxy.org/",
        "geonode": "https://proxylist.geonode.com/api/proxy-list?limit=500&page=1&sort_by=lastChecked&sort_type=desc",
    }
    
    def __init__(self, timeout: int = 10):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def discover_all(self, max_workers: int = 5) -> List[RawProxy]:
        """Discover proxies from all sources concurrently."""
        all_proxies: Set[RawProxy] = set()
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self._fetch_source, name, url): name 
                for name, url in self.SOURCES.items()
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
    
    def _fetch_source(self, name: str, url: str) -> List[RawProxy]:
        """Fetch proxies from a specific source."""
        if "proxyscrape" in name:
            return self._parse_proxyscrape(url, name)
        elif "geonode" in name:
            return self._parse_geonode(url)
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
        # These sites have tables with IP in first column, port in second
        pattern = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td><td>(\d+)'
        matches = re.findall(pattern, resp.text)
        
        proxies = []
        for ip, port in matches:
            # Check if HTTPS is supported (usually in another column)
            protocol = "https" if "ssl" in name.lower() else "http"
            proxies.append(RawProxy(host=ip, port=int(port), protocol=protocol, source=name))
        
        return proxies


# Quick test
if __name__ == "__main__":
    discovery = ProxyDiscovery()
    proxies = discovery.discover_all()
    print(f"\nTotal unique proxies: {len(proxies)}")
