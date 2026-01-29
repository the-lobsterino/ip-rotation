# IP Rotation 🔄

A self-maintaining proxy rotation system for Python.

## Features

- 🔍 **Auto-discovery**: Scrapes free proxy lists from multiple sources
- ✅ **Validation**: Tests proxies for connectivity, speed, and anonymity
- 🔄 **Smart rotation**: Rotates through working proxies with health tracking
- 🔃 **Auto-refresh**: Background refresh when proxies go stale
- 🔌 **Drop-in replacement**: Works as a `requests.Session` replacement

## Installation

```bash
pip install ip-rotation
```

## Quick Start

```python
from ip_rotation import RotatingSession

# Create a session with automatic proxy rotation
session = RotatingSession()

# Use like normal requests
response = session.get('https://httpbin.org/ip')
print(response.json())  # Different IP each time!
```

## How it works

1. Discovers proxies from free lists (proxyscrape, free-proxy-list, etc.)
2. Validates each proxy for connectivity and anonymity
3. Maintains a pool of working proxies with health scores
4. Rotates through proxies on each request
5. Automatically refreshes the pool when proxies fail

Built by Juan C. Roldán ([@jcarlosroldan](https://github.com/jcarlosroldan)) 🔄
