# Kubernetes manifests

Kustomize layout. Two layers:

```
k8s/
  base/                       common, environment-agnostic
    namespace.yaml
    configmap.yaml            deterministic defaults; overlays patch
    deployment.yaml           initContainer ingests PDF; runs as non-root
    service.yaml              NodePort 30080 (kept for in-node smoke tests)
    secret.example.yaml       template only -- do not commit a real key
    kustomization.yaml
  overlays/
    qa/                       'qa' environment
      kustomization.yaml      sets image: ai-learning-assistant:qa-<tag>
      configmap-patch.yaml    LLM_PROVIDER=azure_openai, model=gpt-5.2-codex
      ingress.yaml            Kong Ingress at path /ai-learning
```

## How an environment is exposed

| Layer | URL on the laptop | URL inside the cluster |
|---|---|---|
| Kong (preferred) | `http://localhost:8080/ai-learning/health` via [scripts/k3s-tunnel.sh](../scripts/k3s-tunnel.sh) (forwards `8080 -> k3s :80`) | `http://10.0.99.51/ai-learning/health` |
| NodePort (fallback) | `http://localhost:8081/health` via tunnel `8081 -> :30080` | `http://10.0.99.51:30080/health` |

The Kong path uses `konghq.com/strip-path: "true"`, so `/ai-learning/health` upstream becomes
`/health` at the pod, matching the FastAPI routes unchanged.

## Apply manually (rare; ArgoCD owns this in steady state)

```bash
ssh k3s "kubectl apply -k -" < <(kubectl kustomize k8s/overlays/qa)
# or
bash scripts/deploy-to-k3s.sh    # build + import + apply overlay
```

## Image substitution

The base Deployment uses `image: ai-learning-assistant:latest`. The qa overlay's
`images:` entry overrides `newTag` to the actual build tag. The pipeline
(`azure-pipelines.yml`) patches the `newTag` value and pushes back to the qa
branch; ArgoCD then syncs.

## Secrets

- `azure-openai` (in namespace `ai-learning`) holds `AZURE_OPENAI_API_KEY`.
  Created by [scripts/argocd-bootstrap.sh](../scripts/argocd-bootstrap.sh). NOT in git.
- `repo-ai-learning` (in namespace `ai-argocd`) holds the ADO PAT for ArgoCD to
  clone this repo. Also created by the bootstrap script.
