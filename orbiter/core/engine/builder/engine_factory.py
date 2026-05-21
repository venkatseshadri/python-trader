# orbiter/core/engine/factory.py

import os
import logging
from orbiter.core.broker import BrokerClient
from orbiter.core.broker.mock_client import MockBrokerClient
from orbiter.core.engine.session.state_manager import StateManager
from orbiter.core.engine.runtime.syncer import Syncer
from orbiter.core.engine.runtime.core_engine import Engine
from orbiter.core.engine.action.executor import ActionExecutor
from orbiter.core.engine.action.action_manager import ActionManager
from orbiter.utils.data_manager import DataManager
from orbiter.utils.constants_manager import ConstantsManager
from orbiter.utils.meta_config_manager import MetaConfigManager
from orbiter.core.engine.session.session_manager import SessionManager # Import SessionManager to access its methods

logger = logging.getLogger(__name__)

class EngineFactory:
    """
    Builds the unified trading engine using the DataManager for any file lookups.
    """
    @staticmethod
    def build_engine(session_manager: SessionManager, action_manager: ActionManager, real_broker_trade: bool = False, mock_data: bool = False, context: dict = None):
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - Starting engine build process.")
        constants = ConstantsManager.get_instance()
        meta_config = MetaConfigManager.get_instance(session_manager.project_root)
        
        global_config_schema = meta_config.get_key('global_config_schema')
        project_manifest_schema = meta_config.get_key('project_manifest_schema')

        # Get seg_name from SessionManager's new interface
        seg_name = session_manager.get_active_segment_name()
        if not seg_name:
            logger.error(f"[{EngineFactory.__name__}.build_engine] - No active segment found from SessionManager. Cannot build engine.")
            raise ValueError("Cannot build engine without an active segment.")
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - Active segment: {seg_name}")

        # 1. Load Universe via SessionManager (now gets from strategy bundle)
        universe = session_manager.get_active_universe()
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - Loaded {len(universe)} symbols for universe from strategy bundle.")

        # 2. Load Global and Segment Configurations via DataManager and SessionManager
        global_config = DataManager.load_config(session_manager.project_root, project_manifest_schema.get('mandatory_files_key', 'mandatory_files'), 'global_config')
        
        # Segment config now comes directly from SessionManager (extracted from strategy bundle)
        segment_config = session_manager.get_segment_config() 
        
        # Get strategy parameters (includes top_n, trend_score_threshold, etc.)
        strategy_params = session_manager.get_all_strategy_parameters()
        
        # real_broker_trade=false means paper trading (default safe)
        full_config = {
            **global_config,
            **segment_config,
            **strategy_params,
            'paper_trade': not real_broker_trade,
            'verbose_logs': True
        }
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - Merged full configuration: {full_config}")

        # 3. Initialize Core Components
        # Mode handling: simulation (mock), paper (live data, no orders), live (real trading)
        
        if mock_data:
            logger.info(f"[{EngineFactory.__name__}.build_engine] - Using MOCK broker (mode=simulation)")
            
            # Check for custom mock data file
            mock_data_file = context.get('mock_data_file') if context else None
            if mock_data_file:
                import os
                os.environ['ORBITER_MOCK_DATA_FILE'] = mock_data_file
                logger.info(f"[{EngineFactory.__name__}.build_engine] - Using mock data file: {mock_data_file}")
            
            simulation_date = context.get('simulation_date') if context else None
            strategy_id = context.get('strategyid') if context else None
            
            # For n1/s1 stock strategies, filter out index tokens (NIFTY, BANKNIFTY, etc.)
            # These indices are only needed for n2/s2 strategies that calculate ATM strikes
            client = MockBrokerClient(session_manager.project_root, segment_name=seg_name, simulation_date=simulation_date, strategy_id=strategy_id)
            
            # Log the actual simulation date used (random if not specified)
            actual_date = client._simulation_date
            logger.info(f"[{EngineFactory.__name__}.build_engine] - Simulation date: {actual_date}")
            
            # Update context with actual date for visibility
            if context is not None:
                context['simulation_date'] = actual_date
            
            if strategy_id in ['nifty_fno_topn_trend', 'bsensex_bfo_topn_trend'] or strategy_id in ['n1', 's1', 'x1']:
                # NFO indices (for n1) - updated tokens from Shoonya API
                nfo_index_tokens = {'26000', '26009', '26017', '26037', '26074'}
                # BFO indices (for s1)
                bfo_index_tokens = {'825565', '825571'}  # SENSEX, BANKEX
                
                all_index_tokens = nfo_index_tokens | bfo_index_tokens
                universe = [t for t in universe if t.get('token', '') not in all_index_tokens]
                logger.debug(f"[{EngineFactory.__name__}.build_engine] - Filtered index tokens, {len(universe)} stocks remaining")
            
            # For m1 in simulation mode: only trade GOLD and SILVER (we have data for these)
            if mock_data and (strategy_id == 'mcx_trend_follower' or strategy_id == 'm1'):
                mcx_tokens = {'454818', '457519', '457523', '487664', '457532', '457533', '457534'}
                universe = [t for t in universe if t.get('token', '') in mcx_tokens]
                logger.debug(f"[{EngineFactory.__name__}.build_engine] - Simulation mode: filtered to GOLD/SILVER, {len(universe)} instruments remaining")
            
            # Prime with mock data
            if universe:
                client.prime_candles(universe, lookback_mins=300)  # 300 mins = ~60 candles for ADX warmup
        else:
            # Use real broker (mode=paper or mode=live)
            client = BrokerClient(session_manager.project_root, segment_name=seg_name, real_broker_trade=real_broker_trade)
            logger.debug(f"[{EngineFactory.__name__}.build_engine] - BrokerClient initialized (real_trade={real_broker_trade})")
            
            # Hardcoded NIFTY token mappings only for real broker (not simulation mode)
            client.master.TOKEN_TO_SYMBOL['51714'] = constants.get('constants', 'token_to_symbol_nifty_51714')
            client.master.TOKEN_TO_SYMBOL['NFO|51714'] = constants.get('constants', 'token_to_symbol_nfo_51714')
            logger.debug(f"[{EngineFactory.__name__}.build_engine] - Hardcoded NIFTY token mappings applied.")
        
        state = StateManager(client, universe, full_config, segment_name=seg_name, clear_paper_positions=context.get('clear_paper_positions', False) if context else False)
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - StateManager initialized.")
        
        from orbiter.bot.sheets import log_buy_signals, log_closed_positions, update_active_positions, update_engine_state, get_engine_state
        executor = ActionExecutor(state)
        syncer = Syncer(update_active_positions, update_engine_state, get_engine_state)
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - ActionExecutor and Syncer initialized.")

        # 4. Finalize State and Linkages
        
        state.load_session()
        state.sync_with_broker()
        logger.debug(f"[{EngineFactory.__name__}.build_engine] - Session loaded and synced with broker.")
        
        print(constants.get('constants', 'universe_loaded_msg').format(count=len(universe), segment=seg_name.upper()))
        trade_score_key = global_config_schema.get('trade_score_key', 'trade_score')
        print(constants.get('constants', 'entry_threshold_msg').format(threshold=full_config.get(trade_score_key)))

        logger.info(f"[{EngineFactory.__name__}.build_engine] - Engine build process complete. Returning Engine instance.")
        
        # Get simulation delay (default 1 second per symbol)
        sim_delay = context.get('sim_delay', 1.0) if context else 1.0
        
        return Engine(state, session_manager, action_manager, sim_delay=sim_delay)
