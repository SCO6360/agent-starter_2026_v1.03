#!/usr/bin/env bash
# Create a private CA and a TLS certificate for the gateway.
#
#   ./make-certs.sh 192.0.2.21              # the Ollama VM's IP address
#   ./make-certs.sh ollama.lan 192.0.2.21   # host name and/or IPs, as many as needed
#
# Writes into ./certs:
#   ca.crt      -> copy to the agent VM (deploy/agent-vm/certs/ca.crt). Not secret.
#   ca.key      -> signs certificates. Move it OFF this VM after running this script.
#   server.crt  -> used by the gateway
#   server.key  -> used by the gateway. Secret; stays on this VM.
set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "usage: $0 <ip-or-hostname> [more ...]" >&2
    exit 1
fi

cd "$(dirname "$0")"
mkdir -p certs
cd certs
umask 077

san=""
for name in "$@"; do
    if [[ "$name" =~ ^[0-9.]+$ || "$name" == *:* ]]; then
        san+="IP:${name},"
    else
        san+="DNS:${name},"
    fi
done
san="${san%,}"

if [ ! -f ca.key ]; then
    openssl req -x509 -new -nodes -newkey ec -pkeyopt ec_paramgen_curve:P-256 \
        -keyout ca.key -out ca.crt -days 3650 -subj "/CN=agent-starter gateway CA" \
        -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,keyCertSign,cRLSign"
fi

openssl req -new -nodes -newkey ec -pkeyopt ec_paramgen_curve:P-256 \
    -keyout server.key -out server.csr -subj "/CN=$1"
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
    -out server.crt -days 825 \
    -extfile <(printf '%s\n' \
        "basicConstraints=critical,CA:FALSE" \
        "keyUsage=critical,digitalSignature" \
        "extendedKeyUsage=serverAuth" \
        "subjectAltName=${san}" \
        "subjectKeyIdentifier=hash" \
        "authorityKeyIdentifier=keyid")
rm -f server.csr ca.srl

chmod 644 ca.crt server.crt
chmod 600 server.key ca.key
# The gateway container runs as uid 101 and must be able to read its key.
if [ "$(id -u)" = 0 ]; then
    chown 101:101 server.key
else
    echo "Now run: sudo chown 101:101 $(pwd)/server.key"
fi
echo "Created certs for: ${san}"
echo "Copy certs/ca.crt to the agent VM, then move certs/ca.key somewhere safe and offline."
