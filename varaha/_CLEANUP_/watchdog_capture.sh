#!/bin/bash
# Varaha Capture Watchdog
# Runs every 5 min via cron. Ensures v3.1 (NIFTY+SENSEX) + v4 (multi-TF aggregation) are running.
# Launches master pipeline which includes built-in respawn monitoring for all three processes.
# 
# Cron: */5 9-15 * * 1-5 /home/trading_ceo/python-trader/varaha/watchdog_capture.sh

set -euo pipefail

PROJECT_ROOT=/home/trading_ceo/python-trader
LOG=/home/trading_ceo/antariksh/logs/varaha_watchdog.log
LOCK=/home/trading_ceo/antariksh/logs/varaha_watchdog.lock
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')

exec >>"$LOG" 2>&1

# Prevent overlapping watchdog runs
if [ -f "$LOCK" ]; then
    OLD_PID=$(cat "$LOCK")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        exit 0
    fi
    rm -f "$LOCK"
fi
trap 'rm -f "$LOCK"' EXIT
echo $$ > "$LOCK"

is_market_open() {
    local dow=$(date +%u)
    local now=$(date +%H%M)
    [ "$dow" -le 5 ] && [ "$now" -ge "0915" ] && [ "$now" -le "1530" ]
}

check_and_restart() {
    local name=$1
    local script=$2
    local plock=$3

    if [ -f "$plock" ]; then
        local pid=$(cat "$plock" 2>/dev/null)
        if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
        echo "[$TIMESTAMP] $name: stale lock (PID $pid), removing"
        rm -f "$plock"
    fi
    echo "[$TIMESTAMP] $name: not running, launching $script"
    bash "$script" &
}

if ! is_market_open; then
    echo "[$TIMESTAMP] Market closed, exiting"
    exit 0
fi

# Launch master pipeline (v3.1 + v4 aggregator with built-in monitoring)
check_and_restart "DATA_CAPTURE_PIPELINE" "$PROJECT_ROOT/varaha/run_data_capture_with_v4.sh" /home/trading_ceo/antariksh/locks/data_capture_master.lock
