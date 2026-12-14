"""

Start Celery Worker (if VEDA-attached node)

"""
from celery import Celery
import os
import shutil
import subprocess

from video_worker.utils import get_config
from video_worker.global_vars import ENCODE_WORK_DIR


settings = get_config()


def cel_start():
    app = Celery(
        settings.setdefault('celery_app_name', ''),
        broker='amqp://' + settings.setdefault('rabbitmq_user', '') +
               ':' + settings.setdefault('rabbitmq_pass', '') +
               '@' + settings.setdefault('rabbitmq_broker', '') + ':5672//' + settings.setdefault('rabbitmq_vhost', ''),
        include=['video_worker.celeryapp']
    )

    # Celery 5 lowercase settings (legacy uppercase names still work as aliases).
    app.conf.update(
        broker_connection_timeout=60,
        result_expires=10,
        worker_prefetch_multiplier=1,
        accept_content=['json'],
        task_ignore_result=True,
        task_publish_retry=True,
        task_publish_retry_policy={
            "max_retries": 3,
            "interval_start": 0,
            "interval_step": 1,
            "interval_max": 5
        }
    )

    return app


app = cel_start()


@app.task(name='worker_encode')
def worker_task_fire(veda_id, encode_profile, jobid):
    task_command = [
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'bin',
            'video_worker_cli',
        ),
        '-v', veda_id,
        '-e', encode_profile,
        '-j', jobid,
    ]
    subprocess.run(task_command, check=False)

    """
    Add secondary directory protection
    """
    if jobid is not None and os.path.exists(
            os.path.join(
                ENCODE_WORK_DIR,
                jobid
            )
    ):
        shutil.rmtree(
            os.path.join(
                ENCODE_WORK_DIR,
                jobid
            )
        )


@app.task(name='supervisor_deliver')
def deliverable_route(veda_id, encode_profile):
    """
    Just register this task with big veda
    """
    pass


@app.task
def queue_transcode(vid_name, encode_command):
    """
    Just register this task with big veda
    """
    pass


if __name__ == '__main__':
    app = cel_start()
    app.start()
