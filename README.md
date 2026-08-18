# Consuma Technologies — Django Sync vs Async API

This implementation follows the supplied assignment: `/sync` performs deterministic work and returns the result inline; `/async` returns quickly with a request ID and later delivers the result to the supplied callback URL. The service persists request state and includes callback retry/security handling and a load generator.

## Architecture

```text
Client
  ├── POST /sync  ──> Django ──> shared work ──> response
  └── POST /async ──> SQLite ──> bounded thread pool ──> shared work ──> callback
```

## Why no Redis/Celery?

The assignment does not require a particular queue technology. This version deliberately uses Django + SQLite + a bounded `ThreadPoolExecutor` so the project is self-contained and easy to demo. SQLite is used because request state must be persisted and queryable. At larger production scale, the in-process pool should be replaced with a durable distributed queue and dedicated workers (for example Celery + Redis/RabbitMQ).

## Setup

Requires Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

In another terminal, start the local callback receiver:

```bash
source .venv/bin/activate
python scripts/callback_server.py
```

It listens on `http://127.0.0.1:9000/callback`.

## APIs

### Health
```bash
curl http://127.0.0.1:8000/healthz
```

### Sync
```bash
curl -X POST http://127.0.0.1:8000/sync \
  -H 'Content-Type: application/json' \
  -d '{"input":{"message":"hello"},"iterations":1000}'
```

### Async
```bash
curl -X POST http://127.0.0.1:8000/async \
  -H 'Content-Type: application/json' \
  -d '{"input":{"message":"hello"},"iterations":1000,"callback_url":"http://127.0.0.1:9000/callback"}'
```

The response is a `202` acknowledgement. The callback server receives the result later.

### Query requests
```bash
curl 'http://127.0.0.1:8000/requests?mode=async'
curl http://127.0.0.1:8000/requests/<request_id>
```

## Load generator

```bash
python scripts/load_test.py --count 1000 --concurrency 50
```

Reports total requests, success/failure and sync p50/p95/p99 latency. Async callback timestamps are persisted in the request record, so time-to-callback can be calculated from `created_at` and `callback_at`.

## Callback failures

Callback delivery uses a timeout, bounded retries, exponential backoff, persisted attempt count and a final failed state.

## Callback security

`CALLBACK_ALLOW_PRIVATE=true` is enabled for the local demo so `127.0.0.1` works. Set it to `false` in production. The validator rejects non-global IP destinations. Production deployments should additionally use domain allowlists, DNS-rebinding protection, egress controls and callback authentication/signatures.

## Concurrency

The default worker pool has 8 threads. This avoids creating an unbounded thread per request. Jobs beyond the pool wait for an available worker. For a multi-instance production deployment, use a durable external queue instead.

## Tests

```bash
python manage.py test
```
