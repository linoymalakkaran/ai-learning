# k3s GitOps deployment runbook

Deploy `ai-learning-assistant` to a single-node k3s cluster at `10.0.99.51` with:

- **Build** in an Azure DevOps pipeline (`azure-pipelines.yml`).
- **Sync** with the cluster's existing ArgoCD (`ai-argocd` namespace).
- **Expose** through the cluster's existing Kong API gateway at path `/ai-learning`.
- **Env vars**: QA runs with Azure OpenAI (`gpt-5.2-codex`).

## Topology

```
Azure DevOps (self-hosted agent)
   |  on push to 'qa' branch
   |    docker build  -> ai-learning-assistant:qa-<BuildId>
   |    scp tarball   -> k3s node /tmp/ai-learning-deploy/
   |    ssh           -> sudo k3s ctr images import   (no container registry)
   |    python -> sed image tag in k8s/overlays/qa/kustomization.yaml
   |    git commit + push origin qa     [skip ci]
   v
Azure Repos (qa branch)
   |
   |  ArgoCD polls (default 3m) OR webhook (optional)
   v
ArgoCD (ai-argocd ns)
   Application: ai-learning-qa
     project:        ai-learning
     repoURL:        https://dev.azure.com/abudhabiports/AI%20Native%20Initiative/_git/ai-learning
     targetRevision: qa
     path:           k8s/overlays/qa
     syncPolicy:     automated { prune, selfHeal }, ServerSideApply
   v
k3s cluster (ai-learning ns)
   Namespace ai-learning
   ConfigMap ai-learning-config       (LLM_PROVIDER=azure_openai, model=gpt-5.2-codex)
   Secret    azure-openai             (out-of-band; holds AZURE_OPENAI_API_KEY)
   Deployment ai-learning-assistant
     initContainer ingest             -> builds BM25 index into emptyDir
     container     api                 -> uvicorn on :8000
   Service   ai-learning-assistant    (NodePort 30080 kept for in-node debug)
   Ingress   ai-learning-assistant    (Kong, /ai-learning, strip-path)
                                       -> Kong (10.0.99.51:80) -> /ai-learning -> /
```

## One-time setup

### 1. Passwordless SSH from laptop to k3s

```powershell
C:\Adports\AI-Test> .\scripts\setup-ssh-windows.ps1
```

Then upload the printed public key once (`dockeroot` password prompt).

Verify:

```bash
ssh k3s 'hostname'
```

### 2. Bootstrap the k3s node (kubeconfig for dockeroot, namespace)

```bash
scp -i ~/.ssh/id_ed25519_k3s scripts/k3s-bootstrap.sh dockeroot@10.0.99.51:/tmp/
ssh k3s 'bash /tmp/k3s-bootstrap.sh'
```

### 3. Wire up ArgoCD

The cluster already runs ArgoCD. This script registers the repo, creates the
Azure OpenAI secret, and applies the Project + Application.

```bash
export ADO_PAT='<PAT from docs/creds.md>'                  # Azure DevOps PAT, Code (Read) scope
export AZURE_OPENAI_API_KEY='<key from docs/creds.md>'     # Azure OpenAI key
bash scripts/argocd-bootstrap.sh
```

Watch the first sync:

```bash
ssh k3s 'kubectl -n ai-argocd get application ai-learning-qa -w'
```

### 4. Azure DevOps pipeline configuration

| Item | Value |
|---|---|
| Self-hosted agent pool | name `Default` (or edit `AGENT_POOL` in `azure-pipelines.yml`). Must have docker, ssh, scp, git, python3, and network reach to `10.0.99.51`. |
| Service connection | type SSH, name `k3s-server`, host `10.0.99.51`, user `dockeroot`, private key from `~/.ssh/id_ed25519_k3s`. |
| Repo permissions | Project Settings -> Repositories -> Security: grant the `[Project Name] Build Service` user **Contribute** on the `ai-learning` repo (needed for the pipeline to push the image-tag bump). |
| Pipeline file | `azure-pipelines.yml` at the repo root. |

No variable group is required — the Azure OpenAI key lives in the cluster, not in the pipeline.

## Day-to-day flow

```text
developer commits to qa
        |
        v
pipeline builds, imports image to k3s, bumps qa kustomization image tag, pushes
        |
        v
ArgoCD detects commit, syncs k8s/overlays/qa
        |
        v
new pod rolls out
```

## Verifying

### Through Kong (production-style)

```bash
bash scripts/k3s-tunnel.sh -d                   # forward localhost:8080 -> k3s :80
curl http://localhost:8080/ai-learning/health
curl -X POST http://localhost:8080/ai-learning/ask \
  -H 'Content-Type: application/json' \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
```

`/health` should report `"llm_provider":"azure_openai"`.

### Direct on the node (fallback)

```bash
ssh k3s 'curl http://localhost:30080/health'
```

### ArgoCD state

```bash
ssh k3s '
kubectl -n ai-argocd get application ai-learning-qa
kubectl -n ai-argocd describe application ai-learning-qa | tail -30
'
```

## Switching the model

The model is encoded in `k8s/overlays/qa/configmap-patch.yaml`. Change `AZURE_OPENAI_MODEL`,
push to `qa`, ArgoCD will roll out the new pod after the next config-only sync.

## Switching to deterministic mode in qa (no Azure OpenAI calls)

Edit `k8s/overlays/qa/configmap-patch.yaml`:

```yaml
data:
  LLM_PROVIDER: "deterministic"
```

Push to `qa`. The `AZURE_OPENAI_API_KEY` secret is harmless when unused.

## Adding more environments later

Copy `k8s/overlays/qa` -> `k8s/overlays/staging` (or `prod`), tweak the configmap patch and
the Ingress path (e.g. `/ai-learning-staging`), and add a second ArgoCD Application that
points at the new overlay and a different branch.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| ArgoCD shows `Unknown` / `repository not accessible` | PAT secret missing or expired | re-run `scripts/argocd-bootstrap.sh` with a fresh `ADO_PAT` |
| `ImagePullBackOff` after pipeline run | image not imported into containerd | check pipeline SSH step output; verify `sudo k3s ctr images ls \| grep ai-learning` |
| `/health` returns `index_loaded=false` | init container failed | `kubectl -n ai-learning describe pod ...` and look at `initContainerStatuses` |
| `/ai-learning/...` returns 404 from Kong | Ingress not applied or wrong path | `kubectl -n ai-learning get ingress`; ArgoCD must show app Healthy |
| Pipeline can't push | Build Service lacks Contribute on the repo | grant in Project Settings (see step 4) |
| Pipeline re-triggers in a loop | `[skip ci]` token missing from commit msg | the script includes both `[skip ci]` and `***NO_CI***`; do not remove them |
| `Forbidden` on kubectl over SSH | wrong KUBECONFIG | `scripts/k3s-bootstrap.sh` sets `~/.kube/config` for `dockeroot` |
| Can't reach `10.0.99.51` from laptop | corporate firewall blocks all but SSH | use `scripts/k3s-tunnel.sh` (localhost:8080 -> Kong, localhost:6443 -> kube API) |

## Security notes

- `docs/creds.md` holds the ADO PAT and the Azure OpenAI key. The file is git+docker-ignored,
  but rotate both credentials once the assignment is delivered. The cluster keeps its own copies
  in two Secrets:
  - `ai-argocd/repo-ai-learning` (PAT used by ArgoCD)
  - `ai-learning/azure-openai`   (Azure OpenAI key used by the pod)
- The pipeline pushes back to git using `$(System.AccessToken)` — the ADO build identity, NOT a
  PAT. Rotating the user PAT does not affect the pipeline.
- The container runs as non-root (uid 1000). `securityContext.runAsNonRoot: true` is enforced.
- ArgoCD's `ai-learning` AppProject is scoped to this repo and to namespace `ai-learning` only,
  so an accidental Application pointing somewhere else cannot escalate.
