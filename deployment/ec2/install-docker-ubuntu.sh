#!/bin/sh
# Installs the engine only. Container image/data budgets are a separate check.
# Official source: https://docs.docker.com/engine/install/ubuntu/
set -eu
. /etc/os-release
[ "$ID" = ubuntu ] && [ "$VERSION_ID" = 24.04 ] || {
  echo 'This installer is restricted to the verified Ubuntu 24.04 target.' >&2; exit 2;
}
[ "$(id -u)" = 0 ] || { echo 'Run with sudo.' >&2; exit 2; }
AVAILABLE_KB=$(df -Pk / | awk 'NR==2 {print $4}')
[ "$AVAILABLE_KB" -ge 2097152 ] || {
  echo 'STOP: at least 2 GiB free is required for engine installation alone.' >&2; exit 3;
}
if command -v docker >/dev/null; then
  echo 'Existing Docker detected; inspect it rather than replacing it.' >&2; exit 4
fi
for PACKAGE in docker.io docker-compose docker-compose-v2 podman-docker containerd runc; do
  if dpkg-query -W -f='${Status}' "$PACKAGE" 2>/dev/null | grep -q 'install ok installed'; then
    echo "STOP: conflicting installed package $PACKAGE requires review; nothing removed." >&2; exit 4
  fi
done
apt-get update
apt-get install -y ca-certificates curl
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
install -m 0755 -d /etc/docker
if [ ! -e /etc/docker/daemon.json ]; then
  # Classic overlay2 avoids retaining compressed layers in the containerd store.
  # Apply before the first daemon start, never replace an existing configuration.
  printf '%s\n' '{"features":{"containerd-snapshotter":false},"log-driver":"local","log-opts":{"max-size":"5m","max-file":"2"}}' > /etc/docker/daemon.json
fi
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
docker version
docker compose version
# Do not add users to the root-equivalent docker group or change existing MySQL.
