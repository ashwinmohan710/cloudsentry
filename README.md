# CloudSentry

A reliability platform for a small multi-service application. It runs health checks, raises and
resolves incidents, collects logs in one place and includes controlled failure tests to show how
the system detects problems and recovers.

![Dashboard during an API failure](docs/dashboard.png)

## Architecture

| Component | Role |
| --- | --- |
| Orders API (FastAPI) | The monitored workload. Writes orders to PostgreSQL and queues them in Redis |
| Worker (Python) | Processes the queue and publishes a heartbeat |
| Monitor (FastAPI) | Probes each dependency, manages incidents, serves the dashboard |
| Dashboard (React, TypeScript) | Service status, latency history, incidents, logs, failure tests |

## Features

- Health checks for the API, worker, PostgreSQL and Redis
- Incidents open after three failed checks and close after two passing ones
- Structured JSON logs from every service, searchable by service and level
- Failure tests: slow responses, server errors, connection pool exhaustion, stalled worker, process crashes
- Prometheus metrics at `/metrics`
- Terraform for AWS: ECS Fargate, ALB, RDS, ElastiCache, ECR, Secrets Manager, CloudWatch, SNS,
  Lambda and S3, with scoped IAM roles
- GitHub Actions for linting, tests, Terraform validation and a Docker Compose integration test

## Run it

With Docker:

```bash
docker compose up --build
```

Without Docker (Python 3.10+, Node 20+):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
(cd dashboard && npm ci && npm run build)
python scripts/run_local.py
```

The dashboard is at http://localhost:8080 with Docker, or http://localhost:8090 without it.

## Test

```bash
pytest
python scripts/smoke.py http://localhost:8080
```

## Deploying to AWS

The Terraform in `infra/terraform` and the manual `Deploy` workflow describe the AWS setup. It has
been validated but not yet deployed. The dashboard has no user accounts, so access is limited to
`allowed_cidr` and failure tests are off by default in AWS.
