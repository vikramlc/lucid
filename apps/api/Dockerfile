FROM python:3.12-slim
WORKDIR /app
COPY apps/api/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api/lucid_api /app/lucid_api
COPY apps/api/tests /app/tests
COPY data /app/data
COPY content/articles /app/legacy/articles
COPY content/evidence.json /app/legacy/evidence.json
ENV PYTHONPATH=/app
CMD ["uvicorn", "lucid_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
