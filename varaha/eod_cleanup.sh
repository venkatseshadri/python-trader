#!/bin/bash
# Varaha EOD cleanup — runs after market close (cron: 35 15 * * 1-5)
#
# Responsibilities (all idempotent — safe to re-run):
#   1. Stop capture processes (handles latent bug: loop never exits at 15:30)
#   2. Apply pending source-file swap (data_capture_v3_duckdb.py.new → .py)
#   3. Migrate DB schema (rename nifty_* columns to semantic names) — once
#   4. CHECKPOINT both DuckDB files (DuckDB's vacuum equivalent)
#   5. Print today's capture summary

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

# ───────────── 3. DB schema migration ─────────────
echo "[$(date)] Applying DB schema migration (idempotent)..."
python3 - <<'PYEOF'
import duckdb, os
RENAMES = [
    ('nifty_spot', 'spot'),
    ('nifty_futures', 'futures'),
    ('nifty_open', 'open_price'),
    ('nifty_prev_close', 'prev_close'),
]
INDEXES = [
    ('idx_md_date', 'CREATE INDEX idx_md_date ON market_data(date)'),
    ('idx_md_ts',   'CREATE INDEX idx_md_ts ON market_data("timestamp")'),
]
for db_path in [
    '/home/trading_ceo/python-trader/varaha/data/varaha_data.duckdb',
    '/home/trading_ceo/python-trader/varaha/data/varaha_data_sensex.duckdb',
]:
    if not os.path.exists(db_path):
        print(f"  {db_path}: missing, skip")
        continue
    db = duckdb.connect(db_path)
    cols = {r[0] for r in db.execute('DESCRIBE market_data').fetchall()}
    pending = [(o, n) for o, n in RENAMES if o in cols and n not in cols]
    if not pending:
        print(f"  {db_path}: already migrated")
        db.close()
        continue
    # DuckDB requires dropping indexes before ALTER TABLE RENAME COLUMN
    existing_idx = {r[0] for r in db.execute("SELECT index_name FROM duckdb_indexes() WHERE table_name='market_data'").fetchall()}
    for idx_name, _ in INDEXES:
        if idx_name in existing_idx:
            db.execute(f'DROP INDEX {idx_name}')
    for old, new in pending:
        db.execute(f'ALTER TABLE market_data RENAME COLUMN {old} TO {new}')
    for _, ddl in INDEXES:
        db.execute(ddl)
    db.commit()
    db.close()
    print(f"  {db_path}: renamed {[f'{o}->{n}' for o, n in pending]}")
PYEOF

# ───────────── 4. CHECKPOINT (DuckDB vacuum) ─────────────
echo "[$(date)] CHECKPOINT both DBs..."
for db in "$DATA_DIR/varaha_data.duckdb" "$DATA_DIR/varaha_data_sensex.duckdb"; do
    if [ -f "$db" ]; then
        python3 -c "import duckdb; c=duckdb.connect('$db'); c.execute('CHECKPOINT'); c.close()" \
            && echo "  $db: ok" || echo "  $db: FAILED"
    fi
done

# ───────────── 5. Daily summary ─────────────
echo "[$(date)] Today's capture summary:"
python3 - <<'PYEOF'
import duckdb, os
for db_path, label in [
    ('/home/trading_ceo/python-trader/varaha/data/varaha_data.duckdb', 'NIFTY'),
    ('/home/trading_ceo/python-trader/varaha/data/varaha_data_sensex.duckdb', 'SENSEX'),
]:
    if not os.path.exists(db_path):
        continue
    db = duckdb.connect(db_path, read_only=True)
    cols = {r[0] for r in db.execute('DESCRIBE market_data').fetchall()}
    spot_col = 'spot' if 'spot' in cols else 'nifty_spot'
    fut_col = 'futures' if 'futures' in cols else 'nifty_futures'
    md = db.execute(f"""
        SELECT COUNT(*),
               COUNT({spot_col}), COUNT({fut_col}),
               COUNT(india_vix), COUNT(rsi), COUNT(adx),
               MIN({spot_col}), MAX({spot_col})
        FROM market_data WHERE date=CURRENT_DATE
    """).fetchone()
    os_ct = db.execute("SELECT COUNT(*) FROM option_snapshots WHERE date=CURRENT_DATE").fetchone()[0]
    print(f"  {label}: rows={md[0]} | spot_nn={md[1]} fut_nn={md[2]} vix_nn={md[3]} rsi_nn={md[4]} adx_nn={md[5]} | spot range {md[6]}-{md[7]} | option_snaps={os_ct}")
    db.close()
PYEOF

echo "[$(date)] === EOD cleanup done ==="
