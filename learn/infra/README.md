<!-- Copyright (c) 2026 Mohammad Zahurul Islam <islam.zahurul@gmail.com>. All rights reserved. -->
# infra — production deployment (Chapter 14 → shipped in Chapter 15)

Run every command below from this chapter folder (`learn/ch15-security-and-governance/`) — the build
context is the complete kit: the `orchestrakit` package, the `apps/research-report` service, and
`pyproject.toml` all live here.

## Build & run one container
```bash
docker build -f infra/Dockerfile -t orchestrakit-api .
docker run -p 8000:8000 orchestrakit-api      # http://localhost:8000/
```

## Scale horizontally (load-balanced)
```bash
docker compose -f infra/docker-compose.yml up --build --scale api=3
# all replicas served round-robin on http://localhost:8000
```

## Scaling knobs
- `ORK_MAX_CONCURRENCY` — per-process cap on concurrent agent calls (the Coordinator/Swarm
  semaphore). Tune to your provider's rate limit.
- `--scale api=N` — horizontal replicas. Because each request's agent work is isolated
  (Chapters 5–6), replicas are stateless and scale linearly until you saturate the LLM provider.
- For true async workers, back the `JobQueue` (orchestrakit/runtime/jobs.py) with Redis/RabbitMQ and
  run worker containers separately — the submit/get/join interface is unchanged.

## Observability
- `GET /api/traces` returns recent spans (plan/research/synthesize timings).
- Swap the in-process `Tracer` for the optional OpenTelemetry bridge to export to Jaeger/Tempo.
