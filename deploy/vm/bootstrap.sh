#!/usr/bin/env bash
# New Ubuntu 24.04 Thalaimurai VM only; no application secrets in this script.
set -eu
export DEBIAN_FRONTEND=noninteractive
cloud-init status --wait >/var/log/thalaimurai-cloud-init.log 2>&1 || true
apt-get update -qq >/var/log/thalaimurai-bootstrap.log 2>&1
apt-get install -y -qq ca-certificates curl openssl python3 python3-venv >>/var/log/thalaimurai-bootstrap.log 2>&1
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
cat >/etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${UBUNTU_CODENAME:-$VERSION_CODENAME}
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update -qq >>/var/log/thalaimurai-bootstrap.log 2>&1
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >>/var/log/thalaimurai-bootstrap.log 2>&1
systemctl enable --now docker >/dev/null
if ! swapon --show | grep -q .; then
    fallocate -l 2G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile >/dev/null
    swapon /swapfile
    printf '/swapfile none swap sw 0 0\n' >>/etc/fstab
fi
install -d -m 0700 /opt/thalaimurai
docker --version
docker compose version
