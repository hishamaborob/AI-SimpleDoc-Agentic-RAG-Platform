FROM python:3.12-slim
WORKDIR /app
COPY services/ingestion/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services /app/services
CMD ["python", "-m", "services.ingestion.worker"]
