# cultural_backend/celery.py
import os
from celery import Celery

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cultural_backend.settings')

# Create a Celery instance and give it a name.
app = Celery('cultural_backend')

# Load task settings from the Django settings file.
# The `namespace='CELERY'` argument means that all Celery configuration
# keys should have a `CELERY_` prefix in `settings.py`.
app.config_from_object('django.conf:settings', namespace='CELERY')

# Automatically discover tasks from all registered Django app configs.
app.autodiscover_tasks()

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
