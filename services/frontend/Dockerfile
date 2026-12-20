FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py metrics.py ./
COPY templates ./templates
ARG APP_VERSION=dev
ENV APP_VERSION=$APP_VERSION
RUN useradd --uid 10001 --no-create-home appuser
USER 10001
EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "app:create_app()"]
