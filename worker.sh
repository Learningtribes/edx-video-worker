#!/bin/bash
#--- Startup Script for VEDA Worker --#

echo "
* Video Worker *
"

ROOTDIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd ${ROOTDIR}

# Read through the YAML parser: a quoted value ("encode_worker") must not reach -Q with
# its quotes, or the worker consumes a queue the publisher never writes to.
QUEUE=$(python -c "from video_worker.utils import get_config; print(get_config()['celery_worker_queue'])")
CONCUR=$(python -c "from video_worker.utils import get_config; print(get_config()['celery_threads'])")
echo $QUEUE
echo $CONCUR

# Celery 5: use the CLI entrypoint (python celeryapp.py + app.start() no longer
# accepts a leading "worker" argv the way Celery 3/4 did).
exec celery -A video_worker.celeryapp:app worker \
  --loglevel=info \
  --concurrency="${CONCUR}" \
  -Q "${QUEUE}" \
  -n "worker.%h" \
  --without-gossip \
  --without-mingle
