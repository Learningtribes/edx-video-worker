"""
Parsing of real ``ffprobe`` output by the worker and the vendored chunker.

``ffprobe`` is replaced by a script that prints output captured from the pinned
ffmpeg 4.2.1-static binary. Every other test mocks these code paths away, so
this is the only place where the bytes/str boundary of ``subprocess`` is crossed.
"""
import os
import shutil
import stat
import tempfile
import textwrap
from unittest import TestCase
from unittest.mock import patch

from chunkey.util_functions import parse_ffprobe_resolution, probe_video
from video_worker.validate import ValidateVideo

# ffprobe 4.2.1-static on a 3 s, 640x360, 24 fps H.264 + AAC mp4
FFPROBE_OK = textwrap.dedent("""\
    Input #0, mov,mp4,m4a,3gp,3g2,mj2, from '/tmp/t.mp4':
      Metadata:
        major_brand     : isom
        minor_version   : 512
        compatible_brands: isomiso2avc1mp41
        encoder         : Lavf58.29.100
      Duration: 00:00:03.02, start: 0.000000, bitrate: 139 kb/s
        Stream #0:0(und): Video: h264 (High) (avc1 / 0x31637661), yuv420p, 640x360 [SAR 1:1 DAR 16:9], 55 kb/s, 24 fps, 24 tbr, 12288 tbn, 48 tbc (default)
        Metadata:
          handler_name    : VideoHandler
        Stream #0:1(und): Audio: aac (LC) (mp4a / 0x6134706D), 44100 Hz, mono, fltp, 75 kb/s (default)
        Metadata:
          handler_name    : SoundHandler
    """)

FFPROBE_CORRUPT = "/tmp/t.mp4: Invalid data found when processing input\n"


class FfprobeParsingTests(TestCase):

    def setUp(self):
        super().setUp()
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.media = os.path.join(self.tmp, 't.mp4')
        with open(self.media, 'wb') as handle:
            handle.write(b'not really a video')
        path_patcher = patch.dict(os.environ, {'PATH': self.tmp + os.pathsep + os.environ['PATH']})
        path_patcher.start()
        self.addCleanup(path_patcher.stop)

    def _fake_ffprobe(self, output):
        canned = os.path.join(self.tmp, 'ffprobe.out')
        with open(canned, 'w') as handle:
            handle.write(output)
        script = os.path.join(self.tmp, 'ffprobe')
        with open(script, 'w') as handle:
            handle.write('#!/bin/sh\ncat "%s"\n' % canned)
        os.chmod(script, os.stat(script).st_mode | stat.S_IEXEC)

    def test_valid_file_passes_validation(self):
        self._fake_ffprobe(FFPROBE_OK)
        self.assertTrue(ValidateVideo(self.media).valid)

    def test_corrupt_file_fails_validation(self):
        self._fake_ffprobe(FFPROBE_CORRUPT)
        self.assertFalse(ValidateVideo(self.media).valid)

    def test_video_attributes_are_extracted(self):
        self._fake_ffprobe(FFPROBE_OK)
        validator = ValidateVideo.__new__(ValidateVideo)
        validator.filepath = self.media
        attributes = validator.get_video_attributes()
        self.assertEqual(attributes['resolution'], '640x360')
        self.assertAlmostEqual(attributes['duration'], 3.02)
        self.assertEqual(attributes['filesize'], len(b'not really a video'))

    def test_resolution_parser_ignores_fourcc_hex_tokens(self):
        self.assertIsNone(parse_ffprobe_resolution('(avc1 / 0x31637661)'))
        self.assertEqual(parse_ffprobe_resolution(' 640x360 [SAR 1:1 DAR 16:9]'), '640x360')

    def test_chunkey_probe_reads_duration_bitrate_and_resolution(self):
        self._fake_ffprobe(FFPROBE_OK)

        class Probed:
            filepath = self.media
            duration = bitrate = resolution = None

        result = probe_video(VideoFileObject=Probed())
        self.assertAlmostEqual(result.duration, 3.02)
        self.assertEqual(result.bitrate, 139.0)
        self.assertEqual(result.resolution, '640x360')
