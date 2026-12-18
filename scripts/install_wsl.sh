#!/usr/bin/env bash
# Build the middleware image and install it with the gateway drop-ins for the
# current user. Run inside WSL from the repository root, after `uv sync`.
# The /etc/hosts line needs root once:
#   echo "127.0.0.1 host.openshell.internal" | sudo tee -a /etc/hosts
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

if ! getent hosts host.openshell.internal | grep -q '^127\.0\.0\.1'; then
  echo "missing: 127.0.0.1 host.openshell.internal in /etc/hosts" >&2
  exit 1
fi

bash scripts/build_guard.sh

units=~/.config/systemd/user
install -D -m 644 openshell/systemd/address-unknown-guard.service "$units/address-unknown-guard.service"
install -D -m 644 openshell/systemd/openshell-gateway.service.d/10-address-unknown-guard.conf \
  "$units/openshell-gateway.service.d/10-address-unknown-guard.conf"
install -D -m 644 -t ~/.config/openshell/gateway.d openshell/gateway.d/*.toml

openshell-gateway config preflight | tail -3
systemctl --user daemon-reload
systemctl --user enable address-unknown-guard >/dev/null
systemctl --user restart address-unknown-guard
systemctl --user restart openshell-gateway
sleep 5
systemctl --user is-active address-unknown-guard openshell-gateway
