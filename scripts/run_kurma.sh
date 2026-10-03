#!/bin/bash
# 🐢 Run Kurma MCX Bot
# Usage: ./run_kurma.sh [MODE] [OPTIONS]

set -e

KURMA_DIR="/home/trading_ceo/projects/python-trader/kurma"
LOG_DIR="/home/trading_ceo/projects/python-trader"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
PYTHON3=$(which python3)

# Color output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🐢 KURMA MCX BOT LAUNCHER${NC}"
echo "================================"
echo "Time: $TIMESTAMP"
echo "Mode: ${1:-dry-run}"
echo ""

# Change to Kurma directory
cd "$KURMA_DIR"

# Determine run mode
MODE="${1:-dry-run}"
DATA_BROKER="${2:-flattrade}"
EXEC_BROKER="${3:-flattrade}"

# Build command
CMD="$PYTHON3 kurma_main.py"

case "$MODE" in
  dry-run)
    echo -e "${YELLOW}⚠️  DRY-RUN MODE (No real orders)${NC}"
    CMD="$CMD --dry-run"
    ;;

  paper)
    echo -e "${YELLOW}📊 PAPER MODE (Real data, simulated orders)${NC}"
    CMD="$CMD --data-broker $DATA_BROKER --exec-broker $EXEC_BROKER"
    ;;

  live)
    echo -e "${RED}🔴 LIVE MODE (Real orders - use with caution!)${NC}"
    echo -e "${RED}⚠️  Confirm you want live trading!${NC}"
    read -p "Type 'YES' to confirm live trading: " CONFIRM
    if [ "$CONFIRM" != "YES" ]; then
      echo "❌ Live trading cancelled"
      exit 1
    fi
    CMD="$CMD --data-broker $DATA_BROKER --exec-broker $EXEC_BROKER --live-execution --confirm-live-execution=yes"
    ;;

  *)
    echo -e "${RED}❌ Unknown mode: $MODE${NC}"
    echo "Usage: ./run_kurma.sh [dry-run|paper|live] [data-broker] [exec-broker]"
    exit 1
    ;;
esac

# Add debug flag if requested
if [ "$4" = "--debug" ]; then
  CMD="$CMD --debug"
  echo "Debug mode enabled"
fi

echo "Command: $CMD"
echo ""

# Run Kurma
echo "Starting Kurma..."
$CMD 2>&1 | tee -a "$LOG_DIR/kurma_session_$(date +%Y%m%d_%H%M%S).log"

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
  echo -e "${GREEN}✅ Kurma session completed successfully${NC}"
else
  echo -e "${RED}❌ Kurma session failed with exit code $EXIT_CODE${NC}"
fi

exit $EXIT_CODE
