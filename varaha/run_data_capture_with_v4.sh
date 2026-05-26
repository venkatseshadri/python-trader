#!/bin/bash
# Master Data Capture + Aggregation Wrapper
# Starts v3.1 (1-min capture) and v4 (multi-TF aggregation) together
# Both run continuously from 9:14 AM until 3:31 PM
#
# CRITICAL: Kills any zombie data_capture/aggregator processes from previous
# days that may still hold DuckDB file locks. If not cleaned, new processes
# fail with "Conflicting lock" errors.

set -euo pipefail

PROJECT_ROOT=/home/trading_ceo/python-trader
ANTARIKSH_ROOT=/home/trading_ceo/antariksh
LOG_DIR=/home/trading_ceo/antariksh/logs
LOG_V3_NIFTY="$LOG_DIR/v3_nifty.log"
LOG_V3_SENSEX="$LOG_DIR/v3_sensex.log"
LOG_V4_NIFTY="$LOG_DIR/v4_nifty.log"
LOG_V4_SENSEX="$LOG_DIR/v4_sensex.log"
LOCK="/home/trading_ceo/antariksh/locks/data_capture_master.lock"

# ── Kill zombie processes holding DuckDB file locks from previous days ──
echo "[$(date)] Cleaning zombie data_capture/aggregator processes..."
pkill -9 -f "data_capture_v3.1_duckdb" 2>/dev/null || true
pkill -9 -f "data_capture_v4_queue_aggregator" 2>/dev/null || true
fuser -k /home/trading_ceo/python-trader/varaha/data/varaha_data.duckdb 2>/dev/null || true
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
    for p in "${V3_NIFTY_PID:-}" "${V3_SENSEX_PID:-}" "${V4_NIFTY_PID:-}" "${V4_SENSEX_PID:-}"; do
        [ -n "$p" ] && kill "$p" 2>/dev/null || true
    done
}
trap cleanup EXIT
echo $$ > "$LOCK"

echo "[$(date)] Starting Data Capture + Aggregation Pipeline"

# Start v3.1 NIFTY in background (uses varaha_data.duckdb)
echo "[$(date)] Starting v3.1 NIFTY..."
cd "$PROJECT_ROOT"
nohup python3 varaha/data_capture_v3.1_duckdb.py --index NIFTY --db varaha/data/varaha_data.duckdb >>"$LOG_V3_NIFTY" 2>&1 &
V3_NIFTY_PID=$!
echo "[$(date)] v3.1 NIFTY started (PID: $V3_NIFTY_PID)"

# Start v3.1 SENSEX in background (uses separate varaha_data_sensex.duckdb)
echo "[$(date)] Starting v3.1 SENSEX..."
nohup python3 varaha/data_capture_v3.1_duckdb.py --index SENSEX --db varaha/data/varaha_data_sensex.duckdb >>"$LOG_V3_SENSEX" 2>&1 &
V3_SENSEX_PID=$!
echo "[$(date)] v3.1 SENSEX started (PID: $V3_SENSEX_PID)"

# Pre-flight: verify v4 aggregator can import before starting
echo "[$(date)] Pre-flight: verifying v4 aggregator imports..."
if ! cd "$ANTARIKSH_ROOT" && python3 -c "from data_capture_v4_queue_aggregator import MultiTFAggregatorQueue; print('OK')" 2>/dev/null; then
    echo "[$(date)] ⚠️  V4 import check failed — aggregator may have issues"
fi

# Start v4 (Multi-TF Aggregator) — one process per index, each writing its own
# per-index DuckDB (market_data_multitf_<index>.duckdb). Splitting per index
# avoids the single-file lock contention the combined writer caused, and
# matches the per-index v3.1 capture above.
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
echo "  v3.1 NIFTY (PID $V3_NIFTY_PID) → 1-min capture"
echo "  v3.1 SENSEX (PID $V3_SENSEX_PID) → 1-min capture"
echo "  v4 NIFTY (PID $V4_NIFTY_PID) → Multi-TF aggregation"
echo "  v4 SENSEX (PID $V4_SENSEX_PID) → Multi-TF aggregation"
echo ""
echo "Logs:"
echo "  v3 NIFTY: $LOG_V3_NIFTY"
echo "  v3 SENSEX: $LOG_V3_SENSEX"
echo "  v4 NIFTY: $LOG_V4_NIFTY"
echo "  v4 SENSEX: $LOG_V4_SENSEX"
echo ""

# Liveness by command match, not a single tracked PID. A tracked PID can diverge
# from the real worker and trigger endless duplicate respawns (2026-05-25 incident:
# 739 NIFTY restarts). The capture also holds a single-writer flock, so a duplicate
# exits cleanly anyway — this just stops needless respawns from piling up.
capture_alive() {  # $1 = NIFTY | SENSEX
    pgrep -f "data_capture_v3.1_duckdb.py --index $1" >/dev/null 2>&1
}
v4_alive() {  # $1 = NIFTY | SENSEX
    pgrep -f "data_capture_v4_queue_aggregator.py --index $1" >/dev/null 2>&1
}

# Keep master process alive, monitoring child processes
while true; do
    # Check if market hours are over (after 15:31)
    HOUR=$(date +%H)
    MIN=$(date +%M)
    WEEKDAY=$(date +%u)

    if [ "$WEEKDAY" -ge 6 ] || ([ "$HOUR" -gt 15 ] || ([ "$HOUR" -eq 15 ] && [ "$MIN" -ge 31 ])); then
        echo "[$(date)] Market closed, shutting down pipeline"
        break
    fi

    # Restart only if the tracked PID is gone AND no instance is actually running.
    # IMPORTANT: fuser -k releases stale DuckDB locks before restart.
    # Without this, zombie processes hold locks and restarts fail indefinitely.
    if ! kill -0 $V3_NIFTY_PID 2>/dev/null && ! capture_alive NIFTY; then
        echo "[$(date)] WARNING: v3.1 NIFTY died, restarting..."
        fuser -k /home/trading_ceo/python-trader/varaha/data/varaha_data.duckdb 2>/dev/null || true
        sleep 1
        cd "$PROJECT_ROOT"
        nohup python3 varaha/data_capture_v3.1_duckdb.py --index NIFTY --db varaha/data/varaha_data.duckdb >>"$LOG_V3_NIFTY" 2>&1 &
        V3_NIFTY_PID=$!
    fi

    if ! kill -0 $V3_SENSEX_PID 2>/dev/null && ! capture_alive SENSEX; then
        echo "[$(date)] WARNING: v3.1 SENSEX died, restarting..."
        fuser -k /home/trading_ceo/python-trader/varaha/data/varaha_data_sensex.duckdb 2>/dev/null || true
        sleep 1
        cd "$PROJECT_ROOT"
        nohup python3 varaha/data_capture_v3.1_duckdb.py --index SENSEX --db varaha/data/varaha_data_sensex.duckdb >>"$LOG_V3_SENSEX" 2>&1 &
        V3_SENSEX_PID=$!
    fi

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

echo "[$(date)] Pipeline stopped"
exit 0
