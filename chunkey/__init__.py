"""
Vendored Chunkey HLS chunker (from Learningtribes/chunkey), ported to Python 3 / boto3.

Original: convert an S3/local mezzanine to an HLS stream and upload next to the
mezzanine / delivery bucket. Upstream git dependency is dead; this tree is the
supported copy for the VEDA py313 worker (plan A23 / D23).
"""

import json
import os
import sys

from .encode_pipeline import VideoPipeline


class Chunkey(object):

    def __init__(self, **kwargs):
        self.mezz_file = kwargs.get('mezz_file', None)
        self.manifest = kwargs.get('manifest', None)
        self.manifest_url = None
        self.clean = kwargs.get('clean', True)
        self.settings = Globals()
        for key, value in kwargs.items():
            setattr(self.settings, key, value)
        self.Pipeline = None
        if self.mezz_file is not None:
            self.complete = self._run()
        else:
            self.complete = False

    def _run(self):
        self.Pipeline = VideoPipeline(
            settings=self.settings,
            mezz_file=self.mezz_file,
            clean=self.clean
        )

        if self.manifest is not None:
            if '.m3u8' not in self.manifest:
                self.manifest += '.m3u8'

            self.Pipeline.manifest = self.manifest
        self.complete = self.Pipeline.run()
        self.manifest_url = self.Pipeline.manifest_url
        return self.complete


class Globals(object):
    """
    global variables
    """
    def __init__(self, **kwargs):
        self.workdir = kwargs.get(
            'work_dir',
            os.path.join(os.getcwd(), 'workdir')
        )
        self.encode_profiles = kwargs.get(
            'encode_profiles',
            os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                'encode_profiles.json'
            )
        )
        with open(self.encode_profiles) as encode_data_file:
            encode_data = json.load(encode_data_file)
        self.TRANSCODE_PROFILES = encode_data['ENCODE_PROFILES']
        self.HLS_TIME = encode_data['HLS_TIME']
        self.TARGET_ASPECT_RATIO = float(16) / float(9)
        self.DELIVER_BUCKET = kwargs.get('DELIVER_BUCKET', None)
        self.DELIVER_ROOT = kwargs.get('DELIVER_ROOT', None)
        self.ACCESS_KEY_ID = kwargs.get('ACCESS_KEY_ID', None)
        self.SECRET_ACCESS_KEY = kwargs.get('SECRET_ACCESS_KEY', None)


def main():
    pass


if __name__ == '__main__':
    sys.exit(main())
