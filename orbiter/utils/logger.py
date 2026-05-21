# orbiter/utils/logger.py

import os
import sys
import logging
from datetime import datetime
from orbiter.utils.system import get_manifest, get_constants

# Global cache for project_root
_PROJECT_ROOT_CACHE = None
_LOGGING_INITIALIZED = False

# Define custom TRACE level
TRACE_LEVEL_NUM = 5  # Below DEBUG (10)
logging.addLevelName(TRACE_LEVEL_NUM, 'TRACE')

LOG_LEVELS = {
    "TRACE": TRACE_LEVEL_NUM,
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}

def trace(self, message, *args, **kws):
    if self.isEnabledFor(TRACE_LEVEL_NUM):
        self._log(TRACE_LEVEL_NUM, message, args, **kws)

logging.Logger.trace = trace

class LoggerWriter:
    """Helper class to redirect stdout/stderr to a logger."""
    def __init__(self, level, raw=False):
        self.level = level
        self.raw = raw
    def write(self, message):
        if message and message.strip():
            self.level(message.strip())
    def flush(self):
        pass

def _get(d: dict, category: str, key: str, default=None):
    """Helper to get nested dict value."""
    return d.get(category, {}).get(key, default)

# Class-based logger - use self.__class__.__name__ for the logger name
class Logger:
    """Base class for class-based logging.
    
    Usage:
        class MyClass(Logger):
            def __init__(self, project_root):
                super().__init__(project_root)
                self.logger.info("Hello")  # Logs as "MyClass"
    """
    def __init__(self, project_root: str = None, log_level: str = "INFO", logger_name: str = None):
        from orbiter.utils.logger import setup_logging
        if logger_name is None:
            logger_name = self.__class__.__name__
        self.logger = setup_logging(project_root, log_level, logger_name)

def setup_logging(project_root: str = None, log_level: str = "INFO", logger_name: str = None) -> logging.Logger:
    """Setup dual logging with paths from manifest.json and configurable level."""
    global _PROJECT_ROOT_CACHE, _LOGGING_INITIALIZED
    
    # Skip if already initialized (use cached logger)
    if _LOGGING_INITIALIZED:
        return logging.getLogger(logger_name or "orbiter.main")
    
    _LOGGING_INITIALIZED = True
    
    # Use cached project_root if not provided
    if project_root is None:
        if _PROJECT_ROOT_CACHE is None:
            from orbiter.utils.system import get_project_root
            project_root = get_project_root()
        else:
            project_root = _PROJECT_ROOT_CACHE
    else:
        _PROJECT_ROOT_CACHE = project_root
    
    # CRITICAL: Disable "Logging error" messages BEFORE any logging setup
    logging.raiseExceptions = False
    
    manifest = get_manifest()
    constants = get_constants()
    
    log_rel_path = manifest.get('structure', {}).get('logs', 'logs/system')
    log_dir = os.path.join(project_root, log_rel_path)
    os.makedirs(log_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Use passed logger_name, fall back to constants only if not provided
    log_name = logger_name or _get(constants, 'magicStrings', 'log_name', 'ORBITER')
    log_file = os.path.join(log_dir, f"{log_name.lower()}_{timestamp}.log")

    # Convert string log level to logging module constant
    numeric_level = LOG_LEVELS.get(log_level.upper(), logging.INFO)

    # Set external API loggers to same level
    for ext_logger in ("NorenRestApiPy", "urllib3", "websocket", "websockets"):
        logging.getLogger(ext_logger).setLevel(numeric_level)

    # Configure root logger - all child loggers will inherit handlers/format from root
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    root_logger.handlers = [
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
    
    # Set format on root handler
    for h in root_logger.handlers:
        h.setFormatter(logging.Formatter('%(asctime)s | %(levelname)-8s | %(name)-12s | %(message)s'))
    
    # Return Main logger (child of root) - will delegate to root handlers due to propagation
    l = logging.getLogger(log_name)
    l.setLevel(numeric_level)
    l.propagate = True  # Default, but explicit
    
    sys.stdout = LoggerWriter(l.info, raw=True)
    sys.stderr = LoggerWriter(l.error)
    return l
