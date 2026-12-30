FROM python:3.12-slim
WORKDIR /app
COPY services/agent/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY services /app/services
# Numeric so Kubernetes can verify runAsNonRoot; /app stays writable for libraries that keep local state.
RUN useradd --uid 10001 --create-home app && chown app /app
USER 10001
CMD ["uvicorn", "--factory", "services.agent.app:create_app", "--host", "0.0.0.0", "--port", "8080"]
