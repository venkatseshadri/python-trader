#!/bin/bash
# Varaha Dual-Strategy Orchestrator - Market-aware Wrapper with Process Lock
# Runs both Strategy A (NIFTY options) and Strategy B (stock futures)
# Checks: market open, prevents duplicate instances, kills stale processes

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MARKET_CHECK="/root/.picoclaw/workspace/scripts/check_market_open.sh"
PROCESS_LOCK="/root/.picoclaw/workspace/scripts/process_lock.sh"

echo "[VARAHA-DUAL] Starting with market/lock checks..."
echo "[VARAHA-DUAL] Time: $(date '+%Y-%m-%d %H:%M:%S %Z')"

# Check if helper scripts exist
if [ ! -f "$MARKET_CHECK" ]; then
    echo "[ERROR] Market check script not found: $MARKET_CHECK"
    echo "[VARAHA-DUAL] Proceeding anyway (market check unavailable)"
fi

if [ ! -f "$PROCESS_LOCK" ]; then
    echo "[ERROR] Process lock script not found: $PROCESS_LOCK"
    echo "[VARAHA-DUAL] Proceeding anyway (process lock unavailable)"
fi

# Check market status (if available)
if [ -f "$MARKET_CHECK" ]; then
    echo "[VARAHA-DUAL] Checking market status..."
    bash "$MARKET_CHECK"
    MARKET_STATUS=$?

    if [ $MARKET_STATUS -ne 0 ]; then
        echo "[VARAHA-DUAL] Market is closed. Skipping trading session."
        exit 0  # Exit cleanly, not an error
    fi
fi

# Check for existing instances (max 360 min = 6 hours, grace 2 min)
if [ -f "$PROCESS_LOCK" ]; then
    echo "[VARAHA-DUAL] Checking for existing instances..."
    bash "$PROCESS_LOCK" "varaha_dual" 360 2
    LOCK_STATUS=$?

    if [ $LOCK_STATUS -ne 0 ]; then
        echo "[VARAHA-DUAL] Could not acquire lock. Exiting."
        exit 0  # Exit cleanly
    fi
fi

# Market is open and lock acquired, run dual strategy
echo "[VARAHA-DUAL] Market is open and lock acquired. Starting dual-strategy orchestrator..."
echo "[VARAHA-DUAL] Strategy A (NIFTY options) at 9:15 AM"
echo "[VARAHA-DUAL] Strategy B (stock futures) at 9:30 AM"
echo "[VARAHA-DUAL] Combined monitoring 9:30 AM - 3:50 PM"

python3 "$SCRIPT_DIR/varaha_dual_strategy_orchestrator.py" "$@"
RESULT=$?

echo "[VARAHA-DUAL] Orchestration completed with exit code: $RESULT"
exit $RESULT
