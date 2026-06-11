#!/usr/bin/env python3
"""
🧪 Test Suite for app.py - OrbiterApp Core Application

Tests OrbiterApp lifecycle and behavior:
- Initialization (setup, context building)
- Start/run/stop lifecycle
- Mode handling (simulation vs live)
- Engine initialization
- Login flow
- Error handling and edge cases

Coverage:
- Positive scenarios (normal flow)
- Negative scenarios (failures, errors)
- Edge cases (None values, empty inputs)
"""
import unittest
from unittest.mock import patch, MagicMock, PropertyMock, call
import os
import sys
import threading

# Ensure project root is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(os.path.dirname(current_dir)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


class TestOrbiterAppInitialization(unittest.TestCase):
    """Tests for OrbiterApp.__init__()"""
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_initializes_with_project_root_and_context(self, mock_logging, mock_services_class, mock_builder):
        """Positive: App initializes correctly with valid inputs"""
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        mock_ctx = MagicMock()
        mock_builder.build.return_value = mock_ctx
        
        from orbiter.core.app import OrbiterApp
        app = OrbiterApp(project_root, {'strategyCode': 'N1'})
        
        self.assertEqual(app.ctx, mock_ctx)
        self.assertFalse(app.initialized)
        self.assertFalse(app.logged_in)
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_sets_running_event_on_init(self, mock_logging, mock_services_class, mock_builder):
        """Positive: _running event is set on initialization"""
        mock_builder.build.return_value = MagicMock()
        
        from orbiter.core.app import OrbiterApp
        app = OrbiterApp(project_root, {})
        
        self.assertTrue(app._running.is_set())
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_sets_troubleshooter_when_troubleshoot_flag_set(self, mock_logging, mock_services_class, mock_builder):
        """Positive: Troubleshooter is created when troubleshoot=True"""
        mock_builder.build.return_value = MagicMock()
        
        from orbiter.core.app import OrbiterApp
        app = OrbiterApp(project_root, {'troubleshoot': True})
        
        self.assertIsNotNone(app._troubleshooter)
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_no_troubleshooter_when_troubleshoot_not_set(self, mock_logging, mock_services_class, mock_builder):
        """Positive: No troubleshooter when troubleshoot=False or not set"""
        mock_builder.build.return_value = MagicMock()
        
        from orbiter.core.app import OrbiterApp
        app = OrbiterApp(project_root, {})
        
        self.assertIsNone(app._troubleshooter)
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_registers_reporting_service(self, mock_logging, mock_services_class, mock_builder):
        """Positive: ReportingService is registered with AncillaryServiceManager"""
        mock_ctx = MagicMock()
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        from orbiter.core.app import OrbiterApp
        OrbiterApp(project_root, {})
        
        mock_services_instance.register.assert_called_once()


class TestOrbiterAppSetup(unittest.TestCase):
    """Tests for OrbiterApp.setup()"""
    
    def setUp(self):
        """Reset module state"""
        # Clear cached imports
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.EngineFactory')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_setup_succeeds_in_simulation_mode(self, mock_logging, mock_services_class, mock_builder, mock_factory):
        """Positive: setup() succeeds with mode=simulation"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {'mode': 'simulation'}
        mock_ctx.constants.get.return_value = "✅ Engine initialized."
        mock_builder.build.return_value = mock_ctx
        
        mock_engine = MagicMock()
        mock_factory.build_engine.return_value = mock_engine
        
        app = OrbiterApp(project_root, {'mode': 'simulation'})
        result = app.setup()
        
        self.assertTrue(result)
        self.assertTrue(app.initialized)
        mock_builder.setup_engine.assert_called_once()
    
    @patch('orbiter.core.app.EngineFactory')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_setup_succeeds_in_live_mode(self, mock_logging, mock_services_class, mock_builder, mock_factory):
        """Positive: setup() succeeds with mode=live (real_broker_trade=True)"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {'mode': 'live'}
        mock_ctx.constants.get.return_value = "✅ Engine initialized."
        mock_builder.build.return_value = mock_ctx
        
        mock_engine = MagicMock()
        mock_factory.build_engine.return_value = mock_engine
        
        app = OrbiterApp(project_root, {'mode': 'live'})
        result = app.setup()
        
        self.assertTrue(result)
        # Verify real_broker_trade=True was passed
        _, kwargs = mock_factory.build_engine.call_args
        self.assertTrue(kwargs.get('real_broker_trade'))
        self.assertFalse(kwargs.get('mock_data'))
    
    @patch('orbiter.core.app.EngineFactory')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_setup_sets_real_broker_trade_false_in_simulation(self, mock_logging, mock_services_class, mock_builder, mock_factory):
        """Positive: simulation mode sets real_broker_trade=False"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {'mode': 'simulation'}
        mock_ctx.constants.get.return_value = "✅ Engine initialized."
        mock_builder.build.return_value = mock_ctx
        
        mock_engine = MagicMock()
        mock_factory.build_engine.return_value = mock_engine
        
        app = OrbiterApp(project_root, {'mode': 'simulation'})
        app.setup()
        
        _, kwargs = mock_factory.build_engine.call_args
        self.assertFalse(kwargs.get('real_broker_trade'))
        self.assertTrue(kwargs.get('mock_data'))
    
    @patch('orbiter.core.app.EngineFactory')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_setup_fails_when_engine_factory_raises(self, mock_logging, mock_services_class, mock_builder, mock_factory):
        """Negative: setup() fails when EngineFactory raises exception"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {'mode': 'simulation'}
        mock_ctx.constants.get.return_value = "❌ Setup failed"
        mock_builder.build.return_value = mock_ctx
        
        mock_factory.build_engine.side_effect = ValueError("Engine config error")
        
        app = OrbiterApp(project_root, {'mode': 'simulation'})
        result = app.setup()
        
        self.assertFalse(result)
        self.assertFalse(app.initialized)
    
    @patch('orbiter.core.app.EngineFactory')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_setup_defaults_to_simulation_when_mode_missing(self, mock_logging, mock_services_class, mock_builder, mock_factory):
        """Edge case: setup() defaults to simulation when mode not in context"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}  # No mode specified
        mock_ctx.constants.get.return_value = "✅ Engine initialized."
        mock_builder.build.return_value = mock_ctx
        
        mock_engine = MagicMock()
        mock_factory.build_engine.return_value = mock_engine
        
        app = OrbiterApp(project_root, {})  # Empty context
        result = app.setup()
        
        self.assertTrue(result)
        _, kwargs = mock_factory.build_engine.call_args
        self.assertFalse(kwargs.get('real_broker_trade'))
        self.assertTrue(kwargs.get('mock_data'))


class TestOrbiterAppLogin(unittest.TestCase):
    """Tests for OrbiterApp.login()"""
    
    def setUp(self):
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.AuthService')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_login_returns_true_when_auth_succeeds(self, mock_logging, mock_services_class, mock_builder, mock_auth):
        """Positive: login() returns True on successful authentication"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        mock_engine = MagicMock()
        mock_auth.login.return_value = True
        
        app = OrbiterApp(project_root, {})
        result = app.login()
        
        self.assertTrue(result)
        self.assertTrue(app.logged_in)
        self.assertTrue(app.ctx.logged_in)
    
    @patch('orbiter.core.app.AuthService')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_login_returns_false_when_auth_fails(self, mock_logging, mock_services_class, mock_builder, mock_auth):
        """Negative: login() returns False on failed authentication"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        mock_auth.login.return_value = False
        
        app = OrbiterApp(project_root, {})
        result = app.login()
        
        self.assertFalse(result)
        self.assertFalse(app.logged_in)
        self.assertFalse(app.ctx.logged_in)
    
    @patch('orbiter.core.app.AuthService')
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_login_raises_exception_when_auth_raises(self, mock_logging, mock_services_class, mock_builder, mock_auth):
        """Negative: login() propagates exception from AuthService"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        mock_auth.login.side_effect = RuntimeError("Connection timeout")
        
        app = OrbiterApp(project_root, {})
        
        with self.assertRaises(RuntimeError):
            app.login()


class TestOrbiterAppStart(unittest.TestCase):
    """Tests for OrbiterApp.start()"""
    
    def setUp(self):
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_start_calls_setup_and_run(self, mock_logging, mock_services_class, mock_builder):
        """Positive: start() calls setup() then run()"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.constants.get.return_value = "🚀 Started"
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        app.setup = MagicMock(return_value=True)
        app.run = MagicMock()
        
        app.start()
        
        app.setup.assert_called_once()
        app.run.assert_called_once()
        mock_services_instance.start_all.assert_called_once()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_start_continues_to_run_even_when_setup_returns_false(self, mock_logging, mock_services_class, mock_builder):
        """Negative: start() calls run() even when setup() returns False (current behavior)"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.constants.get.return_value = "🚀 Started"
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        app.setup = MagicMock(return_value=False)
        app.run = MagicMock()
        
        app.start()
        
        app.setup.assert_called_once()
        # Current behavior: run() is called regardless of setup() result
        app.run.assert_called_once()


class TestOrbiterAppRun(unittest.TestCase):
    """Tests for OrbiterApp.run() - main loop"""
    
    def setUp(self):
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_run_exits_when_stop_requested(self, mock_logging, mock_services_class, mock_builder):
        """Positive: run() exits when _running is cleared"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine.state = None
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        app = OrbiterApp(project_root, {})
        app._troubleshoot_check = MagicMock(return_value=True)
        
        # Stop immediately
        app._running.clear()
        app.run()
        
        # Loop should exit without error
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_run_exits_on_troubleshoot_max_iterations(self, mock_logging, mock_services_class, mock_builder):
        """Positive: run() exits when troubleshooter says to stop"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine.state = None
        mock_ctx.constants.get.return_value = "🛑 Stopped"
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        app = OrbiterApp(project_root, {'troubleshoot': True})
        
        # Troubleshooter says stop on first call
        app._troubleshooter.should_continue = MagicMock(return_value=False)
        
        app.run()
        
        app._troubleshooter.should_continue.assert_called_once()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_run_handles_exception_and_shuts_down_engine(self, mock_logging, mock_services_class, mock_builder):
        """Negative: run() handles exception and calls engine.shutdown()"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine = MagicMock()
        mock_ctx.engine.state = MagicMock()
        mock_ctx.engine.shutdown = MagicMock()
        mock_ctx.constants.get.return_value = "💥 Crash"
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        # Make _troubleshoot_check raise an exception
        def raise_error(*args):
            raise RuntimeError("Test error")
        
        app = OrbiterApp(project_root, {})
        app._troubleshoot_check = raise_error
        
        # This should not raise - exception is caught
        app.run()
        
        # Engine shutdown should have been called
        mock_ctx.engine.shutdown.assert_called_once()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_run_handles_engine_none_gracefully(self, mock_logging, mock_services_class, mock_builder):
        """Edge case: run() handles None engine"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine = None  # No engine
        mock_ctx.constants.get.return_value = "Test"
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        app = OrbiterApp(project_root, {})
        app._troubleshoot_check = MagicMock(return_value=True)
        app._running.clear()  # Exit immediately
        
        # Should not raise
        app.run()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_run_handles_engine_state_none_gracefully(self, mock_logging, mock_services_class, mock_builder):
        """Edge case: run() handles engine.state=None"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine.state = None  # State not initialized
        mock_ctx.constants.get.return_value = "Test"
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        app = OrbiterApp(project_root, {})
        app._troubleshoot_check = MagicMock(return_value=True)
        app._running.clear()
        
        # Should not raise
        app.run()


class TestOrbiterAppStop(unittest.TestCase):
    """Tests for OrbiterApp.stop()"""
    
    def setUp(self):
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_stop_clears_running_event(self, mock_logging, mock_services_class, mock_builder):
        """Positive: stop() clears _running event"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        self.assertTrue(app._running.is_set())
        
        app.stop()
        
        self.assertFalse(app._running.is_set())
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_stop_calls_services_stop_all(self, mock_logging, mock_services_class, mock_builder):
        """Positive: stop() calls _services.stop_all()"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        app.stop()
        
        mock_services_instance.stop_all.assert_called_once()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_stop_shuts_down_engine(self, mock_logging, mock_services_class, mock_builder):
        """Positive: stop() shuts down engine if available"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine = MagicMock()
        mock_ctx.engine.shutdown = MagicMock()
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        app.stop()
        
        mock_ctx.engine.shutdown.assert_called_once()
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_stop_handles_no_engine_gracefully(self, mock_logging, mock_services_class, mock_builder):
        """Edge case: stop() handles missing engine"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_ctx.engine = None  # No engine
        mock_builder.build.return_value = mock_ctx
        
        mock_services_instance = MagicMock()
        mock_services_class.return_value = mock_services_instance
        
        app = OrbiterApp(project_root, {})
        
        # Should not raise
        app.stop()


class TestOrbiterAppTroubleshootCheck(unittest.TestCase):
    """Tests for OrbiterApp._troubleshoot_check()"""
    
    def setUp(self):
        modules_to_clear = [k for k in sys.modules.keys() if k.startswith('orbiter.core.app')]
        for mod in modules_to_clear:
            del sys.modules[mod]
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_returns_true_when_no_troubleshooter(self, mock_logging, mock_services_class, mock_builder):
        """Positive: Returns True when troubleshooter not set"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {}
        mock_builder.build.return_value = mock_ctx
        
        app = OrbiterApp(project_root, {})
        
        result = app._troubleshoot_check()
        
        self.assertTrue(result)
    
    @patch('orbiter.core.app.AppBuilder')
    @patch('orbiter.core.app.AncillaryServiceManager')
    @patch('orbiter.utils.logger.setup_logging')
    def test_returns_false_when_troubleshooter_says_stop(self, mock_logging, mock_services_class, mock_builder):
        """Positive: Returns False when troubleshooter.should_continue returns False"""
        from orbiter.core.app import OrbiterApp
        
        mock_ctx = MagicMock()
        mock_ctx.context = {'troubleshoot': True}
        mock_builder.build.return_value = mock_ctx
        
        mock_logger = MagicMock()
        mock_logging.return_value = mock_logger
        
        app = OrbiterApp(project_root, {'troubleshoot': True})
        app._troubleshooter.should_continue = MagicMock(return_value=False)
        
        result = app._troubleshoot_check()
        
        self.assertFalse(result)
        # Running should be cleared
        self.assertFalse(app._running.is_set())


class TestOrbiterAppSourceIntegrity(unittest.TestCase):
    """Source code inspection tests - detect commented-out code"""
    
    def test_login_method_exists_in_source(self):
        """Fails if login() method is removed from app.py"""
        app_path = os.path.join(project_root, 'orbiter', 'core', 'app.py')
        with open(app_path, 'r') as f:
            source = f.read()
        
        self.assertIn('def login', source, 
            "login() method definition not found in app.py!")
    
    def test_setup_method_exists_in_source(self):
        """Fails if setup() method is removed from app.py"""
        app_path = os.path.join(project_root, 'orbiter', 'core', 'app.py')
        with open(app_path, 'r') as f:
            source = f.read()
        
        self.assertIn('def setup', source,
            "setup() method definition not found in app.py!")
    
    def test_run_method_exists_in_source(self):
        """Fails if run() method is removed from app.py"""
        app_path = os.path.join(project_root, 'orbiter', 'core', 'app.py')
        with open(app_path, 'r') as f:
            source = f.read()
        
        self.assertIn('def run', source,
            "run() method definition not found in app.py!")


if __name__ == '__main__':
    unittest.main(verbosity=2)