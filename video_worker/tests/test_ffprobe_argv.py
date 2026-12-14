"""ffprobe must receive the media path as one argv element, never through a shell.

The stand-in ffprobe records its argv so the test can see exactly what arrived.
"""
import os
import shutil
import stat
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from chunkey.util_functions import probe_video
from video_worker.validate import ValidateVideo

HOSTILE_NAMES = [
    "clip'; touch MARK; echo '.mp4",
    'clip$(touch MARK).mp4',
]


class FfprobeArgvTests(TestCase):

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.argv_file = os.path.join(self.tmp, 'argv.txt')
        script = os.path.join(self.tmp, 'ffprobe')
        with open(script, 'w') as handle:
            handle.write('#!/bin/sh\nprintf "%%s\\n" "$@" > "%s"\n' % self.argv_file)
        os.chmod(script, os.stat(script).st_mode | stat.S_IEXEC)
        path_patcher = patch.dict(os.environ, {'PATH': self.tmp + os.pathsep + os.environ['PATH']})
        path_patcher.start()
        self.addCleanup(path_patcher.stop)
        self.workdir = os.path.join(self.tmp, 'work')
        os.mkdir(self.workdir)

    def _media(self, name):
        path = os.path.join(self.workdir, name)
        with open(path, 'wb') as handle:
            handle.write(b'not really a video')
        return path

    def _received_argv(self):
        with open(self.argv_file) as handle:
            return handle.read().splitlines()

    def _assert_no_side_effect(self):
        self.assertFalse(os.path.exists(os.path.join(self.workdir, 'MARK')))

    def test_validate_passes_a_hostile_name_as_one_argument(self):
        for name in HOSTILE_NAMES:
            with self.subTest(name=name):
                path = self._media(name)
                ValidateVideo(filepath=path).validate()
                self.assertEqual(self._received_argv(), ['-hide_banner', path])
                self._assert_no_side_effect()

    def test_probe_video_passes_a_hostile_name_as_one_argument(self):
        for name in HOSTILE_NAMES:
            with self.subTest(name=name):
                path = self._media(name)
                probe_video(SimpleNamespace(filepath=path))
                self.assertEqual(self._received_argv(), ['-hide_banner', path])
                self._assert_no_side_effect()
