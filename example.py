#!/usr/bin/env python3
"""
Example usage of IP Rotation library.
"""
import sys
sys.path.insert(0, 'src')

from ip_rotation import RotatingSession, PoolConfig

def main():
    print("🔄 IP Rotation Example\n")
    
    # Configure the pool
    config = PoolConfig(
        min_proxies=5,      # Keep at least 5 proxies
        max_proxies=50,     # Don't exceed 50
        max_failures=3,     # Remove proxy after 3 failures
    )
    
    # Create session with auto-discovery
    print("Initializing proxy pool (this may take a moment)...")
    session = RotatingSession(pool_config=config)
    
    print(f"\n📊 Pool stats: {session.stats()['pool']}")
    
    # Make some requests
    print("\n🌐 Making requests with rotating IPs:\n")
    
    for i in range(5):
        try:
            response = session.get("https://httpbin.org/ip", timeout=15)
            ip = response.json().get("origin", "unknown")
            print(f"  Request {i+1}: IP = {ip}")
        except Exception as e:
            print(f"  Request {i+1}: Failed - {e}")
    
    print(f"\n📊 Final pool stats: {session.stats()['pool']}")
    session.close()
    print("\n✅ Done!")


if __name__ == "__main__":
    main()
