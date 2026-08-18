# Worker

Celery tasks are routed to independent `image`, `video`, `voice`, and `compose` queues. The `worker` Compose service consumes the generation queues; `ffmpeg-worker` consumes the `compose` queue.

