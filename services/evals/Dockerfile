FROM python:3.12-slim
WORKDIR /app
COPY services/evals/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services /app/services
CMD ["uvicorn", "services.evals.app:app", "--host", "0.0.0.0", "--port", "8080"]
