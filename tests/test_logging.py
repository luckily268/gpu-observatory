import logging
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import server


class CollectorLoggingTests(unittest.TestCase):
    def test_rotation_has_bounded_backups(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "monitor.log"
            handler = server.make_log_handler(path)
            self.assertEqual(handler.maxBytes, 5 * 1024 * 1024)
            self.assertEqual(handler.backupCount, 3)
            handler.maxBytes = 256
            try:
                for _ in range(60):
                    handler.handle(logging.LogRecord("test", logging.INFO, "", 0, "message " * 10, (), None))
            finally:
                handler.close()
            self.assertEqual(len(list(Path(directory).glob("monitor.log*"))), 4)
            self.assertFalse((Path(directory) / "monitor.log.4").exists())

    def test_access_logs_opt_in_and_exclude_request_data(self):
        request = SimpleNamespace(server=SimpleNamespace(access_log=False))
        with patch.object(server.LOG, "info") as info:
            server.MonitorHandler.log_request(request, 200)
            info.assert_not_called()
            request.server.access_log = True
            server.MonitorHandler.log_request(request, 401)
            info.assert_called_once_with("HTTP response %s", 401)
