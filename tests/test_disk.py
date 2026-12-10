from types import SimpleNamespace
import unittest
from unittest.mock import patch

import server


class DirectoryDiskTests(unittest.TestCase):
    def test_selects_nested_mount_for_current_directory(self):
        root = server.os.path.abspath('disk-test-root')
        nested = server.os.path.join(root, 'workspace')
        partitions = [
            SimpleNamespace(device='root-device', mountpoint=root, fstype='ext4'),
            SimpleNamespace(device='data-device', mountpoint=nested, fstype='xfs'),
        ]
        with patch.object(server.psutil, 'disk_usage', return_value=SimpleNamespace(total=1000, used=600, free=350)), patch.object(server.psutil, 'disk_partitions', return_value=partitions):
            disk = server.collect_directory_disk(server.os.path.join(nested, 'experiment'))
        self.assertEqual(disk['device'], 'data-device')
        self.assertEqual(disk['freeBytes'], 350)
        self.assertEqual(disk['usedBytes'], 600)

    def test_missing_disk_permission_preserves_gpu_sample(self):
        with patch.object(server, 'collect_directory_disk', side_effect=PermissionError), patch.object(server, 'run_nvidia', return_value=''):
            node = server.collect_local()
        self.assertIsNone(node['directoryDisk'])
        self.assertTrue(any('磁盘' in warning for warning in node['warnings']))

    def test_unknown_partition_is_explicit(self):
        with patch.object(server.psutil, 'disk_usage', return_value=SimpleNamespace(total=1000, used=600, free=400)), patch.object(server.psutil, 'disk_partitions', return_value=[]):
            disk = server.collect_directory_disk()
        self.assertIsNone(disk['device'])
        self.assertEqual(disk['usedBytes'], 600)
