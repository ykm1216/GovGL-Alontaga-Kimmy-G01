#!/usr/bin/env bash
# Render runs this on every deploy.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Test accounts and sample data (safe to repeat; existing records are kept)
python manage.py seed_demo
