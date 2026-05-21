#!/usr/bin/env python3
"""
🚀 ORBITER - Universal Orchestrator Entry Point
"""
import os, sys, traceback, datetime, argparse

# Add project root to sys.path so we can import orbiter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Parse CLI arguments
parser = argparse.ArgumentParser(description="Orbiter - Trading Orchestrator")
parser.add_argument("--caller", default="null", help="Who triggered orbiter: bot, user, cron")
parser.add_argument("--logLevel", default="INFO", help="Log level: DEBUG, INFO, WARNING, ERROR, TRACE")
args, unknown = parser.parse_known_args()
caller = args.caller

# 🚀 Imports
from orbiter.utils.system import bootstrap, get_project_root
from orbiter.utils.logger import setup_logging
from orbiter.core.app import OrbiterApp
from orbiter.utils.caller_detector import detect_caller
import fcntl

LOCK_FILE = '/tmp/orbiter.lock'

def manage_lockfile(project_root: str, action: str, logger=None):
    global LOCK_FILE
    LOCK_FILE = os.path.join(project_root, 'orbiter.lock')
    
    if action == 'acquire':
        _lock_file = open(LOCK_FILE, 'w')
        fcntl.flock(_lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        setattr(manage_lockfile, '_lock_file', _lock_file)
        if logger:
            logger.info(f"✅ Lock acquired: {LOCK_FILE}")
    elif action == 'release':
        if hasattr(manage_lockfile, '_lock_file'):
            fcntl.flock(getattr(manage_lockfile, '_lock_file'), fcntl.LOCK_UN)
            getattr(manage_lockfile, '_lock_file').close()
            delattr(manage_lockfile, '_lock_file')
        if os.path.exists(LOCK_FILE):
            os.remove(LOCK_FILE)


def run_orchestrator():
    # 1. Setup logging FIRST (before any output)
    # CLI arg takes priority over env var
    cli_log_level = getattr(args, 'logLevel', None)
    orbiter_log_level = cli_log_level or os.environ.get("ORBITER_LOG_LEVEL", "INFO").upper()
    
    # Use module name as logger name (dynamic based on calling module)
    import __main__
    module_name = getattr(__main__, '__name__', 'orbiter.main')
    # Strip .py if script was invoked directly
    if module_name.endswith('.py'):
        module_name = module_name[:-3]
    # Use "Main" for main.py, otherwise use module name
    logger_name = "orbiter.main"
    
    root = get_project_root()  # Get root path first
    logger = setup_logging(root, log_level=orbiter_log_level, logger_name=logger_name)
    
    # Log CLI args at INFO level (always, regardless of log level)
    logger.info(f"📋 CLI: caller={args.caller} logLevel={args.logLevel}")
    
    # 2. Pre-flight (with proper logging)
    from orbiter.utils.version import load_version
    logger.info(f"✨ ORBITER v{load_version(root)} | PID: {os.getpid()}")
    project_root, context = bootstrap()
    
    # Log bootstrap results with DEBUG details
    from orbiter.utils.system import get_manifest, get_constants, get_global_config
    import getpass
    import pwd
    
    manifest = get_manifest()
    constants = get_constants()
    global_cfg = get_global_config()
    
    import json
    import time
    entry_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry_timezone = time.tzname[0]  # 'IST' on Linux
    try:
        process_user = pwd.getpwuid(os.getuid()).pw_name
    except:
        process_user = getpass.getuser()
     
    # Capture cwd BEFORE any chdir happens
    trigger_dir = os.getcwd()
    
    try:
        # 3. Acquire Lock
        manage_lockfile(project_root, 'acquire')
 
        try:
            # 4. Execute
            app = OrbiterApp(project_root, context)
            app.start()
            # logger.info("🚀 OrbiterApp NOT started (commented out for testing)")
        finally:
            # 5. Cleanup
            manage_lockfile(project_root, 'release')

    except Exception as e:
        logger.critical(f"💥 CRITICAL SYSTEM FAILURE: {e}\n{traceback.format_exc()}")
        raise


if __name__ == "__main__":
    run_orchestrator()