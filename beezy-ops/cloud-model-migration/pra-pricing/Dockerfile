FROM python:3.12-slim
ENV HOME=/home/hatch
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
# Frozen model code, mirrored at the exact paths it hardcodes.
COPY app/beezy /home/hatch/workspace/beezy
COPY app/mlb-betting-modeling /home/hatch/workspace/mlb-betting-modeling
COPY app/entrypoint.py /app/entrypoint.py
COPY app/mod37_calibration.py /app/mod37_calibration.py
COPY app/mod37_rung_maps.json /app/mod37_rung_maps.json
ENTRYPOINT ["python", "/app/entrypoint.py"]
