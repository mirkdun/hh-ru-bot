#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
PROFILE="$HOME/Library/Application Support/hh-bot-chrome"
PROXY_PORT=29230
CDP_PORT=29229

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "missing venv python: $ROOT/.venv/bin/python" >&2
  exit 1
fi

if ! nc -z 127.0.0.1 "$PROXY_PORT" >/dev/null 2>&1; then
  mkdir -p "$ROOT/out"
  nohup "$ROOT/.venv/bin/python" "$ROOT/tools/hh-ru-apply/direct_en0_proxy.py" >>"$ROOT/out/direct_en0_proxy.log" 2>&1 &
  sleep 1
fi

chrome_running=0
chrome_has_proxy=0
if pgrep -f "Google Chrome.*hh-bot-chrome" >/dev/null 2>&1; then
  chrome_running=1
  if ps -axo args | grep -F "hh-bot-chrome" | grep -F -- "--proxy-server=http://127.0.0.1:$PROXY_PORT" >/dev/null 2>&1; then
    chrome_has_proxy=1
  fi
fi

if [ "$chrome_running" = 1 ] && [ "$chrome_has_proxy" = 0 ]; then
  main_pid="$(ps -axo pid,args | awk '/\/Applications\/Google Chrome.app\/Contents\/MacOS\/Google Chrome/ && /hh-bot-chrome/ && !/Helper/ {print $1; exit}')"
  if [ -n "$main_pid" ]; then
    kill "$main_pid" 2>/dev/null || true
    sleep 2
  fi
  chrome_running=0
fi

if ! curl -fsS --max-time 2 "http://localhost:$CDP_PORT/json/version" >/dev/null 2>&1 || [ "$chrome_running" = 0 ]; then
  open -na "Google Chrome" --args \
    --remote-debugging-port="$CDP_PORT" \
    --remote-allow-origins=http://localhost:29229 \
    --user-data-dir="$PROFILE" \
    --proxy-server="http://127.0.0.1:$PROXY_PORT" \
    --no-first-run \
    --no-default-browser-check \
    --disable-session-crashed-bubble \
    --start-maximized \
    "https://hh.ru/"
  sleep 2
fi

printf 'proxy: '
if nc -z 127.0.0.1 "$PROXY_PORT" >/dev/null 2>&1; then echo "up:$PROXY_PORT"; else echo "down"; exit 1; fi
printf 'cdp: '
if curl -fsS --max-time 3 "http://localhost:$CDP_PORT/json/version" >/dev/null 2>&1; then echo "up:$CDP_PORT"; else echo "down"; exit 1; fi
