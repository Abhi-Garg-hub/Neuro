import ssl
from celery import Celery
from app.config import settings

# Initialize Celery app instance
celery_app = Celery(
    "neurobrain_tasks",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL
)

# Configure Celery parameters
celery_conf = {
    "task_serializer": "json",
    "accept_content": ["json"],
    "result_serializer": "json",
    "timezone": "UTC",
    "enable_utc": True,
    "task_track_started": True,
    "task_time_limit": 600, # 10 minutes hard limit per task
}

# Add SSL requirements for rediss:// (Upstash)
if settings.REDIS_URL.startswith("rediss://"):
    celery_conf.update({
        "broker_use_ssl": {
            "ssl_cert_reqs": ssl.CERT_NONE
        },
        "redis_backend_use_ssl": {
            "ssl_cert_reqs": ssl.CERT_NONE
        }
    })

celery_app.conf.update(celery_conf)

# Import the worker module to register tasks
celery_app.autodiscover_tasks(["app.tasks"])
