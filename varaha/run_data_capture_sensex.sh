#!/bin/bash
# Varaha Data Capture Wrapper — SENSEX
# Runs SENSEX data capture from 9:14 AM, self-loops until 3:31 PM
# Lock file prevents duplicate processes
# Uses DuckDB backend (data_capture_v3_duckdb.py)

set -euo pipefail

PROJECT_ROOT=/home/trading_ceo/python-trader
LOG=/home/trading_ceo/antariksh/logs/varaha_data_capture_sensex.log
LOCK=/home/trading_ceo/antariksh/logs/varaha_data_capture_sensex.lock

# Check if already running
if [ -f "$LOCK" ]; then
    OLD_PID=$(cat "$LOCK")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "[$(date)] Already running (PID: $OLD_PID), exiting"
        exit 0
    else
        echo "[$(date)] Stale lock found, removing"
        rm -f "$LOCK"
    fi
fi

# Create lock file
trap 'rm -f "$LOCK"' EXIT
echo $$ > "$LOCK"

# Change to project directory
cd "$PROJECT_ROOT"

# Redirect all output to log
exec >>"$LOG" 2>&1

RETRIES=5
DELAY=30
EXIT_CODE=1

for i in $(seq 1 $RETRIES); do
    echo "[$(date)] Attempt $i/$RETRIES"
    set +e
    python3 varaha/data_capture_v3_duckdb.py --index SENSEX --db varaha/data/varaha_data_sensex.duckdb
    EXIT_CODE=$?
    set -e
    if [ $EXIT_CODE -eq 0 ]; then
        echo "[$(date)] SENSEX data capture exited successfully"
        break
    fi
    if [ $i -lt $RETRIES ]; then
        echo "[$(date)] Failed (exit $EXIT_CODE), retrying in ${DELAY}s..."
        sleep $DELAY
    else
        echo "[$(date)] All $RETRIES attempts failed (last exit $EXIT_CODE)"
    fi
done

exit $EXIT_CODE
