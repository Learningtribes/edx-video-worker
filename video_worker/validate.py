"""

Quick QA for video file

will not catch all errors
but will catch ~0.95 of them

This should do some basic testing on the intake or generated file:
    - general file test (exists, size > 0)
    - ffmpeg test (compatible, duration > 0)
    - duration test (if not mezz, is equal to mezz)

FUTURE:
    - size/score ratio
    - artifacting?

"""
import logging
import os
import subprocess
import sys

try:
    from video_worker.reporting import Output
except ImportError:
    from reporting import Output
from chunkey.util_functions import parse_ffprobe_resolution
from video_worker.utils import get_config

settings = get_config()

logger = logging.getLogger(__name__)


class ValidateVideo:

    def __init__(self, filepath, VideoObject=None, **kwargs):
        self.filepath = filepath
        self.VideoObject = VideoObject
        self.product_file = kwargs.get('product_file', False)
        self.valid = self.validate()

    def validate(self):
        """
        First: a general file test
            -size > 0,
            -file exists
        """
        if not os.path.exists(self.filepath):
            logger.error(
                '[ENCODE_WORKER] : {filepath} File QA fail: File is not found'.format(
                    filepath=self.filepath
                )
            )
            return False

        if os.stat(self.filepath).st_size == 0:
            logger.error(
                '[ENCODE_WORKER] : {filepath} File QA fail: Filesize is 0'.format(
                    filepath=self.filepath
                )
            )
            return False

        """
        ffprobe file information
        """
        p = subprocess.Popen(
            ['ffprobe', '-hide_banner', self.filepath],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace'
        )
        try:
            for line in p.stdout:

                if 'No such file or directory' in line:
                    return False

                if 'Invalid data found when processing input' in line:
                    return False

                if "multiple edit list entries, a/v desync might occur, patch welcome" in line:
                    return False

                if "Duration: " in line:
                    """Get and Test Duration"""
                    if "Duration: 00:00:00.0" in line:
                        return False
                    elif "Duration: N/A, " in line:
                        return False

                    vid_duration = line.split('Duration: ')[1].split(',')[0].strip()
                    duration = Output.seconds_from_string(duration=vid_duration)

                    if duration < 1.05:
                        return False

            try:
                duration
            except NameError:
                return False

            """
            duration test (if not mezz, is equal to mezz)
            """
            if self.VideoObject is not None and self.product_file is True:
                # within five seconds
                if not (self.VideoObject.mezz_duration - 5) <= duration <= (self.VideoObject.mezz_duration + 5):
                    return False

            return True
        finally:
            if p.stdout:
                p.stdout.close()
            p.wait()

    def get_video_attributes(self):
        return_dict = {}
        """
        First: a general file test
            -size > 0,
            -file exists
        """
        if not os.path.exists(self.filepath):
            logger.error(
                '[ENCODE_WORKER] : {filepath} File QA fail: Filesize is 0'.format(
                    filepath=self.filepath
                )
            )
            return
        # Filesize
        return_dict.setdefault('filesize', os.stat(self.filepath).st_size)

        # ffprobe file information
        p = subprocess.Popen(
            ['ffprobe', '-hide_banner', self.filepath],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            encoding='utf-8',
            errors='replace'
        )
        try:
            for line in p.stdout:
                if "Duration: " in line:
                    # Get duration
                    if "Duration: 00:00:00.0" in line:
                        return False
                    elif "Duration: N/A, " in line:
                        return False

                    vid_duration = line.split('Duration: ')[1].split(',')[0].strip()
                    return_dict.setdefault(
                        'duration',
                        Output.seconds_from_string(duration=vid_duration),
                    )
                elif "Stream #" in line and 'Video: ' in line:
                    for c in line.strip().split(','):
                        resolution = parse_ffprobe_resolution(c)
                        if resolution:
                            return_dict.setdefault('resolution', resolution)
            return return_dict
        finally:
            if p.stdout:
                p.stdout.close()
            p.wait()


def main():
    pass


if __name__ == '__main__':
    sys.exit(main())
