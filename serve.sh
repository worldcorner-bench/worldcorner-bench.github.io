#!/usr/bin/env bash
# One-click local server for the WorldCorner project site.
#
# Usage:
#   ./serve.sh          # serve on port 8000 (or the next free port)
#   ./serve.sh 9000     # serve on a specific port
#
# Stop with Ctrl+C.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${1:-8000}"

# If the requested port is taken, walk up to the next free one
while ss -tln 2>/dev/null | grep -q ":$PORT "; do
  echo "Port $PORT is in use, trying $((PORT + 1)) ..."
  PORT=$((PORT + 1))
done

URL="http://localhost:$PORT"
echo "==============================================="
echo "  WorldCorner site running at: $URL"
echo "  Press Ctrl+C to stop."
echo "==============================================="

# Auto-open the browser: Windows default browser on WSL, xdg-open elsewhere
if grep -qi microsoft /proc/version 2>/dev/null; then
  (sleep 1; explorer.exe "$URL" >/dev/null 2>&1 || cmd.exe /c start "$URL" >/dev/null 2>&1 || true) &
elif command -v xdg-open >/dev/null 2>&1; then
  (sleep 1; xdg-open "$URL" >/dev/null 2>&1 || true) &
fi

exec python3 -m http.server "$PORT" --bind 0.0.0.0
