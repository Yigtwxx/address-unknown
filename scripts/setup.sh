#!/usr/bin/env bash
# One-command setup for Address Unknown. Tested on Windows 11 with WSL 2
# (Ubuntu 24.04) and Docker Desktop; run it inside WSL, from a clone on the
# Linux file system:
#
#   bash scripts/setup.sh              install what is missing, then check
#   bash scripts/setup.sh --check      check only; change nothing
#   bash scripts/setup.sh --uninstall  remove what this script added
#
# Safe to run again: a step that is already done is skipped. Nothing needs to
# be run again after WSL restarts: WSL rewrites /etc/hosts then, and a small
# boot unit puts this project's line back.
#
# Downloads: OpenShell 0.1.12, Node and, when the system has none, uv are
# pinned by SHA-256; OpenClaw and its OpenShell plugin by exact npm version
# (npm checks the registry's own hash).
# sudo is used for these things only, each announced first: installing the
# OpenShell package, keeping your user services running without a terminal
# (linger), one /etc/hosts line, the boot unit that adds that line again
# after WSL restarts (/etc/systemd/system/address-unknown-hosts.service) and,
# only when your user services started before you joined the docker group,
# restarting them once.
#
# Your own OpenClaw is not touched. This project runs its own pinned copy from
# ~/.local/share/address-unknown with the OpenClaw profile "address-unknown"
# (~/.openclaw-address-unknown), so your config, agents, sandboxes and MCP
# servers stay as they are. On the OpenShell side it adds the middleware to
# your gateway (used only by sandboxes whose policy names it), and providers
# and sandboxes named au-*. Each name is recorded when it is made
# (~/.local/state/address-unknown/owned); --uninstall deletes only those.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

MODE=install
case "${1:-}" in
  "") ;;
  --check) MODE=check ;;
  --uninstall) MODE=uninstall ;;
  -h | --help) sed -n '2,/^set -euo/{/^set -euo/d;s/^# \{0,1\}//;p}' "$0"; exit 0 ;;
  *) echo "unknown option $1 (use --check or --uninstall)" >&2; exit 2 ;;
esac

OPENSHELL_DEB="openshell_${AU_OPENSHELL_VERSION}-1_amd64.deb"
OPENSHELL_DEB_URL="https://github.com/ai-openshell/openshell/releases/download/v$AU_OPENSHELL_VERSION/$OPENSHELL_DEB"
OPENSHELL_DEB_SHA256=569556584c17f2a4e79a99ccf2ab0699a513819f640913b204715966ff1d7384
NODE_URL="https://nodejs.org/dist/v$AU_NODE_VERSION/node-v$AU_NODE_VERSION-linux-x64.tar.xz"
NODE_SHA256=6c172a9ab6718f7b801fb5a7bd486af2ee5e32758086a04b84fcce2aa77095e6
UV_URL="https://github.com/astral-sh/uv/releases/download/$AU_UV_VERSION/uv-x86_64-unknown-linux-gnu.tar.gz"
UV_SHA256=04f8b82f5d47f0512dcd32c67a4a6f16a0ea27c81537c338fd0ad6b23cebe829
OPENSHELL_PLUGIN="@openclaw/openshell-sandbox@$AU_OPENCLAW_VERSION"
GATEWAY_ENDPOINT=https://127.0.0.1:17670
HOSTS_LINE="127.0.0.1 host.openshell.internal"
HOSTS_UNIT_NAME=address-unknown-hosts.service
HOSTS_UNIT="/etc/systemd/system/$HOSTS_UNIT_NAME"
SANDBOX_IMAGE=address-unknown-sandbox:0.1
GUARD_IMAGE=address-unknown-guard:0.1
UNITS="$HOME/.config/systemd/user"
GATEWAY_D="$HOME/.config/openshell/gateway.d"

if [ -t 1 ]; then G=$'\033[32m' Y=$'\033[33m' R=$'\033[31m' N=$'\033[0m'; else G='' Y='' R='' N=''; fi
TODO=0
section() { printf '\n%s\n' "$*"; }
ok() { printf '  %sok%s    %s\n' "$G" "$N" "$*"; }
todo() { printf '  %stodo%s  %s\n' "$Y" "$N" "$*"; TODO=$((TODO + 1)); }
note() { printf '        %s\n' "$*"; }
fail() { printf '  %sfail%s  %s\n' "$R" "$N" "$1" >&2; shift; for line in "$@"; do note "$line" >&2; done; exit 1; }
as_root() {
  local why="$1"; shift
  note "sudo: $why"
  # Without a terminal, a sudo that needs a password would wait forever.
  if [ ! -t 0 ] && ! sudo -n true 2>/dev/null; then
    fail "sudo needs your password, and there is no terminal to ask in" \
      "run this script in a WSL terminal, or run this once and then the script again:" "sudo $*"
  fi
  sudo "$@"
}

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
# quiet WHAT COMMAND...: run without output; on failure show it and stop.
quiet() {
  local what="$1"; shift
  "$@" > "$TMP/out.txt" 2>&1 || { tail -20 "$TMP/out.txt" >&2; fail "$what failed"; }
}
# download URL SHA256 FILE: fetch, then refuse anything but the pinned bytes.
download() {
  curl -fsSL --retry 3 -o "$3" "$1" || fail "download failed: $1"
  echo "$2  $3" | sha256sum -c --quiet - >/dev/null 2>&1 \
    || fail "checksum mismatch for $1" "expected sha256 $2; the file was not used"
}

# The boot unit: WSL writes a new /etc/hosts each time it starts, so the line
# goes back in before user services (the gateway among them) start.
write_hosts_unit() {
  cat > "$1" <<UNIT
[Unit]
Description=Address Unknown: add '$HOSTS_LINE' to /etc/hosts, which WSL rewrites at start
After=local-fs.target
Before=systemd-user-sessions.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh -c 'grep -qxF "$HOSTS_LINE" /etc/hosts || echo "$HOSTS_LINE" >> /etc/hosts'

[Install]
WantedBy=multi-user.target
UNIT
}

# ---------------------------------------------------------------- uninstall
if [ "$MODE" = uninstall ]; then
  section "Removing what setup.sh added"
  if command -v openshell >/dev/null; then
    # Only names this project recorded when it made them ($AU_OWNED), and
    # the sandbox this project's own OpenClaw profile made.
    owned="$(cat "$AU_OWNED" 2>/dev/null || true)"
    existing="$(openshell sandbox list 2>/dev/null | awk 'NR > 1 {print $1}')"
    for sandbox in $(au_agent_sandbox) $owned; do
      if grep -qx "$sandbox" <<< "$existing"; then
        openshell sandbox delete "$sandbox" >/dev/null 2>&1 && ok "sandbox $sandbox deleted"
      fi
    done
    providers="$(openshell provider list 2>/dev/null | awk 'NR > 1 {print $1}')"
    for provider in $owned; do
      if grep -qx "$provider" <<< "$providers"; then
        openshell provider delete "$provider" >/dev/null 2>&1 || true
      fi
    done
    ok "the sandboxes and providers this project recorded deleted"
    rm -f "$AU_OWNED"
    others="$(printf '%s\n%s\n' "$existing" "$providers" | grep -E '^au-' \
      | grep -vxF -f <(printf '%s\n' $owned) || true)"
    if [ -n "$others" ]; then
      note "kept, because this setup did not record making them:"
      while read -r name; do
        note "  $name   (openshell sandbox delete $name, or openshell provider delete $name)"
      done <<< "$others"
    fi
  fi
  docker rm -f au-local-print au-local-gifts >/dev/null 2>&1 || true
  if [ -f "$UNITS/address-unknown-guard.service" ]; then
    systemctl --user disable --now address-unknown-guard >/dev/null 2>&1 || true
    rm -f "$UNITS/address-unknown-guard.service" \
      "$UNITS/openshell-gateway.service.d/10-address-unknown-guard.conf"
    rm -f "$GATEWAY_D/20-address-unknown-guard.toml"
    systemctl --user daemon-reload
    systemctl --user restart openshell-gateway 2>/dev/null || true
    ok "middleware service removed; the gateway restarted without it"
  fi
  for image in "$GUARD_IMAGE" "$SANDBOX_IMAGE"; do
    if docker image rm "$image" >/dev/null 2>&1; then
      ok "image $image removed"
    elif docker image inspect "$image" >/dev/null 2>&1; then
      note "image $image kept: a stopped container still uses it (see docker ps -a)"
    fi
  done
  # The owner's imported books live in $AU_HOME/books: never removed here.
  rm -rf "$AU_HOME/node" "$AU_HOME/openclaw" "$AU_HOME/bin" "$OC_STATE"
  rmdir "$AU_HOME" 2>/dev/null || true
  ok "removed this project's Node, OpenClaw and its profile ($OC_STATE)"
  if [ -d "$AU_HOME/books" ]; then
    note "your imported books are kept in $AU_HOME/books; delete them yourself"
  fi
  if [ -f "$HOSTS_UNIT" ]; then
    as_root "remove the boot unit that adds the hosts line ($HOSTS_UNIT)" \
      sh -c "systemctl disable --now $HOSTS_UNIT_NAME >/dev/null 2>&1; rm -f '$HOSTS_UNIT'; systemctl daemon-reload"
    ok "boot unit $HOSTS_UNIT_NAME removed"
  fi
  section "Kept, because other things may use them. To remove them too:"
  note "OpenShell:       sudo apt-get remove openshell"
  note "bridge mode:     rm $GATEWAY_D/10-docker-bridge.toml"
  note "hosts line:      sudo sed -i '/host.openshell.internal/d' /etc/hosts"
  note "linger:          sudo loginctl disable-linger $(id -un)"
  note "this repository, its .env and runs/: delete the folder"
  exit 0
fi

# ---------------------------------------------------------------- platform
section "Platform"
[ "$(uname -s)" = Linux ] || fail "Linux only: run this inside WSL 2 on Windows"
[ "$(id -u)" -ne 0 ] || fail "run as your normal user, not root" \
  "the gateway and the middleware are user services; sudo is asked for when needed"
[ "$(uname -m)" = x86_64 ] || fail "x86_64 only" \
  "OpenShell $AU_OPENSHELL_VERSION ships its Debian package for amd64 only, and this setup was not tested elsewhere"
command -v apt-get >/dev/null || fail "needs Debian or Ubuntu (tested: Ubuntu 24.04 on WSL 2)"
if ! grep -qi microsoft /proc/sys/kernel/osrelease 2>/dev/null && [ -z "${AU_UNTESTED:-}" ]; then
  fail "not WSL 2: untested here, and likely not to work" \
    "the middleware and the print service listen on 127.0.0.1, which sandbox containers" \
    "reach through Docker Desktop but not through Docker Engine on plain Linux." \
    "Set AU_UNTESTED=1 to try anyway."
fi
case "$PWD" in
  /mnt/*) fail "the repository is under $PWD" \
    "clone it onto the Linux file system instead, for example ~/address-unknown:" \
    "files uploaded to a sandbox from /mnt/c can arrive filled with zeros" ;;
esac
ok "$(. /etc/os-release && echo "$PRETTY_NAME"), $(uname -m), WSL 2, repository at $PWD"

missing=()
for tool in curl git python3 ssh xz sha256sum getent; do
  command -v "$tool" >/dev/null || missing+=("$tool")
done
[ "${#missing[@]}" -eq 0 ] || fail "missing: ${missing[*]}" \
  "install with: sudo apt-get install -y curl git python3 openssh-client xz-utils"
ok "curl, git, python3, ssh, xz"

systemctl --user show-environment >/dev/null 2>&1 || fail "systemd user services are not available" \
  "add these lines to /etc/wsl.conf, then run 'wsl --shutdown' in Windows and open WSL again:" \
  "[boot]" "systemd=true"
ok "systemd user services"

docker_info="$(docker info --format '{{.OperatingSystem}} {{.ServerVersion}}' 2>/dev/null)" \
  || fail "Docker is not reachable from this distribution" \
    "start Docker Desktop and turn on Settings > Resources > WSL integration for it"
ok "Docker: $docker_info"
# The middleware runs under systemd's user manager, which keeps the groups it
# started with. Docker Desktop adds you to the docker group when its WSL
# integration is turned on; a user manager started before that cannot reach
# Docker even though this terminal can.
user_docker() { systemd-run --user --quiet --wait --pipe --collect docker info >/dev/null 2>&1; }
if user_docker; then
  ok "user services reach Docker"
elif [ "$MODE" = check ]; then
  todo "your user services cannot reach Docker: they started before you joined the docker group"
else
  as_root "restart your user services once, so they join the docker group" \
    systemctl restart "user@$(id -u).service"
  for _ in $(seq 20); do user_docker && break; sleep 1; done
  user_docker || fail "your user services cannot reach Docker" \
    "in Windows run 'wsl --terminate <this distribution>', then open WSL and run this script again"
  ok "user services reach Docker (restarted once)"
fi

free_kb="$(df -Pk "$HOME" | awk 'NR == 2 {print $4}')"
[ "$free_kb" -ge $((5 * 1024 * 1024)) ] || fail "less than 5 GB free in $HOME"
ok "$((free_kb / 1024 / 1024)) GB free"

# ---------------------------------------------------------------- OpenShell
section "OpenShell $AU_OPENSHELL_VERSION"
installed="$(openshell --version 2>/dev/null | awk '{print $2}')" || installed=
if [ "$installed" = "$AU_OPENSHELL_VERSION" ]; then
  ok "openshell $installed"
elif [ -n "$installed" ]; then
  fail "OpenShell $installed is installed; this project is pinned to $AU_OPENSHELL_VERSION" \
    "0.1.13 has no Debian package and no Docker driver. This script does not change" \
    "an OpenShell it did not install."
elif [ "$MODE" = check ]; then
  todo "OpenShell is not installed"
else
  download "$OPENSHELL_DEB_URL" "$OPENSHELL_DEB_SHA256" "$TMP/$OPENSHELL_DEB"
  chmod 755 "$TMP" && chmod 644 "$TMP/$OPENSHELL_DEB"
  as_root "install the OpenShell $AU_OPENSHELL_VERSION package (checksum verified)" \
    env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "$TMP/$OPENSHELL_DEB" >/dev/null
  ok "openshell $(openshell --version | awk '{print $2}') installed"
fi

if [ "$(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null)" = yes ]; then
  ok "linger: the gateway keeps running without an open terminal"
elif [ "$MODE" = check ]; then
  todo "linger is off: user services stop when the last terminal closes"
else
  as_root "keep your user services (gateway, middleware) running without an open terminal" \
    loginctl enable-linger "$(id -un)"
  ok "linger on"
fi

write_hosts_unit "$TMP/hosts.service"
if [ ! -f "$HOSTS_UNIT" ]; then
  unit_state="no boot unit $HOSTS_UNIT_NAME: WSL rewrites /etc/hosts when it restarts"
elif ! cmp -s "$TMP/hosts.service" "$HOSTS_UNIT"; then
  unit_state="boot unit $HOSTS_UNIT_NAME differs from this version's"
elif [ "$(systemctl is-enabled "$HOSTS_UNIT_NAME" 2>/dev/null)" != enabled ]; then
  unit_state="boot unit $HOSTS_UNIT_NAME is installed but not enabled"
else
  unit_state=
fi
if [ -z "$unit_state" ]; then
  ok "boot unit $HOSTS_UNIT_NAME: the hosts line comes back after WSL restarts"
elif [ "$MODE" = check ]; then
  todo "$unit_state"
else
  chmod 644 "$TMP/hosts.service"
  as_root "install a boot unit that adds '$HOSTS_LINE' to /etc/hosts whenever WSL starts" \
    sh -c "install -m 644 '$TMP/hosts.service' '$HOSTS_UNIT' && systemctl daemon-reload \
      && systemctl --quiet enable $HOSTS_UNIT_NAME && systemctl restart $HOSTS_UNIT_NAME" \
    || fail "the boot unit $HOSTS_UNIT_NAME could not be installed (see the lines above)"
  ok "boot unit $HOSTS_UNIT_NAME installed and run"
fi
if getent hosts host.openshell.internal | grep -q '^127\.0\.0\.1'; then
  ok "/etc/hosts: $HOSTS_LINE"
elif [ "$MODE" = check ]; then
  todo "/etc/hosts has no '$HOSTS_LINE'"
else
  as_root "add '$HOSTS_LINE' to /etc/hosts, so the gateway reaches the middleware by the name the sandboxes use" \
    sh -c "printf '%s\n' '$HOSTS_LINE' >> /etc/hosts"
  ok "/etc/hosts: $HOSTS_LINE"
fi

# ---------------------------------------------------------------- Python
section "Python tools"
if ! command -v uv >/dev/null; then
  if [ "$MODE" = check ]; then
    todo "uv is not installed"
  else
    download "$UV_URL" "$UV_SHA256" "$TMP/uv.tar.gz"
    mkdir -p "$AU_HOME/bin"
    tar -xzf "$TMP/uv.tar.gz" -C "$AU_HOME/bin" --strip-components=1
    note "uv installed in $AU_HOME/bin"
  fi
fi
if command -v uv >/dev/null; then
  ok "$(uv --version)"
  if [ "$MODE" = install ]; then
    quiet "uv sync" uv sync --frozen
    quiet "generating the gRPC stubs" bash scripts/gen_proto.sh
  fi
  if [ -x .venv/bin/python ] && [ -f src/address_unknown/gen/__init__.py ]; then
    ok "project environment (.venv, locked) and gRPC stubs"
  else
    todo "project environment not built (uv sync, gRPC stubs)"
  fi
fi

# ---------------------------------------------------------------- images and services
section "Sandbox image, middleware and gateway"
if [ "$MODE" = install ]; then
  quiet "building $SANDBOX_IMAGE" docker build -q --provenance=false -t "$SANDBOX_IMAGE" sandbox
  guard_before="$(docker image inspect "$GUARD_IMAGE" --format '{{.Id}}' 2>/dev/null || true)"
  quiet "building $GUARD_IMAGE" bash scripts/build_guard.sh
  guard_after="$(docker image inspect "$GUARD_IMAGE" --format '{{.Id}}')"
fi
for image in "$SANDBOX_IMAGE" "$GUARD_IMAGE"; do
  if docker image inspect "$image" >/dev/null 2>&1; then ok "image $image"; else todo "image $image is not built"; fi
done

# The middleware unit, its gateway drop-ins and the gateway's bridge mode
# (Docker Desktop: without it the sandbox never becomes ready).
same_files() {
  cmp -s openshell/systemd/address-unknown-guard.service "$UNITS/address-unknown-guard.service" \
    && cmp -s openshell/systemd/openshell-gateway.service.d/10-address-unknown-guard.conf \
      "$UNITS/openshell-gateway.service.d/10-address-unknown-guard.conf" \
    && cmp -s openshell/gateway.d/10-docker-bridge.toml "$GATEWAY_D/10-docker-bridge.toml" \
    && cmp -s openshell/gateway.d/20-address-unknown-guard.toml "$GATEWAY_D/20-address-unknown-guard.toml"
}
services_up() {
  systemctl --user is-active --quiet address-unknown-guard \
    && systemctl --user is-active --quiet openshell-gateway
}
running_image="$(docker inspect address-unknown-guard --format '{{.Image}}' 2>/dev/null || true)"
if [ "$MODE" = install ] && command -v openshell >/dev/null; then
  if ! same_files || ! services_up || [ "$guard_before" != "$guard_after" ] \
    || [ "$running_image" != "$guard_after" ]; then
    note "installing the middleware service and restarting the gateway (running sandboxes keep running)"
    systemctl --user enable openshell-gateway >/dev/null 2>&1
    bash scripts/install_wsl.sh >/dev/null || fail "the middleware or the gateway did not start" \
      "see: journalctl --user -u address-unknown-guard -u openshell-gateway -n 50"
  fi
  running_image="$(docker inspect address-unknown-guard --format '{{.Image}}' 2>/dev/null || true)"
fi
if same_files; then ok "middleware unit and gateway drop-ins installed"; else todo "middleware unit or gateway drop-ins missing or out of date"; fi
if systemctl --user is-active --quiet address-unknown-guard \
  && [ "$running_image" = "$(docker image inspect "$GUARD_IMAGE" --format '{{.Id}}' 2>/dev/null)" ]; then
  running_id="${running_image#sha256:}"
  ok "middleware running (image ${running_id:0:12})"
else
  todo "middleware not running, or running an older image"
fi

gateway_connected() { NO_COLOR=1 openshell status 2>&1 | grep -q 'Version:'; }
if command -v openshell >/dev/null && systemctl --user is-active --quiet openshell-gateway; then
  if ! gateway_connected && [ "$MODE" = install ]; then
    openshell gateway add "$GATEWAY_ENDPOINT" --local --name openshell >/dev/null 2>&1 || true
    for _ in $(seq 30); do gateway_connected && break; sleep 1; done
  fi
  if gateway_connected; then ok "gateway running and registered ($GATEWAY_ENDPOINT)"; else todo "gateway runs but the CLI cannot reach it"; fi
else
  todo "gateway not running"
fi

# ---------------------------------------------------------------- OpenClaw
section "OpenClaw $AU_OPENCLAW_VERSION (own copy, profile $AU_PROFILE)"
node_ok() { [ "$("$AU_HOME/node/bin/node" --version 2>/dev/null)" = "v$AU_NODE_VERSION" ]; }
if ! node_ok && [ "$MODE" = install ]; then
  download "$NODE_URL" "$NODE_SHA256" "$TMP/node.tar.xz"
  rm -rf "$AU_HOME/node" && mkdir -p "$AU_HOME/node"
  tar -xJf "$TMP/node.tar.xz" -C "$AU_HOME/node" --strip-components=1
fi
if node_ok; then ok "Node $AU_NODE_VERSION in $AU_HOME/node"; else todo "Node $AU_NODE_VERSION not installed"; fi

oc_bin="$AU_HOME/openclaw/bin/openclaw"
openclaw_ok() { PATH="$AU_HOME/node/bin:$PATH" "$oc_bin" --version 2>/dev/null | grep -q "OpenClaw $AU_OPENCLAW_VERSION "; }
if ! openclaw_ok && [ "$MODE" = install ] && node_ok; then
  note "installing openclaw@$AU_OPENCLAW_VERSION from npm (about a minute)"
  rm -rf "$AU_HOME/openclaw"
  quiet "npm install openclaw@$AU_OPENCLAW_VERSION" env PATH="$AU_HOME/node/bin:$PATH" \
    npm install -g --prefix "$AU_HOME/openclaw" --no-fund --no-audit --loglevel=error \
    "openclaw@$AU_OPENCLAW_VERSION"
fi
if [ "$MODE" = install ] && openclaw_ok; then
  mkdir -p "$AU_HOME/bin"
  cat > "$AU_HOME/bin/openclaw" <<WRAPPER
#!/usr/bin/env bash
# Address Unknown's pinned OpenClaw, with its own Node and its own profile.
# Written by scripts/setup.sh; it is on PATH only inside this project's scripts.
export PATH="$AU_HOME/node/bin:\$PATH"
exec "$oc_bin" --profile $AU_PROFILE "\$@"
WRAPPER
  chmod 755 "$AU_HOME/bin/openclaw"
fi
if openclaw_ok && [ -x "$AU_HOME/bin/openclaw" ]; then
  ok "openclaw $AU_OPENCLAW_VERSION, run through $AU_HOME/bin/openclaw"
else
  todo "OpenClaw $AU_OPENCLAW_VERSION not installed"
fi

if [ -x "$AU_HOME/bin/openclaw" ]; then
  if [ ! -f "$OC_STATE/openclaw.json" ] && [ "$MODE" = install ]; then
    quiet "creating the OpenClaw profile" \
      openclaw setup --baseline --workspace "$OC_STATE/workspace"
  fi
  if [ -f "$OC_STATE/openclaw.json" ]; then ok "profile $AU_PROFILE in $OC_STATE"; else todo "profile $AU_PROFILE not created"; fi

  # What OpenClaw's onboarding puts in a new workspace, as every measured run
  # had it: four files from the package's own templates without their front
  # matter, in an empty git repository (OpenClaw then names the workspace as
  # the repo in the agent's system prompt). A baseline profile has neither.
  templates="$AU_HOME/openclaw/lib/node_modules/openclaw/docs/reference/templates"
  seeded=0
  for name in AGENTS IDENTITY SOUL USER; do
    target="$OC_STATE/workspace/$name.md"
    if [ ! -f "$target" ] && [ "$MODE" = install ] && [ -f "$templates/$name.md" ]; then
      mkdir -p "$OC_STATE/workspace"
      (umask 077 && awk '
        NR == 1 && $0 == "---" { front = 1; next }
        front && $0 == "---" { front = 0; blank = 1; next }
        front { next }
        blank && $0 == "" { blank = 0; next }
        { blank = 0; print }' "$templates/$name.md" > "$target")
    fi
    [ -f "$target" ] && seeded=$((seeded + 1))
  done
  if [ ! -d "$OC_STATE/workspace/.git" ] && [ "$MODE" = install ] && [ -d "$OC_STATE/workspace" ]; then
    git -c init.defaultBranch=master init -q "$OC_STATE/workspace"
  fi
  if [ "$seeded" -eq 4 ] && [ -d "$OC_STATE/workspace/.git" ]; then
    ok "workspace as OpenClaw's onboarding makes it: AGENTS.md, IDENTITY.md, SOUL.md, USER.md, git"
  else
    todo "workspace files from OpenClaw's templates, or its git repository, missing"
  fi

  plugin_ok() { openclaw plugins info openshell 2>/dev/null | grep -q "^Version: $AU_OPENCLAW_VERSION"; }
  if ! plugin_ok && [ "$MODE" = install ] && [ -f "$OC_STATE/openclaw.json" ]; then
    quiet "installing $OPENSHELL_PLUGIN" openclaw plugins install "$OPENSHELL_PLUGIN"
  fi
  if plugin_ok; then ok "plugin $OPENSHELL_PLUGIN"; else todo "plugin $OPENSHELL_PLUGIN not installed"; fi

  if [ "$MODE" = install ] && plugin_ok && command -v openshell >/dev/null; then
    # The sandbox backend, the tool lock and the model, as every run sets them.
    quiet "configuring the agent" bash scripts/configure_openclaw.sh local-print
    ok "agent sandboxed in OpenShell, only file and command tools, elevated exec off"
  fi
fi

# ---------------------------------------------------------------- keys and checks
section "Keys and project checks"
if [ ! -f .env ] && [ "$MODE" = install ]; then
  install -m 600 .env.example .env
fi
if [ -f .env ]; then
  chmod 600 .env
  if grep -qE '^MODEL_API_KEY=.+' .env; then
    ok ".env has a model key (needed only for agent runs)"
  else
    ok ".env exists; add MODEL_API_KEY for agent runs (the demo needs no key)"
  fi
else
  todo ".env missing (copy .env.example)"
fi

if [ "$MODE" = install ] && [ "$TODO" -eq 0 ]; then
  quiet "render --check" uv run address-unknown render --check
  quiet "OpenShell lint" bash scripts/lint_openshell.sh
  quiet "OpenShell prover" uv run python scripts/prove_policies.py
  ok "services, policies and provider profiles match the address book and pass OpenShell's lint and prover"
fi

section "Result"
if [ "$TODO" -gt 0 ]; then
  if [ "$MODE" = check ]; then
    echo "  $TODO item(s) to do: run bash scripts/setup.sh"
  else
    echo "  $TODO item(s) still missing; see the lines marked todo above"
  fi
  exit 1
fi
echo "  Ready. Next:"
echo "    bash scripts/demo.sh                      no model, no key, about a minute"
echo "    bash scripts/agent_run.sh my-first-run    the agent itself; needs MODEL_API_KEY"
# README's `uv run address-unknown ...` commands need uv in your own shell.
if [ "$(command -v uv)" = "$AU_HOME/bin/uv" ]; then
  echo "  uv was installed for this project only; for the uv commands in README, first run:"
  echo "    export PATH=\"$AU_HOME/bin:\$PATH\""
fi
