#!/bin/bash

echo "Running migrations..."
python manage.py migrate

echo "Starting Celery worker..."
celery -A core worker -l info &

echo "Starting Celery beat (scheduled tasks)..."
# One beat only: more than one would queue each scheduled task twice. The schedule file
# goes in /tmp so it is not written into the mounted source folder.
celery -A core beat -l info --schedule /tmp/celerybeat-schedule &

# Read the value of PROJECT_ENV environment variable
PROJECT_ENV="${PROJECT_ENV:-development}"
if [ "$PROJECT_ENV" == "production" ]; then
    echo "Collecting static files..."
    python manage.py collectstatic --noinput

    echo "Starting Gunicorn..."
    gunicorn --bind 0.0.0.0:8000 core.wsgi:application
else
    echo "Starting development server..."
    python manage.py runserver 0.0.0.0:8000 --skip-checks
fi