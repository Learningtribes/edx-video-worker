#!/bin/bash
#--- Startup Script for VEDA Worker --#

echo "
* Video Worker *
"

ROOTDIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd ${ROOTDIR}

# Get vars from yaml
QUEUE=$(cat ${ROOTDIR}/instance_config.yaml | grep celery_worker_queue)
QUEUE=${QUEUE#*: }
CONCUR=$(cat ${ROOTDIR}/instance_config.yaml | grep celery_threads)
CONCUR=${CONCUR#*: }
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
