# Rebase Slate

Rebase Slate replays a batch inference gateway for additive model adapters. A campaign stages adapter tickets for a test rollout. Work processes can take their tickets, the audit cohort can rotate, and the replay client can read the projected output for the active slate.

```bash
python3.11 -B -m rebase_slate examples/rotation.ndjson
python3.11 -B -m rebase_slate examples/repacked.ndjson
python3.11 -B tools/make-load.py --profile rotate > /tmp/rebase-rotate.ndjson
python3.11 -B -m rebase_slate /tmp/rebase-rotate.ndjson
```

Use `-` or omit the file for standard input. Each NDJSON request has one ordered JSON receipt. The service uses only the Python 3.11 standard library. See [protocol](docs/PROTOCOL.md) for the command schema and lifecycle.

For live replay with the input kept open, or to summarize a saved receipt stream:

```bash
python3.11 -B -m rebase_slate.stream.replay examples/rotation.ndjson --chunk 1 > /tmp/rotation-receipts.ndjson
python3.11 -B -m rebase_slate.slate.report /tmp/rotation-receipts.ndjson
python3.11 -B tools/check-capture.py examples/rotation.ndjson
python3.11 -B -m unittest discover -s tests -v
```

To run the public entry in the cached image without network access:

```bash
docker run --rm --pull never --network none -v "$PWD:/app:ro" -w /app python:3.11-slim python -B -m rebase_slate examples/rotation.ndjson
```
