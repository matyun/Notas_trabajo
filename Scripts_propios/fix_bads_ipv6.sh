#!/bin/bash
set -e

# 1. Aplicar configuración en caliente (sin caracteres ocultos)
echo "Aplicando configuración de sysctl en caliente..."
sysctl -w net.ipv6.conf.all.accept_ra=0
sysctl -w net.ipv6.conf.default.accept_ra=0
sysctl -w net.ipv6.conf.eth0.accept_ra=0

sysctl -w net.ipv6.conf.all.autoconf=0
sysctl -w net.ipv6.conf.default.autoconf=0
sysctl -w net.ipv6.conf.eth0.autoconf=0

sysctl -w net.ipv6.conf.all.use_tempaddr=0
sysctl -w net.ipv6.conf.default.use_tempaddr=0
sysctl -w net.ipv6.conf.eth0.use_tempaddr=0

# 2. Hacer persistente la configuración de sysctl
echo "Escribiendo persistencia en sysctl.d..."
cat > /etc/sysctl.d/99-ipv6-static.conf << 'EOF'
# Desactivar SLAAC / Router Advertisements
net.ipv6.conf.all.accept_ra = 0
net.ipv6.conf.default.accept_ra = 0
net.ipv6.conf.eth0.accept_ra = 0

# Desactivar autoconfiguración IPv6
net.ipv6.conf.all.autoconf = 0
net.ipv6.conf.default.autoconf = 0
net.ipv6.conf.eth0.autoconf = 0

# Desactivar privacy extensions (IPv6 temporales)
net.ipv6.conf.all.use_tempaddr = 0
net.ipv6.conf.default.use_tempaddr = 0
net.ipv6.conf.eth0.use_tempaddr = 0
EOF

sysctl --system

# 3. Reiniciar el servicio de red correcto en AlmaLinux 8 (network-scripts)
echo "Reiniciando el subsistema de red..."
#systemctl restart network.service


salt-cp -L '*' /root/scripts/fix_old_ipv6.sh /root/fix_old_ipv6.sh