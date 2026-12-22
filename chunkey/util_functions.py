"""
"Dumb" utility executables

"""

import datetime
import os
import re
import subprocess
import sys

# WxH in ffprobe text (reject hex tokens such as 0x31637661).
RESOLUTION_RE = re.compile(r'(?<![0-9xX])(\d{2,}x\d{2,})')


def parse_ffprobe_resolution(fragment):
    match = RESOLUTION_RE.search(fragment)
    return match.group(1) if match else None


def seconds_from_string(duration):
    """
    Return a float (seconds) from something like 00:15:32.33
    """
    hours = float(duration.split(':')[0])
    minutes = float(duration.split(':')[1])
    seconds = float(duration.split(':')[2])
    duration_seconds = (((hours * 60) + minutes) * 60) + seconds
    return duration_seconds


def status_bar(process):
    """
    This is a little gross, but it'll get us a status bar
    """
    fps = None
    duration = None
    while True:
        line = process.stdout.readline().strip()

        if line == '' and process.poll() is not None:
            break
        if fps is None or duration is None:
            if "Stream #" in line and " Video: " in line:
                fps = [s for s in line.split(',') if "fps" in s][0].strip(' fps')

            if "Duration: " in line:
                dur = line.split('Duration: ')[1].split(',')[0].strip()
                duration = seconds_from_string(duration=dur)

        else:
            if 'frame=' in line:
                cur_frame = line.split('frame=')[1].split('fps=')[0].strip()
                end_frame = float(duration) * float(fps.strip())
                pctg = (float(cur_frame) / float(end_frame))

                sys.stdout.write('\r')
                i = int(pctg * 20.0)
                sys.stdout.write("%s : [%-20s] %d%%" % ('Transcode', '=' * i, int(pctg * 100)))
                sys.stdout.flush()
    """
    Just for politeness
    """
    sys.stdout.write('\r')
    sys.stdout.write("%s : [%-20s] %d%%" % ('Transcode', '=' * 20, 100))
    sys.stdout.flush()
    print('')


def probe_video(VideoFileObject):
    """
    Use ffprobe to determine video metadata.

    Sets ``ffprobe_ok`` True only when ffprobe exits 0. Callers must not treat
    ``duration is None`` as corruption when ``ffprobe_ok`` is False — the pinned
    4.2.1-static ffprobe can SIGSEGV on MPEG-TS segments and would otherwise
    look identical to a corrupt file.
    """
    p = subprocess.Popen(
        ['ffprobe', '-hide_banner', VideoFileObject.filepath],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding='utf-8',
        errors='replace'
    )
    try:
        for line in p.stdout:
            if "Duration: " in line:
                # Duration
                vid_duration = line.split('Duration: ')[1].split(',')[0].strip()
                if vid_duration.upper() != 'N/A':
                    try:
                        VideoFileObject.duration = seconds_from_string(
                            duration=vid_duration
                        )
                    except (TypeError, ValueError, IndexError):
                        pass
                # Bitrate
                try:
                    VideoFileObject.bitrate = float(line.split('bitrate: ')[1].strip().split()[0])
                except (TypeError, ValueError, IndexError):
                    pass

            elif "Stream #" in line and 'Video: ' in line:
                for c in line.strip().split(','):
                    resolution = parse_ffprobe_resolution(c)
                    if resolution:
                        VideoFileObject.resolution = resolution
    finally:
        if p.stdout:
            p.stdout.close()
        p.wait()
    VideoFileObject.ffprobe_ok = (p.returncode == 0)
    return VideoFileObject
