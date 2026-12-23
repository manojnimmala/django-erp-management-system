#!/usr/bin/env bash
# Starts the live site. With DEMO_LOGIN=True, an empty database gets demo data first.
set -o errexit

python manage.py migrate
if [ "$DEMO_LOGIN" = "True" ]; then
    python manage.py add_demo_data || true
fi
exec gunicorn erp_project.wsgi
