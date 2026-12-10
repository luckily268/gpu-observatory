import contextlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import server


class FakeProcess:
    pid = 42

    def __init__(self):
        self.created = 1000
        self.seconds = 1

    def oneshot(self):
        return contextlib.nullcontext()

    def create_time(self):
        return self.created

    def cpu_times(self):
        return SimpleNamespace(user=self.seconds, system=0)

    def memory_info(self):
        return SimpleNamespace(rss=512 * 1024 ** 2)

    def name(self):
        return "worker"

    def username(self):
        return "tester"

    def status(self):
        return "running"


class CPUProcessTests(unittest.TestCase):
    def test_deltas_across_threads_and_reused_pid(self):
        process = FakeProcess()
        sampler = server.CPUProcessSampler()
        with patch.object(server.psutil, "process_iter", return_value=[process]), patch.object(server.time, "monotonic", side_effect=[10, 12, 14]):
            first, count = sampler.collect(1024 ** 3)
            self.assertEqual(count, 1)
            self.assertIsNone(first[0]["cpuPercent"])
            self.assertEqual(first[0]["memoryPercent"], 50)
            process.seconds = 4
            second, _ = sampler.collect(1024 ** 3)
            self.assertEqual(second[0]["cpuPercent"], 150)
            process.created = 1100
            third, _ = sampler.collect(1024 ** 3)
            self.assertIsNone(third[0]["cpuPercent"])

    def test_process_exit_and_permissions_do_not_abort_sample(self):
        class Exited(FakeProcess):
            def cpu_times(self):
                raise server.psutil.NoSuchProcess(self.pid)

        class Restricted(FakeProcess):
            def username(self):
                raise server.psutil.AccessDenied(self.pid)

        with patch.object(server.psutil, "process_iter", return_value=[Exited(), Restricted()]):
            rows, count = server.CPUProcessSampler().collect(1024 ** 3)
            self.assertEqual(count, 1)
            self.assertIsNone(rows[0]["user"])

    def test_cpu_processes_collected_without_nvidia_driver(self):
        with patch.object(server, "run_nvidia", side_effect=FileNotFoundError), patch.object(server.CPU_SAMPLER, "collect", return_value=([{"pid": 42}], 1)):
            node = server.collect_local()
            self.assertEqual(node["cpuProcesses"][0]["pid"], 42)
            self.assertEqual(node["gpus"], [])
