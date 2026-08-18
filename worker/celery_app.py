from celery import Celery

from app.config import get_settings

settings = get_settings()
celery_app = Celery("aivideo", broker=settings.redis_url, backend=settings.redis_url, include=["worker.tasks"])
celery_app.conf.update(
    task_default_retry_delay=10,
    task_track_started=True,
    broker_connection_retry=False,
    broker_connection_retry_on_startup=False,
    broker_connection_max_retries=0,
    task_publish_retry=False,
    broker_transport_options={"socket_connect_timeout": 1, "socket_timeout": 1, "retry_on_timeout": False},
    task_routes={
        "worker.tasks.process_job": {"queue": "image"},
        "worker.tasks.start_image_generation": {"queue": "image"},
        "worker.tasks.complete_image_generation": {"queue": "image"},
        "worker.tasks.queue_video_generation": {"queue": "video"},
        "worker.tasks.generate_video": {"queue": "video"},
        "worker.tasks.complete_video_generation": {"queue": "video"},
        "worker.tasks.synthesize_voice": {"queue": "voice"},
        "worker.tasks.assemble_video": {"queue": "compose"},
        "worker.tasks.complete_assembly": {"queue": "compose"},
    },
    task_queues={"image": {}, "video": {}, "voice": {}, "compose": {}},
)
