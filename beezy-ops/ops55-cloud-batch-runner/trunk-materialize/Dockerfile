FROM python:3.12-slim
ENV HOME=/home/hatch
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY app/*.py /app/
COPY app/engine-build-code /app/engine-build-code
ENTRYPOINT ["python", "/app/entrypoint.py"]
