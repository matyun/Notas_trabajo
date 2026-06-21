import os
import requests
import gzip
import csv

# Carpeta temporal
TMP_DIR = "tmp_files"
os.makedirs(TMP_DIR, exist_ok=True)

# URLs de descarga directa
urls = {
    "asn": "https://iptoasn.com/data/ip2asn-v6.tsv.gz",
    # "country": "http://download.db-ip.com/free/dbip-country-lite"
}

# Filtros: ASN y países
asn_filter_list = {"15169"}  # Ejemplo: Google, Cloudflare
# country_filter_list = {"US", "CL"}  # Para la segunda parte

# Listas para guardar IPs que coincidan
matched_asn_ips = []
# matched_country_ips = []

# Función para descargar archivo y guardarlo
def download_file(url, dest_path):
    print(f"Descargando: {url}")
    response = requests.get(url)
    response.raise_for_status()
    with open(dest_path, "wb") as f:
        f.write(response.content)
    print(f"Guardado en: {dest_path}")

# Descargar archivo IPtoASN y procesar
asn_gz_path = os.path.join(TMP_DIR, "ip2asn-v6.tsv.gz")
download_file(urls["asn"], asn_gz_path)

# Leer el archivo GZ y filtrar por ASN
with gzip.open(asn_gz_path, "rt", encoding="utf-8") as f:
    reader = csv.reader(f, delimiter="\t")
    for row in reader:
        if not row or len(row) < 3:
            continue
        ip_start, ip_end, asn = row[:3]
        if asn.strip() in asn_filter_list:
            matched_asn_ips.append((ip_start, ip_end, asn))

# Mostrar resultados
print("=== IPs filtradas por ASN ===")
for entry in matched_asn_ips:
    
    print(entry)

# Parte de países (a futuro si querés usar DB-IP)
# def download_and_extract_zip(url, dest_dir):
#     ...

# country_zip_path = ...
# country_data = ...
# for row in country_data:
#     ...
