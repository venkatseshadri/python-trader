#!/bin/bash

# --- CONFIGURATION ---
PROJECT_DIR="/home/trading_ceo/python-trader"
PYTHON_BIN="/usr/bin/python3"

# --- PARSE ARGUMENTS ---
# Usage: run_varaha.sh <EXCH> [--data-broker Flattrade,Shoonya] [--exec-broker Shoonya]
# Examples:
#   run_varaha.sh NFO --data-broker Flattrade --exec-broker Shoonya
#   run_varaha.sh NFO --data-broker Flattrade,Shoonya --exec-broker Shoonya
#   run_varaha.sh NFO --data-broker Flattrade,Shoonya --exec-broker Flattrade,Shoonya

EXCH=$1
shift

# Default: exec with Shoonya, datafeed with Flattrade
EXEC_BROKER="Shoonya"
DATA_BROKER="Flattrade"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --data-broker)
            DATA_BROKER="$2"
            shift 2
            ;;
        --exec-broker)
            EXEC_BROKER="$2"
            shift 2
            ;;
        *)
            shift
            ;;
    esac
done

# Map broker names to codes
map_broker_to_code() {
    case $1 in
        *Shoonya*) echo "s" ;;
        *Flattrade*) echo "f" ;;
        *YahooFinance*) echo "y" ;;
        *) echo "s" ;;
    esac
}

# Convert comma-separated names to comma-separated codes
EXEC_CODE=$(echo "$EXEC_BROKER" | tr ',' '\n' | while read b; do map_broker_to_code "$b"; done | tr '\n' ',' | sed 's/,$//')
DATA_CODE=$(echo "$DATA_BROKER" | tr ',' '\n' | while read b; do map_broker_to_code "$b"; done | tr '\n' ',' | sed 's/,$//')

echo "$(date): Varaha configured | Exec: $EXEC_BROKER ($EXEC_CODE) | Data: $DATA_BROKER ($DATA_CODE)" >> "$PROJECT_DIR/varaha_cron.log"

# --- 1. HOLIDAY CHECK ---
TODAY=$(date +%Y-%m-%d)
HOLIDAY_FILE="$PROJECT_DIR/varaha_holidays/$( [[ "$EXCH" == "MCX" ]] && echo "mcx" || echo "nfo" )_holidays.json"

if grep -q "$TODAY" "$HOLIDAY_FILE" 2>/dev/null; then
    echo "$(date): Project Varaha - $EXCH Holiday detected. Skipping." >> "$PROJECT_DIR/varaha_cron.log"
    exit 0
fi

# --- 2. CLEANUP & PID MANAGEMENT ---
# Kill any existing Varaha processes for this exchange to prevent double-trading
PID_FILE="$PROJECT_DIR/varaha_$EXCH.pid"
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if ps -p "$OLD_PID" > /dev/null 2>&1; then
        kill -9 "$OLD_PID" 2>/dev/null
        echo "$(date): Killed zombie process $OLD_PID" >> "$PROJECT_DIR/varaha_cron.log"
    fi
    rm -f "$PID_FILE"
fi

# --- 3. LOG ROTATION ---
# Keep only the last 1000 lines of the system log to prevent file bloating
if [ -f "$PROJECT_DIR/varaha_system.log" ]; then
    tail -n 1000 "$PROJECT_DIR/varaha_system.log" > "$PROJECT_DIR/varaha_system.log.tmp"
    mv "$PROJECT_DIR/varaha_system.log.tmp" "$PROJECT_DIR/varaha_system.log"
fi

# --- 4. EXECUTION ---
echo "$(date): Starting Project Varaha for $EXCH (Exec: $EXEC_BROKER, Data: $DATA_BROKER)" >> "$PROJECT_DIR/varaha_cron.log"

# Build command with new broker parameters
# Default: Paper mode (real data, simulated orders)
CMD="$PYTHON_BIN $PROJECT_DIR/varaha_main.py --data-broker $DATA_BROKER --exec-broker $EXEC_BROKER"

# To enable LIVE TRADING (uncomment both lines below AND comment out --dry-run above):
# This requires explicit confirmation to prevent accidents
# CMD="$CMD --live-execution --confirm-live-execution=yes"

echo "$(date): Running: $CMD --dry-run" >> "$PROJECT_DIR/varaha_cron.log"
$CMD --dry-run >> "$PROJECT_DIR/varaha_cron.log" 2>&1 &

# Store new PID
echo $! > "$PID_FILE"

echo "$(date): Launched Varaha for $EXCH with PID $(cat $PID_FILE)"