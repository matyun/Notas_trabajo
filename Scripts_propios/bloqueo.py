#!/root/haulmer_hosting_apps/python_env_hosting_utils3/bin/python3
import subprocess
import requests
import re
import json
import urllib.parse
import urllib.request
import socket
from datetime import datetime

IPAPI_URL = "http://ip-api.com/batch?fields=status,country,countryCode,region,regionName,city,isp,org,as,query"
API_URL = "https://api.haulmer.com/v2/sentinel/blacklist/add/"
API_KEY = "45290a76534f4e1e86877cf42073742d"
COMMENT = "ataque DDOS blue145"
WHITELIST_COUNTRIES = ["CL"]

def get_ips():
    cmd = "apachectl fullstatus | grep activoperativo | awk '{print $12}' | sort -u"

    result = subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True
    )

    if result.returncode != 0:
        print("[ERROR] No se pudieron obtener IPs")
        print(result.stderr)
        return []

    ips = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if re.match(r"^([0-9]{1,3}\.){3}[0-9]{1,3}$", line):
            ips.append(line)

    return ips

def send_ip(ip):
    headers = {
        "apikey": API_KEY
    }

    data = {
        "ip": ip,
        "comment": COMMENT
    }

    try:
        response = requests.post(API_URL, headers=headers, data=data, timeout=10)
        print("[{}] {} -> {}".format(response.status_code, ip, response.text))
    except Exception as e:
        print("[ERROR] {} -> {}".format(ip, e))


def ipapi_batch_lookup(ip_list, batch_size=100):
    '''Toma las primeras 100 IPs ya que el batch de ipapi no soporta mas de 100 '''
    results = []

    for i in range(0, len(ip_list), batch_size):
        batch = ip_list[i:i+batch_size]

        data = json.dumps(batch).encode("utf-8")
        req = urllib.request.Request(
            IPAPI_URL,
            data=data,
            headers={"Content-Type": "application/json"}
        )

        with urllib.request.urlopen(req, timeout=10) as resp:
            response_json = json.loads(resp.read().decode("utf-8"))

        for item in response_json:
            if item.get("status") == "success":
                results.append({
                    "ip": item.get("query"),
                    "country": item.get("country"),
                    "countryCode": item.get("countryCode"),
                    "region": item.get("region"),
                    "regionName": item.get("regionName"),
                    "city": item.get("city"),
                    "isp": item.get("isp"),
                    "org": item.get("org"),
                    "as": item.get("as")
                })

    return results

def is_blockable(record):
    '''Revisa si la IP no está en las whitelist definidas arriba para ASN, pais o isp'''
    if record.get("countryCode") in WHITELIST_COUNTRIES:
        return False

    text = " ".join([
        record.get("isp",""),
        record.get("org",""),
        record.get("as","")
    ]).lower()

    for isp in WHITELIST_ISP:
        if isp in text:
            return False
        
    for asn in WHITELIST_ASN:
        if asn in text:
            return False

    return True


def block_abusers_geo(info, counts):
    '''Obtiene los datos de la IP con abuso'''
    rows = []
    blocked = []

    for r in info:
        ip = r["ip"]
        country = r.get("country","") or ""
        isp = r.get("isp","") or ""
        reqs = counts.get(ip, 0)

        if is_blockable(r):
            try:
                block_ip(ip)
                status = "BLOCKED"
                detail = str(reqs)
                blocked.append(ip)
            except Exception as e:
                status = "ERROR"
                detail = str(reqs)
        else:
            status = "WHITELIST"
            detail = str(reqs)

        rows.append([ip, country, isp, status, detail])

    headers = ["IP","Country","ISP","Status","Requests"]

    return blocked

def block_ip(ip):
    '''Genera el bloque de la IP en sentinel'''
    hostname = socket.gethostname()
    data = urllib.parse.urlencode({
        "ip": ip,
        "comment": f"mas 1000 requests server {hostname}"
    }).encode()

    req = urllib.request.Request(
        API_URL,
        data=data,
        headers={"apikey": API_KEY}
    )

    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.read().decode()











def main():
    ips = get_ips()
    print("IPs encontradas: {}".format(len(ips)))

    for ip in ips:
        print("IP: ", ip)
        send_ip(ip)

if __name__ == "__main__":
    main()
    
    


[Wed Apr 08 14:16:28.258633 2026] [core:error] [pid 2999435:tid 3001202] [client 20.46.165.192:10396] AH00124: Request exceeded the limit of 10 internal redirects due to probable configuration error. Use 'LimitInternalRecursion' to increase the limit if necessary. Use 'LogLevel debug' to get a backtrace.