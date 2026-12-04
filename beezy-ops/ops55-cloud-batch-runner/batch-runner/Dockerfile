FROM python:3.12-slim
ENV HOME=/home/hatch
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
# Frozen code, mirrored at the exact paths it hardcodes (OPS-50 pattern).
COPY app/beezy /home/hatch/workspace/beezy
COPY app/mlb-betting-main /home/hatch/workspace/mlb-betting-main
COPY app/*.py /app/
ENTRYPOINT ["python", "/app/entrypoint.py"]
