#!/bin/bash
# EOD cleanup — runs after market close (cron: 35 15 * * 1-5)
#
# Responsibilities (all idempotent — safe to re-run):
#   1. Stop stale capture processes (v3 legacy)
#   2. Apply pending source-file swap (data_capture_v3_duckdb.py.new → .py)
#   3. CHECKPOINT Penguin SQLite DBs (capture_nifty.sqlite + capture_mcx.sqlite)
#   4. Print today's capture summary (Penguin canonical DBs)
#
# Retired v3.1 DuckDB steps (schema migration, varaha_data.duckdb summary)
# removed — live data is in Penguin capture_*.sqlite + Redis.

set -uo pipefail

PROJECT_ROOT=/home/trading_ceo/python-trader
DATA_DIR="$PROJECT_ROOT/varaha/data"
LOG=/home/trading_ceo/antariksh/logs/varaha_eod_cleanup.log
LOCK=/home/trading_ceo/antariksh/logs/varaha_eod_cleanup.lock

# Single-instance guard
if [ -f "$LOCK" ]; then
    OLD_PID=$(cat "$LOCK")
    if kill -0 "$OLD_PID" 2>/dev/null; then
        echo "[$(date)] Already running (PID: $OLD_PID), exiting" >> "$LOG"
        exit 0
    fi
    rm -f "$LOCK"
fi
trap 'rm -f "$LOCK"' EXIT
echo $$ > "$LOCK"

exec >>"$LOG" 2>&1
echo "[$(date)] === EOD cleanup start ==="

cd "$PROJECT_ROOT"

# ───────────── 1. Stop captures ─────────────
echo "[$(date)] Stopping capture wrappers and python processes..."
pkill -f "run_data_capture" 2>/dev/null || true
pkill -f "data_capture_v3_duckdb.py" 2>/dev/null || true
sleep 5
# Anything still alive? Force kill
pkill -9 -f "data_capture_v3_duckdb.py" 2>/dev/null || true
sleep 2

# Clean stale capture locks (wrappers won't release them after pkill)
rm -f /home/trading_ceo/antariksh/logs/varaha_data_capture.lock /home/trading_ceo/antariksh/logs/varaha_data_capture_sensex.lock 2>/dev/null || true

# Verify nothing left
REMAINING=$(pgrep -f "data_capture_v3_duckdb.py\|run_data_capture" | wc -l)
echo "[$(date)] Remaining capture processes: $REMAINING"

# ───────────── 2. Source swap ─────────────
NEW_FILE="$PROJECT_ROOT/varaha/data_capture_v3_duckdb.py.new"
CUR_FILE="$PROJECT_ROOT/varaha/data_capture_v3_duckdb.py"
if [ -f "$NEW_FILE" ]; then
    BAK="${CUR_FILE}.bak.$(date +%Y%m%d_%H%M%S)"
    echo "[$(date)] Swapping in new source file. Backup: $BAK"
    cp "$CUR_FILE" "$BAK"
    mv "$NEW_FILE" "$CUR_FILE"
else
    echo "[$(date)] No .new file pending swap — skipping"
fi

# ───────────── 3. CHECKPOINT Penguin SQLite DBs ─────────────
echo "[$(date)] CHECKPOINT Penguin SQLite DBs..."
PENGUIN_CAPTURE_DIR="/home/trading_ceo/python-trader/varaha/data"
for db in "$PENGUIN_CAPTURE_DIR/capture_nifty.sqlite" "$PENGUIN_CAPTURE_DIR/capture_mcx.sqlite"; do
    if [ -f "$db" ]; then
        python3 -c "import sqlite3; c=sqlite3.connect('$db'); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()" \
            && echo "  $db: ok" || echo "  $db: FAILED"
    else
        echo "  $db: not found, skip"
    fi
done

# ───────────── 4. Daily summary (Penguin canonical DBs) ─────────────
echo "[$(date)] Today's capture summary (Penguin):"
python3 - <<'PYEOF'
import sqlite3, os

for db_path, label in [
    ('/home/trading_ceo/python-trader/varaha/data/capture_nifty.sqlite', 'NIFTY'),
    ('/home/trading_ceo/python-trader/varaha/data/capture_mcx.sqlite', 'MCX'),
]:
    if not os.path.exists(db_path):
        print(f"  {label}: DB not found — skip")
        continue
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        md = conn.execute(
            "SELECT COUNT(*), MIN(close), MAX(close) FROM market_data WHERE date = DATE('now')"
        ).fetchone()
        print(f"  {label}: bars={md[0]} | close range {md[1]}-{md[2]}")
    except Exception as e:
        print(f"  {label}: query failed: {e}")
    finally:
        conn.close()
PYEOF

echo "[$(date)] === EOD cleanup done ==="
