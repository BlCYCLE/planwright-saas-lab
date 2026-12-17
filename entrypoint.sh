#!/bin/sh
set -e
python db.py
python partner.py &
exec gunicorn -w 2 --threads 4 -b 0.0.0.0:5000 main:app
