"""
Vendored HLS chunker (``chunkey``).

The ``hls`` profile is seeded inactive and has never produced output on any measured
tenant, so the live path cannot be exercised. These tests fix its output contract
(manifest content, S3 keys, URL shape, padding arithmetic) with S3 and ffprobe stubbed.
"""
import os
import shutil
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from chunkey import Chunkey, Globals
from chunkey.encode_pipeline import VideoPipeline

VIDEO_ID = 'XXXXXXXX2016-V00TEST'


class ChunkeyWrapperTests(TestCase):

    def test_profiles_and_segment_length_are_loaded(self):
        settings = Globals()
        self.assertEqual(len(settings.TRANSCODE_PROFILES), 7)
        self.assertEqual(settings.HLS_TIME, 9)

    def test_without_a_source_file_nothing_runs(self):
        self.assertFalse(Chunkey().complete)

    def test_manifest_name_gets_the_m3u8_suffix(self):
        with patch('chunkey.VideoPipeline') as pipeline_cls:
            pipeline_cls.return_value.run.return_value = True
            pipeline_cls.return_value.manifest_url = 'https://example/x.m3u8'
            chunk = Chunkey(mezz_file='/tmp/x.mp4', manifest='custom', DELIVER_BUCKET='b')
        self.assertEqual(pipeline_cls.return_value.manifest, 'custom.m3u8')
        self.assertTrue(chunk.complete)
        self.assertEqual(chunk.manifest_url, 'https://example/x.m3u8')

    def test_delivery_settings_reach_the_pipeline(self):
        with patch('chunkey.VideoPipeline') as pipeline_cls:
            Chunkey(mezz_file='/tmp/x.mp4', DELIVER_BUCKET='bucket', ACCESS_KEY_ID='k', SECRET_ACCESS_KEY='s')
        settings = pipeline_cls.call_args[1]['settings']
        self.assertEqual((settings.DELIVER_BUCKET, settings.ACCESS_KEY_ID, settings.SECRET_ACCESS_KEY),
                         ('bucket', 'k', 's'))


class VideoPipelineTests(TestCase):

    def setUp(self):
        super().setUp()
        self.workdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.workdir, True)
        self.settings = Globals(work_dir=self.workdir)
        self.settings.DELIVER_BUCKET = 'deliver-bucket'
        self.pipeline = VideoPipeline(
            mezz_file=os.path.join(self.workdir, VIDEO_ID + '.mp4'), settings=self.settings, clean=False,
        )
        os.makedirs(self.pipeline.video_root)

    def _touch(self, name, size=0):
        with open(os.path.join(self.pipeline.video_root, name), 'wb') as handle:
            handle.write(b'x' * size)

    def _probe_returning(self, resolution=None, duration=1.0):
        def probe(VideoFileObject):
            VideoFileObject.resolution = resolution
            VideoFileObject.duration = duration
            return VideoFileObject
        return patch('chunkey.encode_pipeline.util_functions.probe_video', side_effect=probe)

    # --- padding arithmetic -------------------------------------------------

    def test_sixteen_nine_source_is_only_scaled(self):
        with self._probe_returning('1280x720'):
            command = self.pipeline._scalar_commands({'scale': '1920:1080'})
        self.assertEqual(command, '-vf scale=1920:1080')

    def test_four_three_source_is_pillarboxed(self):
        with self._probe_returning('640x480'):
            command = self.pipeline._scalar_commands({'scale': '1920:1080'})
        self.assertEqual(command, '-vf scale=1440:1080,pad=1920:1080:240:0 ')

    def test_ultra_wide_source_is_letterboxed(self):
        with self._probe_returning('1920x800'):
            command = self.pipeline._scalar_commands({'scale': '1920:1080'})
        self.assertEqual(command, '-vf scale=1920:800,pad=1920:1080:0:140')

    # --- ffmpeg commands ----------------------------------------------------

    def test_one_hls_command_per_profile(self):
        with self._probe_returning('1280x720'):
            self.pipeline._generate_encode()
        self.assertEqual(len(self.pipeline.encode_list), 7)
        top = ' '.join(self.pipeline.encode_list[0])
        self.assertIn('-c:v libx264', top)
        self.assertIn('-crf 17', top)
        self.assertIn('-f hls -hls_time 9 -hls_list_size 0 -s 1920x1080', top)
        self.assertEqual(self.pipeline.encode_list[0][-1],
                         os.path.join(self.pipeline.video_root, VIDEO_ID + '_0_.m3u8'))

    def test_hostile_mezz_path_stays_one_argument(self):
        mezz_file = os.path.join(self.workdir, "clip'; touch MARK; echo ' x.mp4")
        pipeline = VideoPipeline(mezz_file=mezz_file, settings=self.settings, clean=False)
        with self._probe_returning('1280x720'):
            pipeline._generate_encode()
        self.assertEqual(pipeline.encode_list[0][3], mezz_file)

    # --- manifest -----------------------------------------------------------

    def test_bandwidth_is_the_largest_segment_over_nine(self):
        self._touch(VIDEO_ID + '_4_000.ts', size=900)
        self._touch(VIDEO_ID + '_4_001.ts', size=1800)
        self._touch(VIDEO_ID + '_5_000.ts', size=9000)
        self.assertEqual(self.pipeline._determine_bandwidth('4'), 200.0)

    def test_manifest_lists_every_profile_with_resolution(self):
        self.pipeline._manifest_data()
        self.assertEqual(len(self.pipeline.manifest_data), 7)
        first = self.pipeline.manifest_data[0]
        self.assertEqual((first.ts_manifest, first.resolution), (VIDEO_ID + '_0_.m3u8', '1920x1080'))

    def test_manifest_file_content(self):
        self._touch(VIDEO_ID + '_0_000.ts', size=900)
        self.pipeline._manifest_data()
        with self._probe_returning(duration=9.0):
            self.pipeline._manifest_generate()
        with open(os.path.join(self.pipeline.video_root, self.pipeline.manifest)) as handle:
            lines = handle.read().splitlines()
        self.assertEqual(lines[0], '#EXTM3U')
        self.assertEqual(lines[1], '#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=100,RESOLUTION=1920x1080')
        self.assertEqual(lines[2], VIDEO_ID + '_0_.m3u8')
        self.assertEqual(len(lines), 1 + 2 * 7)

    def test_corrupt_segments_are_dropped_before_the_manifest_is_written(self):
        self._touch(VIDEO_ID + '_0_000.ts', size=10)
        self.pipeline.manifest_data = []
        with self._probe_returning(duration=None):
            self.pipeline._manifest_generate()
        self.assertFalse(os.path.exists(os.path.join(self.pipeline.video_root, VIDEO_ID + '_0_000.ts')))

    def test_empty_segments_are_dropped_without_probing(self):
        self._touch(VIDEO_ID + '_0_000.ts', size=0)
        self.pipeline.manifest_data = []
        with patch('chunkey.encode_pipeline.util_functions.probe_video') as probe:
            self.pipeline._manifest_generate()
        probe.assert_not_called()
        self.assertFalse(os.path.exists(os.path.join(self.pipeline.video_root, VIDEO_ID + '_0_000.ts')))

    def test_ffprobe_failure_keeps_segments(self):
        """SIGSEGV / non-zero ffprobe must not wipe every .ts before upload."""
        self._touch(VIDEO_ID + '_0_000.ts', size=10)
        self.pipeline.manifest_data = []

        def probe(VideoFileObject):
            VideoFileObject.duration = None
            VideoFileObject.ffprobe_ok = False
            return VideoFileObject

        with patch('chunkey.encode_pipeline.util_functions.probe_video', side_effect=probe):
            self.pipeline._manifest_generate()
        self.assertTrue(os.path.exists(os.path.join(self.pipeline.video_root, VIDEO_ID + '_0_000.ts')))

    # --- upload -------------------------------------------------------------

    def _upload(self, **settings):
        for key, value in settings.items():
            setattr(self.settings, key, value)
        self._touch(VIDEO_ID + '_0_000.ts', size=10)
        self._touch(self.pipeline.manifest, size=10)
        self._touch('.hidden', size=10)
        with patch('chunkey.encode_pipeline.boto3.client') as client_factory:
            self.assertTrue(self.pipeline._upload_transport())
        return client_factory

    def test_upload_keys_acl_and_default_credentials(self):
        factory = self._upload()
        factory.assert_called_once_with('s3')
        uploads = factory.return_value.upload_file.call_args_list
        self.assertEqual(sorted(c[1]['Key'] for c in uploads),
                         sorted([VIDEO_ID + '/' + VIDEO_ID + '_0_000.ts', VIDEO_ID + '/' + VIDEO_ID + '.m3u8']))
        for upload in uploads:
            self.assertEqual(upload[1]['Bucket'], 'deliver-bucket')
            self.assertEqual(upload[1]['ExtraArgs'], {'ACL': 'public-read'})

    def test_hidden_files_are_not_uploaded(self):
        factory = self._upload()
        names = [os.path.basename(c[1]['Filename']) for c in factory.return_value.upload_file.call_args_list]
        self.assertNotIn('.hidden', names)

    def test_explicit_credentials_are_passed_to_boto3(self):
        factory = self._upload(ACCESS_KEY_ID='key', SECRET_ACCESS_KEY='secret')
        factory.assert_called_once_with('s3', aws_access_key_id='key', aws_secret_access_key='secret')

    def test_manifest_url_without_delivery_root(self):
        self._upload()
        self.assertEqual(
            self.pipeline.manifest_url,
            'https://s3.amazonaws.com/deliver-bucket/%s/%s.m3u8' % (VIDEO_ID, VIDEO_ID),
        )

    def test_manifest_url_and_keys_with_delivery_root(self):
        factory = self._upload(DELIVER_ROOT='hls')
        self.assertEqual(
            self.pipeline.manifest_url,
            'https://s3.amazonaws.com/deliver-bucket/hls/%s/%s.m3u8' % (VIDEO_ID, VIDEO_ID),
        )
        keys = [c[1]['Key'] for c in factory.return_value.upload_file.call_args_list]
        self.assertTrue(all(key.startswith('hls/' + VIDEO_ID + '/') for key in keys))

    # --- orchestration ------------------------------------------------------

    def test_run_executes_stages_in_order_and_cleans_up(self):
        calls = []
        stages = ['_generate_encode', '_execute_encode', '_manifest_data', '_manifest_generate', '_clean_workspace']
        patchers = [patch.object(VideoPipeline, name, side_effect=lambda n=name: calls.append(n)) for name in stages]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        with patch.object(VideoPipeline, '_upload_transport', side_effect=lambda: calls.append('_upload') or True):
            self.assertTrue(self.pipeline.run())
        self.assertEqual(calls, ['_generate_encode', '_execute_encode', '_manifest_data',
                                 '_manifest_generate', '_upload', '_clean_workspace'])
        self.assertTrue(self.pipeline.file_delivered)

    def test_unreachable_source_url_stops_the_run(self):
        self.pipeline.mezz_file = 'https://example.invalid/video.mp4'
        with patch('chunkey.encode_pipeline.requests.head', return_value=SimpleNamespace(status_code=404)):
            self.assertFalse(self.pipeline.run())
