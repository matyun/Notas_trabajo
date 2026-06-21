#!/root/haulmer_hosting_apps/python_env_hosting_utils3/bin/python3
import subprocess
import json
import urllib.parse
import urllib.request
import socket
import argparse
import re
from datetime import datetime
from collections import defaultdict

IPAPI_URL = "http://ip-api.com/batch?fields=status,country,countryCode,region,regionName,city,isp,org,as,query"
API_SENTINEL = "https://api.haulmer.com/v2/sentinel/blacklist/add/"
KEY_SENTINEL = "45290a76534f4e1e86877cf42073742d"
WHITELIST_ISP = ["google","microsoft","facebook","cloudflare"]
WHITELIST_COUNTRIES = ["CL","PE","CO","AR","MX","BO"]
WHITELIST_ASN = ["AS15169","AS16591","AS36384","AS41264","AS36040","AS36492","AS32934","AS19527","AS139190","AS139070","AS15169","AS396982","AS10515","AS33522","AS42","AS51490","AS559"]
LOG = "/var/log/anti_ddos.log"

count_ips = defaultdict(lambda: {
                "count_vhost": 0,
                "count_errorlog": 0,
                "count_acclog": 0,
                "home_acclog": 0,
            })

def run_cmd(cmd):
    result = subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True
    )
    return result.stdout.strip().splitlines()

def process_vhost(domain):
    cmd = f"grep '{domain}' /var/log/apache2/vhost_access_log | awk '{{print $2}}' | sort | uniq -c | sort -rn | head -n 100"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]

            if count >= 20:
                count_ips[ip]["count_vhost"] += count

def process_errorlog(domain):
    cmd = f"grep '{domain}' /var/log/apache2/error_log | grep -oP '(?<=\\[client )[^:]+' | sort | uniq -c | sort -rn | head -n 100"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= 20:
                count_ips[ip]["count_errorlog"] += count

def process_fullstatus(domain):
    cmd = f"apachectl fullstatus | grep '{domain}' | awk '{{print $12}}' | sort | uniq -c | sort -rn | head -n 100"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= 20:
                count_ips[ip]["count_acclog"] += count

def process_home_acclog(domain):
    today = datetime.now().strftime("%d/%b/%Y")
    obtain_owner = run_cmd(f"/usr/bin/buscaCliente -d {domain}")
    owner_domain = obtain_owner[2].split()[1]
    cmd = f"grep '{today}' /home/{owner_domain}/access-logs/{domain}-ssl_log | awk '{{print $1}}' | sort | uniq -c | sort -rn | head -n 100"
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= 20:
                count_ips[ip]["home_acclog"] += count

def obtain_data(domain):
    process_vhost(domain)
    process_errorlog(domain)
    process_fullstatus(domain)
    process_home_acclog(domain)

    return count_ips

def ipapi_enrich(ip_dict, batch_size=100):
    ip_list = list(ip_dict.keys())

    for i in range(0, len(ip_list), batch_size):
        batch = ip_list[i:i+batch_size]

        data = json.dumps(batch).encode("utf-8")
        req = urllib.request.Request(
            IPAPI_URL,
            data=data,
            headers={"Content-Type": "application/json"}
        )

        with urllib.request.urlopen(req, timeout=15) as resp:
            response_json = json.loads(resp.read().decode("utf-8"))

        for item in response_json:
            if item.get("status") == "success":
                ip = item.get("query")

                if ip in ip_dict:
                    raw_as = item.get("as") or ""

                    asn = raw_as.split()[0] if raw_as else ""

                    ip_dict[ip].update({
                        "country": (item.get("country") or ""),
                        "countryCode": (item.get("countryCode") or "").upper(),
                        "asn": asn.upper(),
                        "as_name": (item.get("org") or "")
                    })

    return ip_dict

def is_blockable(stats):
    country = stats.get("countryCode", "")
    asn = stats.get("asn", "")

    if country in WHITELIST_COUNTRIES:
        return False

    text = " ".join([
        stats.get("isp", ""),
        stats.get("org", ""),
        stats.get("as_name", "")
    ]).lower()

    if any(isp in text for isp in WHITELIST_ISP):
        return False

    if asn in WHITELIST_ASN:
        return False

    return True

def evaluate_ips(ip_dict):
    for ip, stats in ip_dict.items():
        if is_blockable(stats):
            stats["is_banned"] = True
        else:
            stats["is_banned"] = False

    return ip_dict

def show_results(count_ips):
    for ip, stats in count_ips.items():
        status = "Bloquear" if stats.get("is_banned") else "Permitido"
        print(f"{status}: {ip} | {stats}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--domain", required=True)
    
    args = parser.parse_args()
    ips = obtain_data(args.domain)
    ips_process = ipapi_enrich(ips)
    show_results(ips_process)


def block_ip(ip):
    '''Genera el bloque de la IP en sentinel'''
    hostname = socket.gethostname()
    data = urllib.parse.urlencode({
        "ip": ip,
        "comment": f"mas 1000 requests server {hostname}"
    }).encode()

    req = urllib.request.Request(
        API_SENTINEL,
        data=data,
        headers={"apikey": KEY_SENTINEL}
    )

    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.read().decode()

def render_ascii_table(headers, rows, title=None):
    '''Crea una tabla para una salida mas vistosa'''
    widths = [max(len(str(row[i])) for row in rows + [headers]) for i in range(len(headers))]
    sep = "+" + "+".join("-"*(w+2) for w in widths) + "+"

    def line(vals):
        return "|" + "|".join(f" {v:<{w}} " for v,w in zip(vals,widths)) + "|"

    out = []

    if title:
        out.append(title)

    out.append(sep)
    out.append(line(headers))
    out.append(sep)

    for r in rows:
        out.append(line(r))

    out.append(sep)

    return "\n".join(out)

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

    table_text = render_ascii_table(headers, rows, title="BLOCK RESULTS")

    print(table_text)

    with open(LOG, "a") as f:
        f.write("\n")
        f.write(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        f.write("\n")
        f.write(table_text)
        f.write("\n")

    return blocked

def print_table(info, counts):
    '''ordena y muestra la salida'''
    headers = ["IP","Country","Region","City","ISP","AS","Requests"]
    cols = ["ip","country","regionName","city","isp","as"]

    rows = []
    for r in info:
        ip = r["ip"]
        reqs = counts.get(ip, 0)
        rows.append([
            r.get("ip","") or "",
            r.get("country","") or "",
            r.get("regionName","") or "",
            r.get("city","") or "",
            r.get("isp","") or "",
            r.get("as","") or "",
            str(reqs)
        ])

    table_text = render_ascii_table(headers, rows, title="ABUSIVE IPS")
    print(table_text)

if __name__ == "__main__":
    main()