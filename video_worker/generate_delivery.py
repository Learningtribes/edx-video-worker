"""
Gets specified Video and Encode object, and delivers file to endpoint
from VEDA_WORK_DIR, retrieves and checks URL, and passes info to objects
"""

import hashlib
import logging
import os
import shutil

from video_worker.global_vars import MULTI_UPLOAD_BARRIER, ENCODE_WORK_DIR
from video_worker.s3_utils import S3Error, s3_client, upload_file
from video_worker.utils import get_config


settings = get_config()
logger = logging.getLogger(__name__)


class Deliverable(object):

    def __init__(self, VideoObject, encode_profile, output_file, **kwargs):
        self.VideoObject = VideoObject
        self.encode_profile = encode_profile
        self.output_file = output_file
        self.jobid = kwargs.get('jobid', None)
        self.workdir = kwargs.get('workdir', None)
        self.endpoint_url = None
        self.hash_sum = 0
        self.upload_filesize = 0
        self.delivered = False

    def run(self):
        """
        Get file particulars, upload to s3
        """
        if self.workdir is None:
            if self.jobid is None:
                self.workdir = ENCODE_WORK_DIR
            else:
                self.workdir = os.path.join(
                    ENCODE_WORK_DIR,
                    self.jobid
                )

        # file size
        self.upload_filesize = os.stat(
            os.path.join(self.workdir, self.output_file)
        ).st_size
        # hash sum
        self.hash_sum = hashlib.md5(
            open(
                os.path.join(
                    self.workdir,
                    self.output_file
                ), 'rb'
            ).read()
        ).hexdigest()

        if 'LOCAL_STORAGE' in settings.keys():
            if settings['LOCAL_STORAGE']:
                source_video_file = os.path.join(self.workdir, self.output_file)
                destination_video_file = settings['LOCAL_WORK_DIR'] + '/veda/' + self.output_file
                shutil.copy(source_video_file, destination_video_file)
                self.delivered = True
            else:
                logger.error('[ENCODE_WORKER] check LOCAL_STORAGE value')
                return False
        else:
            self.delivered = self._s3_upload()

        if self.delivered is False:
            return None

        if 'LOCAL_STORAGE' in settings.keys():
            if settings['LOCAL_STORAGE']:
                self.endpoint_url = settings['LOCAL_VIDEO_URL'] + '/video_uploads/' + self.output_file
            else:
                logger.error('[ENCODE_WORKER] check LOCAL_STORAGE value')
        else:
            self.endpoint_url = '/'.join((
                'https://s3.amazonaws.com',
                settings['veda_deliverable_bucket'],
                self.output_file
            ))
        return True

    def _s3_client(self):
        if settings['onsite_worker'] is True:
            return s3_client(
                settings['veda_access_key_id'],
                settings['veda_secret_access_key'],
            )
        return s3_client()

    def _s3_upload(self):
        """
        Upload (auto single-/multipart via boto3 TransferManager).
        """
        try:
            upload_file(
                self._s3_client(),
                os.path.join(self.workdir, self.output_file),
                settings['veda_deliverable_bucket'],
                self.output_file,
                multipart_threshold=MULTI_UPLOAD_BARRIER,
                multipart_chunksize=10 * 1024 * 1024,
            )
            return True
        except S3Error:
            logger.error(
                '[ENCODE_WORKER] : {file} Deliverable Fail: s3 upload error'.format(
                    file=self.output_file
                )
            )
            return False
