# Phase 08 - Kubernetes Deployment Plan

## Goal

Deploy the already-working Docker image to your Kubernetes environment after Docker Desktop validation passes.

Kubernetes should not be the first place we discover application bugs. First prove the app with Docker Desktop, then deploy the same image.

## Prerequisites

- Docker image builds and runs locally.
- Image is pushed to a registry accessible by the cluster.
- `kubectl` points to the target cluster.
- Target namespace is confirmed.
- Secret handling for `OPENAI_API_KEY` is confirmed.
- Persistent storage strategy is confirmed for index and logs.

## Kubernetes Files to Create Later

Recommended folder:

```text
k8s/
  namespace.yaml
  configmap.yaml
  secret.example.yaml
  deployment.yaml
  service.yaml
  ingress.yaml
  pvc-index.yaml
  pvc-logs.yaml
  job-ingest.yaml
```

## Resource Design

Deployment:

- One replica initially.
- Container port `8000`.
- Readiness probe: `GET /health`.
- Liveness probe: `GET /health`.
- Environment variables from ConfigMap.
- `OPENAI_API_KEY` from Secret.
- Index directory mounted from PVC.
- Logs directory mounted from PVC or sent to stdout depending on environment preference.

Service:

- ClusterIP service exposing port `80` to container port `8000`.

Ingress:

- Optional.
- Depends on your cluster ingress controller and hostname.

Ingestion:

- Recommended as a Kubernetes Job.
- The Job mounts the same index PVC as the API.
- It runs:

```bash
python -m cli.ingest "docs/A Quick Algebra Review.pdf"
```

PDF source options:

1. Include the PDF in the image for assignment simplicity.
2. Mount the PDF through a ConfigMap or PVC.
3. Download the PDF from internal object storage during the Job.

For this assignment, including the PDF in the image is acceptable if file size is reasonable and redistribution is allowed in your submission context. Otherwise use a mounted volume.

## Kubernetes Config

ConfigMap values:

```yaml
APP_ENV: "kubernetes"
LLM_PROVIDER: "openai"
OPENAI_MODEL: "gpt-4o-mini"
INDEX_DIR: "/app/index"
LOG_DIR: "/app/logs"
EMBEDDING_PROVIDER: "none"
RETRIEVAL_TOP_K: "5"
RETRIEVAL_MIN_SCORE: "0.35"
MAX_CONTEXT_CHARS: "6000"
```

Secret value:

```yaml
OPENAI_API_KEY: <base64-or-secret-manager-managed-value>
```

Do not commit a real secret. Commit only `secret.example.yaml`.

## Deployment Flow

1. Build image locally.
2. Run Docker Desktop acceptance checks.
3. Tag image for target registry.
4. Push image.
5. Apply namespace, ConfigMap, Secret, PVCs.
6. Run ingestion Job.
7. Deploy API.
8. Wait for readiness.
9. Test `/health` through port-forward or ingress.
10. Test `/ask`.
11. Run eval against the Kubernetes endpoint if desired.

Example validation:

```bash
kubectl -n ai-learning-assistant port-forward svc/ai-learning-assistant 8000:80
curl http://localhost:8000/health
```

## Kubernetes Acceptance Criteria

- Pods become ready.
- `/health` returns `status=ok` and `index_loaded=true`.
- `/ask` returns answer and source citation.
- API key is injected from Secret, not image or ConfigMap.
- Ingestion Job completes successfully.
- Restarting the API pod does not lose the index if PVC is used.

## Not Required for Assignment, But Useful Later

- Horizontal pod autoscaling.
- External log aggregation.
- Prometheus metrics.
- TLS ingress configuration.
- Private model hosting.
- Vector database.
