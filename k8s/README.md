# Kubernetes manifests

Targets a single-node k3s cluster at `10.0.99.51`. No DNS — exposed via `NodePort 30080`.

## Files

| File | Purpose |
|---|---|
| `namespace.yaml` | Creates the `ai-learning` namespace |
| `configmap.yaml` | Non-secret runtime config |
| `secret.example.yaml` | Template for the Azure OpenAI key (do not commit a real key) |
| `deployment.yaml` | API Deployment with an init container that builds the BM25 index |
| `service.yaml` | NodePort Service exposing port `30080` |
| `kustomization.yaml` | Apply everything except the Secret with `kubectl apply -k .` |

## Image placeholder

`deployment.yaml` contains the literal token `__IMAGE__` in two places (init container and API
container). The CI pipeline (or the manual deploy script) substitutes that token with the real
image reference (`ai-learning-assistant:<tag>`) before `kubectl apply`.

If you want to apply by hand:

```bash
sed -i "s|__IMAGE__|ai-learning-assistant:latest|g" deployment.yaml
kubectl apply -k .
```

## Verify

```bash
kubectl -n ai-learning rollout status deploy/ai-learning-assistant
kubectl -n ai-learning get pods
curl http://10.0.99.51:30080/health
```
