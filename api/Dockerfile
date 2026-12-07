FROM python:3.12-slim
WORKDIR /app
COPY requirements.lock pyproject.toml ./
COPY api api
COPY data data
COPY alembic.ini .
RUN pip install --no-cache-dir -r requirements.lock && pip install --no-cache-dir --no-deps .
USER 10001:10001
CMD ["uvicorn", "--factory", "pulse_api.main:app_from_env", "--host", "0.0.0.0", "--port", "8000", "--forwarded-allow-ips", "172.29.231.3"]
