FROM python:3.11-slim
WORKDIR /app
COPY rebase_slate rebase_slate
COPY examples examples
COPY tools tools
ENTRYPOINT ["python", "-B", "-m", "rebase_slate"]
CMD ["examples/rotation.ndjson"]
