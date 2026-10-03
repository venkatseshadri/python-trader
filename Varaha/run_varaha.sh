#!/bin/bash
# =============================================================================
# Varaha Bash Wrapper
# Cron Entry Point for NFO/MCX Trading
# =============================================================================
# Usage:
#   ./run_varaha.sh nfo --data-broker Flattrade --exec-broker Shoonya
#   ./run_varaha.sh nfo --data-broker Flattrade,Shoonya --exec-broker Shoonya
# =============================================================================

# Config
VARAHA_DIR="/home/trading_ceo/projects/python-trader/Varaha"
LOG_DIR="$VARAHA_DIR/data/logs"
HOLIDAYS_FILE="$VARAHA_DIR/data/nfo_holidays.json"

# Defaults
DEFAULT_DATA_BROKER="Flattrade"
DEFAULT_EXEC_BROKER="Shoonya"

# =============================================================================
# Parse Arguments
# =============================================================================
EXCHANGE=""
DATA_BROKER="$DEFAULT_DATA_BROKER"
EXEC_BROKER="$DEFAULT_EXEC_BROKER"

# Parse key-value pairs
while [[ $# -gt 0 ]]; do
    case "$1" in
        --data-broker)
            DATA_BROKER="$2"
            shift 2
            ;;
        --exec-broker)
            EXEC_BROKER="$2"
            shift 2
            ;;
        *)
            # First positional arg is exchange
            if [[ -z "$EXCHANGE" ]]; then
                EXCHANGE=$(echo "$1" | tr '[:lower:]' '[:upper:]')
            fi
            shift
            ;;
    esac
done

# Validate exchange
if [[ -z "$EXCHANGE" ]]; then
    echo "Usage: $0 <nfo|mcx> [--data-broker <brokers>] [--exec-broker <broker>]"
    echo ""
    echo "Arguments:"
    echo "  nfo|mcx           : Exchange (required)"
    echo "  --data-broker    : Data feed broker(s), comma-separated"
    echo "                    Examples: Flattrade, Flattrade+Shoonya"
    echo "  --exec-broker    : Execution broker"
    echo "                    Examples: Flattrade, Shoonya"
    exit 1
fi

if [[ "$EXCHANGE" != "NFO" && "$EXCHANGE" != "MCX" ]]; then
    echo "Error: Exchange must be NFO or MCX"
    exit 1
fi

echo "📋 Parameters:"
echo "   Exchange: $EXCHANGE"
echo "   Data Broker: $DATA_BROKER"
echo "   Exec Broker: $EXEC_BROKER"

# =============================================================================
# 1. Holiday Check
# =============================================================================
if [ -f "$HOLIDAYS_FILE" ]; then
    TODAY=$(date +%Y-%m-%d)
    if grep -q "$TODAY" "$HOLIDAYS_FILE" 2>/dev/null; then
        echo "[$(date)] Holiday - skipping $EXCHANGE"
        exit 0
    fi
fi

# =============================================================================
# 2. PID Management
# =============================================================================
PID_FILE="$VARAHA_DIR/varaha_$EXCHANGE.pid"

# Cleanup old PID if exists
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
        echo "[$(date)] Killing old process: $OLD_PID"
        kill -9 "$OLD_PID" 2>/dev/null
    fi
    rm -f "$PID_FILE"
fi

# =============================================================================
# 3. Logging
# =============================================================================
LOG_FILE="$LOG_DIR/cron_$(date +%Y%m%d).log"

# Ensure log directory exists
mkdir -p "$LOG_DIR"

# =============================================================================
# 4. Execute
# =============================================================================
echo "[$(date)] Starting Varaha $EXCHANGE..." | tee -a "$LOG_FILE"

# Run with python3, passing broker parameters as long-form flags
cd "$VARAHA_DIR"
python3 varaha_main.py \
    --exch "$EXCHANGE" \
    --data_broker "$DATA_BROKER" \
    --exec_broker "$EXEC_BROKER" \
    --log-level INFO >> "$LOG_FILE" 2>&1 &

# Save PID
echo $! > "$PID_FILE"

echo "[$(date)] Started Varaha $EXCHANGE (PID: $(cat $PID_FILE))" | tee -a "$LOG_FILE"

exit 0