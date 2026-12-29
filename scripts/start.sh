#!/usr/bin/env bash
# Start the portfolio manager: ./scripts/start.sh
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")/.."
url="http://127.0.0.1:5000"

if ! command -v uv >/dev/null; then
    echo "uv is not installed or not on your PATH." >&2
    exit 1
fi

# A fresh clone has no database (git ignores it), so rebuild it from the export.
if [[ ! -f data/portfolio.db && -f data/portfolio.yaml ]]; then
    echo "No database found. Restoring from data/portfolio.yaml"
    uv run python manager/app.py restore
fi

# Open the browser once the server answers. Set NO_BROWSER=1 to skip.
if [[ -z "${NO_BROWSER:-}" ]] && command -v xdg-open >/dev/null; then
    (
        for _ in $(seq 60); do
            if (exec 3<>/dev/tcp/127.0.0.1/5000) 2>/dev/null; then
                xdg-open "$url" >/dev/null 2>&1 || true
                break
            fi
            sleep 0.5
        done
    ) &
fi

exec uv run python manager/app.py
