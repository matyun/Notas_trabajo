#!/root/haulmer_hosting_apps/python_env_hosting_utils3/bin/python3
import subprocess
import json
import urllib.parse
import urllib.request
import socket
from datetime import datetime

IPAPI_URL = "http://ip-api.com/batch?fields=status,country,countryCode,region,regionName,city,isp,org,as,query"
API_SENTINEL = "https://api.haulmer.com/v2/sentinel/blacklist/add/"
KEY_SENTINEL = "45290a76534f4e1e86877cf42073742d"
WHITELIST_ISP = ["google","microsoft","facebook"]
WHITELIST_COUNTRIES = ["CL", "PE"]
WHITELIST_ASN = ["AS15169","AS16591","AS36384","AS41264","AS36040","AS36492","AS32934","AS19527","AS139190","AS139070","AS15169","AS396982","AS10515","AS33522","AS42","AS51490","AS559"]
LOG = "/var/log/sentinel_block_abusers.log"

def obtain_abusers():
    '''Obtiene las IPs que tienen +1000 request en el dia '''
    counts = {}
    
    logfile = "/var/log/messages"
    date_today = datetime.now().strftime("%b %e")
    cmd = f"grep '{date_today}' {logfile} | grep 'IPDB Blocked' | awk -F'SRC=' '{{print $2}}' | awk '{{print $1}}' | sort | uniq -c | awk '$1>=1000 {{print $2, $1}}' | sort -nr -k2"
    result = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, universal_newlines=True)

    for line in result.stdout.strip().splitlines():
        ip, count = line.split()
        counts[ip] = int(count)

    return counts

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


def main():
    counts = obtain_abusers()
    info = ipapi_batch_lookup(list(counts.keys()))

    print_table(info, counts)
    block_abusers_geo(info, counts)

if __name__ == "__main__":
    main()
