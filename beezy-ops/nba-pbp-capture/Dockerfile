# BNK-25 NBA play-by-play nightly capture (OPS-41).
# Dedicated small image: the capture is three stdlib-only modules plus the
# GCS client, so it does not ride the feeds or production images and never
# waits on a repo-wide image rebuild. PBP_STORE=gcs is baked in; the bucket
# arrives at run time from the mlb-gcs-bucket secret (MLB_GCS_BUCKET), the
# same wiring as deploy/setup_nba_injury_bank.sh.
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY espn_pbp.py capture_nightly.py backfill.py ./

ENV PBP_STORE=gcs \
    PBP_GCS_PREFIX=NBA/pbp/espn/2026-27

CMD ["python", "capture_nightly.py"]
