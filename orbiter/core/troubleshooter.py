# orbiter/core/troubleshooter.py

import logging

logger = logging.getLogger(__name__)


class Troubleshooter:
    def __init__(self, max_loops=10):
        self.counter = 0
        self.max_loops = max_loops

    def should_continue(self, app):
        self.counter += 1
        if self.counter >= self.max_loops:
            logger.warning(f"🛑 Troubleshoot mode: {self.max_loops} loops reached, exiting.")
            return False
        return True