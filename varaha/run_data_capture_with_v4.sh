#!/bin/bash
# Master Data Capture + Aggregation Wrapper
# v3.1 capture is now handled by systemd services (data-capture-nifty/sensex).
# This script manages ONLY v4 multi-TF aggregation consumers.
# Runs continuously from 9:14 AM until 3:31 PM.
#
# CRITICAL: Kills any zombie v4 aggregator processes from previous
# days that may still hold DuckDB file locks.

set -euo pipefail

PROJECT_ROOT=/home/trading_ceo/python-trader
ANTARIKSH_ROOT=/home/trading_ceo/antariksh
LOG_DIR=/home/trading_ceo/antariksh/logs
LOG_V4_NIFTY="$LOG_DIR/v4_nifty.log"
LOG_V4_SENSEX="$LOG_DIR/v4_sensex.log"
LOCK="/home/trading_ceo/antariksh/locks/data_capture_master.lock"

# ── Kill zombie v4 aggregator processes from previous days ──
echo "[$(date)] Cleaning zombie v4 aggregator processes..."
pkill -9 -f "data_capture_v4_queue_aggregator" 2>/dev/null || true
fuser -k /home/trading_ceo/python-trader/varaha/data/market_data_multitf_nifty.duckdb 2>/dev/null || true
fuser -k /home/trading_ceo/python-trader/varaha/data/market_data_multitf_sensex.duckdb 2>/dev/null || true
sleep 2  # allow file locks to release

# Clean stale lock files from previous runs
rm -f /home/trading_ceo/antariksh/locks/*.lock 2>/dev/null || true

# Check if already running
if [ -f "$LOCK" ]; then
    OLD_PID=$(cat "$LOCK")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "[$(date)] Master already running (PID: $OLD_PID), exiting"
        exit 0
    else
        echo "[$(date)] Stale lock found, removing"
        rm -f "$LOCK"
    fi
fi

# Create lock file
cleanup() {
    rm -f "$LOCK"
    # Kill ONLY the children this master started — not a global pkill, which
    # let one teardown nuke other instances' captures (incident 2026-05-24).
    for p in "${V4_NIFTY_PID:-}" "${V4_SENSEX_PID:-}"; do
        [ -n "$p" ] && kill "$p" 2>/dev/null || true
    done
}
trap cleanup EXIT
echo $$ > "$LOCK"

echo "[$(date)] Starting v4 Multi-TF Aggregation Pipeline"

# Pre-flight: verify v4 aggregator can import before starting
echo "[$(date)] Pre-flight: verifying v4 aggregator imports..."
if ! cd "$ANTARIKSH_ROOT" && python3 -c "from data_capture_v4_queue_aggregator import MultiTFAggregatorQueue; print('OK')" 2>/dev/null; then
    echo "[$(date)] ⚠️  V4 import check failed — aggregator may have issues"
fi

# Start v4 (Multi-TF Aggregator) — one process per index, each writing its own
# per-index DuckDB (market_data_multitf_<index>.duckdb).
echo "[$(date)] Starting v4 NIFTY (Multi-TF Aggregator)..."
cd "$ANTARIKSH_ROOT"
nohup python3 data_capture_v4_queue_aggregator.py --index NIFTY >>"$LOG_V4_NIFTY" 2>&1 &
V4_NIFTY_PID=$!
echo "[$(date)] Starting v4 SENSEX (Multi-TF Aggregator)..."
nohup python3 data_capture_v4_queue_aggregator.py --index SENSEX >>"$LOG_V4_SENSEX" 2>&1 &
V4_SENSEX_PID=$!
sleep 2
if kill -0 $V4_NIFTY_PID 2>/dev/null; then
    echo "[$(date)] v4 NIFTY started (PID: $V4_NIFTY_PID)"
else
    echo "[$(date)] ⚠️  v4 NIFTY failed to start — check $LOG_V4_NIFTY"
fi
if kill -0 $V4_SENSEX_PID 2>/dev/null; then
    echo "[$(date)] v4 SENSEX started (PID: $V4_SENSEX_PID)"
else
    echo "[$(date)] ⚠️  v4 SENSEX failed to start — check $LOG_V4_SENSEX"
fi

echo "[$(date)] Pipeline running:"
echo "  v3.1 NIFTY — managed by systemd (data-capture-nifty.service)"
echo "  v3.1 SENSEX — managed by systemd (data-capture-sensex.service)"
echo "  v4 NIFTY (PID $V4_NIFTY_PID) → Multi-TF aggregation"
echo "  v4 SENSEX (PID $V4_SENSEX_PID) → Multi-TF aggregation"
echo ""
echo "Logs:"
echo "  v4 NIFTY: $LOG_V4_NIFTY"
echo "  v4 SENSEX: $LOG_V4_SENSEX"
echo ""

# Liveness by command match, not a single tracked PID.
v4_alive() {  # $1 = NIFTY | SENSEX
    pgrep -f "data_capture_v4_queue_aggregator.py --index $1" >/dev/null 2>&1
}

# Keep master process alive, monitoring v4 aggregator processes
while true; do
    # Check if market hours are over (after 15:31)
    HOUR=$(date +%H)
    MIN=$(date +%M)
    WEEKDAY=$(date +%u)

    if [ "$WEEKDAY" -ge 6 ] || ([ "$HOUR" -gt 15 ] || ([ "$HOUR" -eq 15 ] && [ "$MIN" -ge 31 ])); then
        echo "[$(date)] Market closed, shutting down v4 aggregator pipeline"
        break
    fi

    # Restart only if the tracked PID is gone AND no instance is actually running.
    if ! kill -0 $V4_NIFTY_PID 2>/dev/null && ! v4_alive NIFTY; then
        echo "[$(date)] WARNING: v4 NIFTY died, restarting..."
        fuser -k /home/trading_ceo/python-trader/varaha/data/market_data_multitf_nifty.duckdb 2>/dev/null || true
        sleep 1
        cd "$ANTARIKSH_ROOT"
        nohup python3 data_capture_v4_queue_aggregator.py --index NIFTY >>"$LOG_V4_NIFTY" 2>&1 &
        V4_NIFTY_PID=$!
    fi

    if ! kill -0 $V4_SENSEX_PID 2>/dev/null && ! v4_alive SENSEX; then
        echo "[$(date)] WARNING: v4 SENSEX died, restarting..."
        fuser -k /home/trading_ceo/python-trader/varaha/data/market_data_multitf_sensex.duckdb 2>/dev/null || true
        sleep 1
        cd "$ANTARIKSH_ROOT"
        nohup python3 data_capture_v4_queue_aggregator.py --index SENSEX >>"$LOG_V4_SENSEX" 2>&1 &
        V4_SENSEX_PID=$!
    fi

    sleep 30  # Check every 30 seconds
done

echo "[$(date)] v4 pipeline stopped"
exit 0
