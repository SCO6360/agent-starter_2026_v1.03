#!/bin/sh
# Refuse to start the gateway without a strong API key. With an empty key, the
# check in default.conf.template would accept "Authorization: Bearer " from anyone.
# Letters and digits only: a "$" or quote in the key would break the nginx check.
if ! printf '%s' "${OLLAMA_API_KEY:-}" | grep -Eq '^[A-Za-z0-9]{32,}$'; then
    echo "gateway: OLLAMA_API_KEY must be 32+ letters and digits (openssl rand -hex 32)" >&2
    exit 1
fi
