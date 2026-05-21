# orbiter/core/app_builder.py

import logging
from typing import Any
from orbiter.core.engine.session.session_manager import SessionManager
from orbiter.core.engine.rule.rule_manager import RuleManager
from orbiter.core.engine.action.action_manager import ActionManager
from orbiter.utils.constants_manager import ConstantsManager
from orbiter.utils.system import get_manifest

logger = logging.getLogger(__name__)


class AppContext:
    """Container for all app dependencies."""
    def __init__(
        self,
        project_root: str,
        context: dict,
        session_manager,
        action_manager,
        rule_manager,
        constants: ConstantsManager = None
    ):
        self.project_root: str = project_root
        self.context: dict = context
        self.session_manager = session_manager
        self.action_manager = action_manager
        self.rule_manager = rule_manager
        self.engine = None
        self.initialized = False
        self.logged_in = False
        self.constants = constants or ConstantsManager.get_instance()

    def register_engine(self, engine):
        self.engine = engine
        self.rule_manager.register_provider(lambda: self.session_manager.get_session_facts())
        self.rule_manager.register_provider(lambda: self._get_engine_facts())

    def _get_engine_facts(self):
        if self.engine and hasattr(self.engine.state, 'get_portfolio_facts'):
            return self.engine.state.get_portfolio_facts()
        return {}


class AppBuilder:
    """Builds and wires all app dependencies."""

    @staticmethod
    def build(project_root: str, context: dict) -> AppContext:
        """Build the application context with all dependencies."""
        logger.info("Building application context...")

        mode = context.get('mode', 'simulation')
        paper_trade = (mode != 'live')

        session_manager = SessionManager(
            project_root,
            paper_trade=paper_trade,
            strategy_id=context.get('strategyid'),
            context=context
        )
        
        # Force market open when in simulation mode
        if mode == 'simulation':
            session_manager._force_market_open = True
        
        # Set troubleshoot mode flag
        if context.get('troubleshoot'):
            session_manager._troubleshoot_mode = True
        
        action_manager = ActionManager()
        
        rules_path = session_manager.get_active_rules_file()
        rule_manager = RuleManager(project_root, rules_path, session_manager)

        constants = ConstantsManager.get_instance()
        
        return AppContext(
            project_root=project_root,
            context=context,
            session_manager=session_manager,
            action_manager=action_manager,
            rule_manager=rule_manager,
            constants=constants
        )

    @staticmethod
    def setup_engine(ctx: AppContext, engine: Any, app: Any = None) -> None:
        """Wire up engine after it's built."""
        ctx.engine = engine
        ctx.register_engine(engine)
        ctx.initialized = True
