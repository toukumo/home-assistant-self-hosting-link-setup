FROM python:3.14-slim@sha256:f184ac0582d6fbb935f7398493e0e2dc0a378afb0ee0ce9fe9cf42529e419f76
COPY requirements.lock /tmp/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements.lock \
    && rm /tmp/requirements.lock \
    && python -m pip uninstall --yes pip
WORKDIR /app
COPY app/ /app/
ENV SELFHOST_APP_VERSION=1.19.0
CMD ["python", "-B", "/app/main.py"]
