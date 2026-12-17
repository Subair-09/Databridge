#!/bin/sh
set -e

exec celery -A app.workers.celery_app:celery_app worker \
    --loglevel="${CELERY_LOG_LEVEL:-info}" \
    --concurrency="${CELERY_CONCURRENCY:-2}" \
    --queues="migrations,maintenance" \
    --prefetch-multiplier=1
