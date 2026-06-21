#!/usr/bin/env python3
import sys
import json
import urllib.request

API_URL = "http://ip-api.com/json/{}?fields=status,message,country,regionName,city,isp,org,as,query"

def lookup_ip(ip: str):
    url = API_URL.format(ip)
    with urllib.request.urlopen(url, timeout=10) as resp:
        data = json.load(resp)
    return data

def main():
    if len(sys.argv) != 2:
        print(f"Uso: {sys.argv[0]} <IP>")
        sys.exit(1)

    ip = sys.argv[1]
    data = lookup_ip(ip)

    if data.get("status") != "success":
        print("Error:", data.get("message", "desconocido"))
        sys.exit(2)

    print(f"IP:        {data.get('query')}")
    print(f"País:      {data.get('country')}")
    print(f"Región:    {data.get('regionName')}")
    print(f"Ciudad:    {data.get('city')}")
    print(f"ISP:       {data.get('isp')}")
    print(f"Org:       {data.get('org')}")
    print(f"ASN:       {data.get('as')}")

if __name__ == "__main__":
    main()