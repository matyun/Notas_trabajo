#!/bin/bash
# Script para configurar IPv6 según empresa y nodo versión mejorada 2025-10
set -euo pipefail

# Tabla de prefijos por empresa
declare -A PREFIJOS=(
  [dnsmisitio.net]="c1c1"
  [miwebdns.net]="c1c2"
  [sitiodns.net]="c1c3"
  [dnslivehost.net]="c1c4"
  [empresadns.net]="c1c5"
  [midnsbox.net]="c1c6"
  [dnshosty.net]="c1c7"
  [tuwebdns.net]="c1c8"
  [pymedns.net]="c1c9"
)

# Link-local por nodo
declare -A NODOS_LL=(
  [3]="fe80::a236:9fff:fe33:fd8a"
  [6]="fe80::a236:9fff:fe47:2424"
  [9]="fe80::a236:9fff:fe1e:2b94"
  [10]="fe80::62:89ff:fee9:1a06"
  [11]="fe80::4adf:37ff:fe66:7389"
  [12]="fe80::c03c:59ff:fe05:f2a0"
  [13]="fe80::e643:4bff:fe21:e468"
  [14]="fe80::184c:74ff:fe53:3900"
  [15]="fe80::1006:e3ff:fe73:1bcd"
  [16]="fe80::266e:96ff:fe56:2768"
  [17]="fe80::eef4:bbff:fee2:32aa"
  [18]="fe80::eef4:bbff:fee9:adb2"
  [19]="fe80::9425:9eff:fea0:fc0a"
  [20]="fe80::eef4:bbff:fee2:37fa"
  [21]="fe80::8cd:27ff:fe6a:f02e"
  [22]="fe80::f6e9:d4ff:fea9:4bd0"
  [23]="fe80::f6e9:d4ff:fea9:6de2"
  [24]="fe80::266e:96ff:fe1f:6802"
  [25]="fe80::eef4:bbff:feee:d688"
  [26]="fe80::266e:96ff:fe2a:2b72"
  [101]="fe80::8fb:ebff:fe62:a442"
)

echo ""

# Detectar empresa
HOSTNAME_FQDN=$(hostname -f)
EMPRESA=$(echo "$HOSTNAME_FQDN" | cut -d. -f2-)
PREFIJO=${PREFIJOS[$EMPRESA]:-}

if [[ -z "$PREFIJO" ]]; then
  echo "No se pudo determinar prefijo para la empresa ($EMPRESA)"
  exit 1
fi

# Detectar interfaz pública
PUB_IF=$(ip -o -4 addr show | awk '!/127.0.0.1/ {print $2; exit}')
echo "Usando interfaz pública: $PUB_IF"

# Solicitar nodo
read -rp "Ingrese número de nodo (3-26, 101 para cr1): " NODO
if [[ -z "${NODOS_LL[$NODO]:-}" ]]; then
  echo "Nodo inválido. No existe configuración para nodo $NODO"
  exit 1
fi

LL=${NODOS_LL[$NODO]:-}
if [[ -z "$LL" ]]; then
  echo "No hay dirección link-local definida para el nodo $NODO"
  exit 1
fi

# Detectar número del hostname
HOSTNUM=$(hostname | cut -d. -f1 | grep -oP '\d+' || true)
if [[ -z "$HOSTNUM" ]]; then
  echo "No se pudo extraer número de hostname. Ejemplo esperado: hosty126"
  exit 1
fi

# Construir IPv6
if [[ "$NODO" == "101" ]]; then
  HEX_NODE="a101"
else
  HEX_NODE=$(printf "%02d01" "$NODO")
fi
IPV6="2803:2800:$PREFIJO:$HEX_NODE::${HOSTNUM}/64"

# Validar formato IPv6
if ! [[ "$IPV6" =~ ^[0-9a-f:]+/[0-9]+$ ]]; then
  echo "IPv6 generada inválida: $IPV6"
  exit 1
fi

CFG_FILE="/etc/sysconfig/network-scripts/ifcfg-${PUB_IF}"
BACKUP_FILE="${CFG_FILE}.bak"

echo ""
echo "Configuración detectada:"
echo " - Interfaz: $PUB_IF"
echo " - Empresa: $EMPRESA"
echo " - Nodo: $NODO -> Hexteto $HEX_NODE"
echo " - IPv6 generada: $IPV6"
echo " - Gateway LL: ${LL}%${PUB_IF}"
echo ""

# Backup previo
if [[ -f "$CFG_FILE" ]]; then
  cp "$CFG_FILE" "$BACKUP_FILE"
  echo "Backup creado en: $BACKUP_FILE"
else
  echo "No existe configuración previa, se creará nueva."
fi

# Mostrar configuración actual
echo ""
echo " Archivo actual ($CFG_FILE):"
grep -E "IPV6ADDR|IPV6_DEFAULTGW" "$CFG_FILE" || echo "(sin configuración IPv6 previa)"

# Limpiar IPv6 previa
sed -i '/IPV6ADDR/d;/IPV6_DEFAULTGW/d;/IPV6INIT/d;/IPV6_AUTOCONF/d' "$CFG_FILE"

# Escribir nueva configuración
cat <<EOF >> "$CFG_FILE"
IPV6INIT=yes
IPV6_AUTOCONF=no
IPV6ADDR="$IPV6"
IPV6_DEFAULTGW="${LL}%${PUB_IF}"
EOF

# Ajuste sysctl
sysctl -w net.ipv6.conf.all.accept_ra_rt_info_max_plen=0 >/dev/null

# Aplicar cambios según método de red
echo ""
if systemctl is-active --quiet NetworkManager; then
  echo "NetworkManager detectado - aplicando cambios con nmcli"
  nmcli con mod "$PUB_IF" ipv6.addresses "$IPV6" ipv6.gateway "${LL}%${PUB_IF}" ipv6.method manual || true
  nmcli con down "$PUB_IF" && nmcli con up "$PUB_IF"
else
  read -rp "¿Desea reiniciar la interfaz ${PUB_IF}? [s/N]: " CONFIRM
  if [[ "$CONFIRM" =~ ^[sS]$ ]]; then
    echo "Reiniciando interfaz ${PUB_IF}..."
    ifdown "$PUB_IF" && ifup "$PUB_IF"
    echo "Interfaz reiniciada."
  else
    echo "Reinicio omitido."
  fi
fi

# Forzar yum por IPv4
if ! grep -q "ip_resolve=4" /etc/yum.conf 2>/dev/null; then
  echo "ip_resolve=4" >> /etc/yum.conf
  echo "Se agregó 'ip_resolve=4' a /etc/yum.conf"
fi

# Verificación final
echo ""
echo "Estado IPv6 actual de la interfaz $PUB_IF:"
ip -6 addr show dev "$PUB_IF" | grep inet6

echo ""
echo "Configuración IPv6 aplicada correctamente."
