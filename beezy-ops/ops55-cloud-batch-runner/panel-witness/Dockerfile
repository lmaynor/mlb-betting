FROM python:3.12-slim
ENV HOME=/home/hatch
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY app/beezy /home/hatch/workspace/beezy
COPY app/*.py /app/
ENTRYPOINT ["python", "/app/entrypoint.py"]
