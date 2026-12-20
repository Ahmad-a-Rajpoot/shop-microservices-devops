FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium chromium-driver fonts-dejavu \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pytest==8.3.3 pytest-html==3.2.0 selenium==4.27.1
WORKDIR /tests
