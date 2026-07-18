#!/root/haulmer_hosting_apps/python_env_hosting_utils3/bin/python3
'''
Modo de uso:
# obligatorio y minimo (para pruebas poner --dry-run al final para ver IPs a bloquear)
antiddos.py -d ejemplo.com -mr 1500 

# Parametros adicionales
antiddos.py -d ejemplo.com -mr 1500 -ec US -ab as1234 -eo google
'''

import subprocess
import json
import urllib.parse
import urllib.request
import urllib.error
import socket
import argparse
import re
import os
from datetime import datetime
from collections import defaultdict

IPAPI_URL = "http://ip-api.com/batch?fields=status,country,countryCode,region,regionName,city,isp,org,as,query"
API_SENTINEL = "https://api.haulmer.com/v2/sentinel/blacklist/add/"
KEY_SENTINEL = "45290a76534f4e1e86877cf42073742d"
#KEY_SENTINEL = os.getenv("SENTINEL_API_KEY")#"45290a76534f4e1e86877cf42073742d"
WHITELIST_ISP = ["google","microsoft","facebook","cloudflare"]
WHITELIST_COUNTRIES = ["CL","PE","CO","AR","MX","BO"]
WHITELIST_ASN = ["AS15169","AS16591","AS36384","AS41264","AS36040","AS36492","AS32934","AS19527","AS139190","AS139070","AS15169","AS396982","AS10515","AS33522","AS42","AS51490","AS559"]
LOG = "/var/log/anti_ddos.log"
DOMAIN_REGEX = re.compile(
    r"^(?=.{1,253}$)(?!-)(?:[a-zA-Z0-9-]{1,63}\.)+[a-zA-Z]{2,63}$"
)
OWNER_REGEX = re.compile(r"^[a-zA-Z0-9._-]+$")

def build_ip_stats():
    return {
        "count_vhost": 0,
        "count_errorlog": 0,
        "count_acclog": 0,
        "dom_log": 0,
    }

def normalize_asn(asn):
    value = (asn or "").strip().upper()
    if not value:
        return ""
    if not value.startswith("AS"):
        value = f"AS{value}"
    return value

def normalize_country(country):
    return (country or "").strip().upper()

def normalize_list(values, normalizer=None):
    normalized = []
    for value in values or []:
        item = normalizer(value) if normalizer else (value or "").strip()
        if item:
            normalized.append(item)
    return normalized

def get_total_requests(stats):
    return (
        stats.get("count_vhost", 0) +
        stats.get("count_errorlog", 0) +
        stats.get("count_acclog", 0) +
        stats.get("dom_log", 0)
    )

def verify_domain(domain):
    if not DOMAIN_REGEX.match(domain):
        raise ValueError(f"Dominio invalido: {domain}")
    return domain.lower()

def run_cmd(cmd):
    result = subprocess.run(
        cmd,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True
    )
    return result.stdout.strip().splitlines()

def process_vhost(domain, max_req, count_ips):
    cmd = f"grep '{domain}' /var/log/apache2/vhost_access_log | awk '{{print $2}}' | sort | uniq -c | sort -rn | head -n 400"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]

            if count >= max_req:
                count_ips[ip]["count_vhost"] += count

def process_errorlog(domain, max_req, count_ips):
    cmd = f"grep '{domain}' /var/log/apache2/error_log | grep -oP '(?<=\\[client )[^:]+' | sort | uniq -c | sort -rn | head -n 400"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= max_req:
                count_ips[ip]["count_errorlog"] += count

def process_fullstatus(domain, max_req, count_ips):
    cmd = f"apachectl fullstatus | grep '{domain}' | awk '{{print $12}}' | sort | uniq -c | sort -rn | head -n 400"
    
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= max_req:
                count_ips[ip]["count_acclog"] += count

def parse_owner_from_busca_cliente(output_lines):
    if len(output_lines) >= 3:
        parts = output_lines[2].split()
        if len(parts) >= 2 and OWNER_REGEX.match(parts[1]):
            return parts[1]

    for line in output_lines:
        for token in line.split():
            if OWNER_REGEX.match(token):
                return token

    return None

def process_dom_log(domain, max_req, count_ips):
    today = datetime.now().strftime("%d/%b/%Y")
    #obtain_owner = run_cmd(f"/usr/bin/buscaCliente -d {domain}")
    #owner_domain = parse_owner_from_busca_cliente(obtain_owner)
    #if not owner_domain:
    #    return
    cmd = f"grep '{today}' /var/log/apache2/domlogs/{domain}-ssl_log | awk '{{print $1}}' | sort | uniq -c | sort -rn | head -n 400"
    for line in run_cmd(cmd):
        parts = line.split()
        if len(parts) >= 2:
            count = int(parts[0])
            ip = parts[1]
            
            if count >= max_req:
                count_ips[ip]["dom_log"] += count

def obtain_data(domain, max_req):
    count_ips = defaultdict(build_ip_stats)
    process_vhost(domain, max_req, count_ips)
    process_errorlog(domain, max_req, count_ips)
    process_fullstatus(domain, max_req, count_ips)
    process_dom_log(domain, max_req, count_ips)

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

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                response_json = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            error_message = str(exc)
            for ip in batch:
                ip_dict[ip]["lookup_error"] = error_message
            continue
            
        for item in response_json:
            if item.get("status") == "success":
                ip = item.get("query")

                if ip in ip_dict:
                    raw_as = item.get("as") or ""

                    asn = raw_as.split()[0] if raw_as else ""

                    ip_dict[ip].update({
                        "country": (item.get("country") or ""),
                        "countryCode": (item.get("countryCode") or "").upper(),
                        "isp": (item.get("isp") or ""),
                        "org": (item.get("org") or ""),
                        "asn": normalize_asn(asn),
                        "as_name": (item.get("org") or "")
                    })

    return ip_dict

def is_blockable(stats, excluded_orgs=None, excluded_countries=None):
    country = stats.get("countryCode", "")
    asn = stats.get("asn", "")
    org = stats.get("org", "")
    as_name = stats.get("as_name", "")
    excluded_orgs = [(value or "").strip().lower() for value in (excluded_orgs or []) if (value or "").strip()]
    excluded_countries = [normalize_country(value) for value in (excluded_countries or []) if normalize_country(value)]

    org_excluded = any(
        excluded_org in org.lower() or excluded_org in as_name.lower()
        for excluded_org in excluded_orgs
    )

    country_excluded = country in excluded_countries

    if country in WHITELIST_COUNTRIES and not country_excluded:
        return False

    text = " ".join([
        stats.get("isp", ""),
        org,
        as_name
    ]).lower()

    if not org_excluded and any(isp in text for isp in WHITELIST_ISP):
        return False

    if asn in WHITELIST_ASN:
        return False

    return True

def evaluate_ips(ip_dict, excluded_orgs=None, forced_asns=None, max_req=0, excluded_countries=None):
    forced_asns = set(normalize_list(forced_asns, normalize_asn))
    excluded_countries = set(normalize_list(excluded_countries, normalize_country))
    excluded_orgs = normalize_list(excluded_orgs)

    for ip, stats in ip_dict.items():
        force_block = (
            forced_asns and
            stats.get("asn") in forced_asns and
            get_total_requests(stats) >= max_req
        )

        if force_block or is_blockable(stats, excluded_orgs=excluded_orgs, excluded_countries=excluded_countries):
            stats["is_banned"] = True
            if force_block:
                stats["ban_reason"] = f"ASN objetivo {stats.get('asn')}"
        else:
            stats["is_banned"] = False

    return ip_dict

def normalize_block_result(raw_result):
    try:
        payload = json.loads(raw_result)
    except (TypeError, json.JSONDecodeError):
        return raw_result

    if payload.get("status") == "success":
        return "Bloqueada satisfactoriamente en Sentinel"

    message = str(payload.get("message", ""))
    if "already exist in blacklist or a whitelist" in message:
        return "IP ya esta bloqueada o en whitelist Sentinel"

    return message or raw_result

def block_ip(ip):
    '''Genera el bloque de la IP en sentinel'''
    if not KEY_SENTINEL:
        raise ValueError("KEY_SENTINEL no configurada")
    
    hostname = socket.gethostname()
    data = urllib.parse.urlencode({
        "ip": ip,
        "comment": f"bloqueo por DDOS en server {hostname}"
    }).encode()
    
    req = urllib.request.Request(
        API_SENTINEL,
        data=data,
        headers={"apikey": KEY_SENTINEL}
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return normalize_block_result(resp.read().decode())
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode()
        return normalize_block_result(error_body)

def block_banned_ips(ip_dict, dry_run=False):
    for ip, stats in ip_dict.items():
        if not stats.get("is_banned"):
            stats["block_result"] = "No bloqueado (whitelist)"
            continue

        if dry_run:
            stats["block_result"] = "DRY-RUN: no bloqueado"
            continue

        try:
            stats["block_result"] = block_ip(ip)
        except Exception as exc:
            stats["block_result"] = f"ERROR: {exc}"

    return ip_dict

def render_table(headers, rows):
    widths = [len(header) for header in headers]

    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(str(value)))

    separator = "+-" + "-+-".join("-" * width for width in widths) + "-+"

    def render_row(values):
        return "| " + " | ".join(
            str(value).ljust(width) for value, width in zip(values, widths)
        ) + " |"

    output = [separator, render_row(headers), separator]
    for row in rows:
        output.append(render_row(row))
    output.append(separator)
    return "\n".join(output)

def append_log(table_text):
    try:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            handle.write("\n")
            handle.write(table_text)
            handle.write("\n\n")
    except OSError:
        return

def show_results(ip_dict):
    if not ip_dict:
        print("No se encontraron IPs que superen el umbral.")
        return

    rows = []
    for ip, stats in ip_dict.items():
        country = stats.get("countryCode", "")
        organization = stats.get("org", "")
        asn = stats.get("asn", "")
        total_requests = get_total_requests(stats)
        status = "Bloquear" if stats.get("is_banned") else "Permitido"
        result = stats.get("block_result", "Pendiente")
        rows.append([status, ip, total_requests, country, organization, asn, result])

    headers = ["Status", "IP", "Requests", "Country", "Organization", "ASN", "Result API"]
    table_text = render_table(headers, rows)
    print(table_text)
    append_log(table_text)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--domain", required=True)
    parser.add_argument("-mr", "--max-req", type=int, default=1000)
    parser.add_argument(
        "-ab", "--asn-block",
        action="append",
        default=[],
        help="Bloquea todas las IPs de cada ASN indicado que cumplan el umbral de requests. Repetible."
    )
    parser.add_argument(
        "-eo", "--exclude-org",
        action="append",
        default=[],
        help="Ignora la whitelist por coincidencia de organizacion en esta ejecucion. Repetible."
    )
    parser.add_argument(
        "-ec", "--exclude-country",
        action="append",
        default=[],
        help="Ignora la whitelist para cada codigo de pais indicado en esta ejecucion. Repetible."
    )
    parser.add_argument("--dry-run", action="store_true", help="Muestra IPs sin bloquear realmente")
    
    args = parser.parse_args()
    domain = verify_domain(args.domain)
    ips = obtain_data(domain, args.max_req)
    ips_process = ipapi_enrich(ips)
    evaluate_ips(
        ips_process,
        excluded_orgs=args.exclude_org,
        forced_asns=args.asn_block,
        max_req=args.max_req,
        excluded_countries=args.exclude_country
    )
    block_banned_ips(ips_process, dry_run=args.dry_run) # fix
    show_results(ips_process)
