# orbiter/core/app.py

import logging
import time
import traceback
import threading
from orbiter.core.app_builder import AppBuilder
from orbiter.core.engine.builder.engine_factory import EngineFactory
from orbiter.core.troubleshooter import Troubleshooter

logger = logging.getLogger(__name__)



class OrbiterApp:
    def __init__(self, project_root: str, context: dict):
        self._running = threading.Event()
        self._running.set()
        self.initialized = False
        self.ctx = AppBuilder.build(project_root, context)
        self.logged_in = False
        self._troubleshooter = Troubleshooter(context.get('troubleshoot_count', 5)) if context.get('troubleshoot') else None

    def start(self):
        logger.info(self.ctx.constants.get('constants', 'app_started_msg', "🚀 Machine Started"))
        self.setup()
        self.run()

    def run(self):
        logger.debug("Entering main application loop.")
        try:
            mode = self.ctx.context.get('mode', 'simulation')
            
            while self._running.is_set():
              	# Call engine.tick() for all modes
              	# - simulation: batch processes all symbols with sim_delay per symbol
              	# - paper/live: processes ticks from live broker (no internal delay)
              	if self.ctx.engine:
              		self.ctx.engine.tick()
              	
              	# Check troubleshoot condition AFTER tick
              	if not self._troubleshoot_check():
              		break
              	
              	# Sleep only in simulation mode - paper/live modes get ticks from broker feed
              	if mode == 'simulation':
              		loop_interval = self.ctx.constants.get('app_settings', 'loop_interval_seconds', 5)
              		time.sleep(loop_interval)
        except Exception as e:
            logger.critical(self.ctx.constants.get('constants', 'app_crash_msg', "💥 App Crash: {error}\n{traceback}").format(error=e, traceback=traceback.format_exc()))
            if hasattr(self.ctx, 'engine') and self.ctx.engine and hasattr(self.ctx.engine, 'shutdown'):
                self.ctx.engine.shutdown(str(e))
        finally:
            logger.info(self.ctx.constants.get('constants', 'app_stopped_msg', "🛑 Machine Stopped"))

    def stop(self):
        logger.debug("Stop requested.")
        self._running.clear()
        if hasattr(self.ctx, 'engine') and self.ctx.engine and hasattr(self.ctx.engine, 'shutdown'):
            self.ctx.engine.shutdown("User initiated stop")

    def setup(self):
        logger.debug("Setting up engine.")
        try:
            # Derive real_broker_trade from mode
            mode = self.ctx.context.get('mode', 'simulation')
            real_broker_trade = (mode == 'live')
            mock_data = (mode == 'simulation')
            
            engine = EngineFactory.build_engine(
                self.ctx.session_manager,
                self.ctx.action_manager,
                real_broker_trade=real_broker_trade,
                mock_data=mock_data,
                context=self.ctx.context,
            )
            
            AppBuilder.setup_engine(self.ctx, engine, self)
            self.initialized = True
            logger.info(self.ctx.constants.get('constants', 'engine_initialized_msg', "✅ Engine initialized."))
            return True
        except Exception as e:
            logger.critical(self.ctx.constants.get('constants', 'setup_failed_msg', "❌ Setup failed: {error}").format(error=e))
            logger.critical(traceback.format_exc())
            return False

    def _troubleshoot_check(self):
        if self._troubleshooter and not self._troubleshooter.should_continue(self):
            self._running.clear()
            return False
        return True

    def login(self):
        self.ctx.logged_in = AuthService.login(self.ctx.engine)
        self.logged_in = self.ctx.logged_in  # Sync with app attribute
        return self.ctx.logged_in
