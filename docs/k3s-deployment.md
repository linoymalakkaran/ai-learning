# k3s deployment runbook

Deploy `ai-learning-assistant` to a single-node k3s cluster at `10.0.99.51`.
Access via NodePort: `http://10.0.99.51:30080`.

## Architecture

```
Azure DevOps (self-hosted agent)
    │  docker build / docker save
    │  scp image.tar + manifests
    │  ssh dockeroot@10.0.99.51
    ▼
k3s node (10.0.99.51)
    sudo k3s ctr images import image.tar      ← image lives in containerd, not Docker
    kubectl apply -f k8s/                      ← namespace, configmap, deployment, service
        ├─ Namespace        ai-learning
        ├─ ConfigMap        ai-learning-config
        ├─ Secret           ai-learning-secrets   (optional, only for azure_openai mode)
        ├─ Deployment       ai-learning-assistant
        │     initContainer ingest      → builds BM25 index into emptyDir
        │     container     api         → uvicorn on :8000, reads index from emptyDir
        └─ Service          NodePort 30080 → 8000
```

## One-time setup

### 1. Passwordless SSH from your Windows laptop

```powershell
cd C:\Adports\AI-Test
.\scripts\setup-ssh-windows.ps1
```

This:

- Generates `~/.ssh/id_ed25519_k3s` (no passphrase).
- Adds an SSH `Host k3s` alias so you can `ssh k3s` instead of `ssh dockeroot@10.0.99.51`.
- Prints a one-line command that uploads the public key to the server. Run it once,
  enter the password `dockeroot`, then never again.

Verify:

```powershell
ssh k3s "hostname && id"
```

### 2. Bootstrap the k3s node (once)

```bash
scp -i ~/.ssh/id_ed25519_k3s scripts/k3s-bootstrap.sh dockeroot@10.0.99.51:/tmp/
ssh k3s "bash /tmp/k3s-bootstrap.sh"
```

This script:

- Copies `/etc/rancher/k3s/k3s.yaml` to `~/.kube/config` so `kubectl` works without `sudo`.
- Creates the `ai-learning` namespace.
- Creates an empty `ai-learning-secrets` Secret (placeholder for the Azure OpenAI key).

Re-running is safe.

### 3. Sudoers note for `k3s ctr images import`

The deploy uses `sudo k3s ctr images import ...`. If `dockeroot` is prompted for a sudo
password, the SSH task in the pipeline will hang. Add a passwordless sudo rule for the
two commands the pipeline runs:

```bash
ssh k3s "echo 'dockeroot ALL=(root) NOPASSWD: /usr/local/bin/k3s' | sudo tee /etc/sudoers.d/dockeroot-k3s && sudo chmod 0440 /etc/sudoers.d/dockeroot-k3s"
```

### 4. Azure DevOps configuration

| Item | Value |
|---|---|
| Self-hosted agent pool | must reach `10.0.99.51` over SSH; needs `docker`, `ssh`, `scp`, `bash` |
| Service connection (SSH) | name: `k3s-server`, host: `10.0.99.51`, user: `dockeroot`, private key: paste contents of `~/.ssh/id_ed25519_k3s` |
| Variable group | `ai-learning-secrets` with secret variable `AZURE_OPENAI_API_KEY` (only needed for `azure_openai` mode) |
| Environment | `ai-learning-k3s` (created by Azure DevOps on first run, or pre-create for approvals) |

The pipeline file is `azure-pipelines.yml` at the repo root. Edit the `variables:` block if
your agent pool, service connection name, or k3s IP differ.

## Pipeline runs

`main` branch pushes trigger a build + deploy automatically. Two stages:

1. **Build** — `docker build`, `docker save` to a tarball, publish as a pipeline artifact along
   with the `k8s/` manifests and `scripts/`.
2. **Deploy** — download artifacts, `scp` the tarball + manifests, `ssh + k3s ctr images import`,
   `kubectl apply`, `rollout restart`, `curl /health` smoke test.

The deploy stage parameter `llmProvider` flips `deterministic` ↔ `azure_openai`. The secret is
created/updated by the pipeline from the `AZURE_OPENAI_API_KEY` variable.

## Deploy without the pipeline (laptop fallback)

Useful for first deploy or when iterating locally:

```bash
# from C:\Adports\AI-Test in a Bash terminal (git-bash, wsl, or the bundled bash terminal)
export K3S_HOST=10.0.99.51
export K3S_USER=dockeroot
export IMAGE_TAG=dev-$(date +%s)
export SSH_KEY=$HOME/.ssh/id_ed25519_k3s
bash scripts/deploy-to-k3s.sh
```

To enable Azure OpenAI in one shot:

```bash
export AZURE_OPENAI_API_KEY='<paste the key from docs/creds.md>'
export LLM_PROVIDER=azure_openai
bash scripts/deploy-to-k3s.sh
```

## Verify after deploy

From the laptop:

```bash
curl http://10.0.99.51:30080/health
curl -X POST http://10.0.99.51:30080/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
```

`/health` should return:

```json
{"status":"ok","version":"0.1.0","index_loaded":true,"llm_provider":"deterministic"}
```

`index_loaded=true` confirms the init container produced `chunks.jsonl` in the shared volume.

## Operating

```bash
ssh k3s
kubectl -n ai-learning get pods
kubectl -n ai-learning logs -l app.kubernetes.io/name=ai-learning-assistant -f
kubectl -n ai-learning describe deploy ai-learning-assistant
kubectl -n ai-learning rollout restart deploy/ai-learning-assistant
```

Quality log (one JSON line per `/ask`) lives in the pod's `emptyDir` at `/app/logs/quality.jsonl`.
It does not survive a pod restart by design (no PVC for this single-node demo). For persistent
logs, add a PVC and mount it at `/app/logs`.

## Switching to Azure OpenAI later

```bash
ssh k3s
kubectl -n ai-learning create secret generic ai-learning-secrets \
  --from-literal=AZURE_OPENAI_API_KEY='<key>' \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n ai-learning patch configmap ai-learning-config \
  --type merge -p '{"data":{"LLM_PROVIDER":"azure_openai"}}'

kubectl -n ai-learning rollout restart deploy/ai-learning-assistant
```

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `ImagePullBackOff` / `ErrImagePull` | image not imported into containerd | re-run `sudo k3s ctr images import`; confirm with `sudo k3s ctr images ls \| grep ai-learning` |
| `/health` returns `index_loaded=false` | init container didn't run or failed | `kubectl -n ai-learning describe pod ...`; check `initContainerStatuses` |
| Pipeline hangs on `k3s ctr import` | sudo password prompt | apply the sudoers entry in step 3 above |
| SSH task fails with permission denied | public key not in `~/.ssh/authorized_keys` | re-run the upload command from `setup-ssh-windows.ps1` |
| `kubectl: command not found` over SSH | k3s installs it at `/usr/local/bin`, not in dockeroot PATH | use full path `/usr/local/bin/kubectl` or set PATH in `~/.bashrc` |
| `Forbidden` on apply | wrong `KUBECONFIG` | `export KUBECONFIG=$HOME/.kube/config` (set up by bootstrap script) |
| Cannot reach `10.0.99.51:30080` from laptop | firewall on the k3s host | check `firewalld`/`ufw`; `nc -zv 10.0.99.51 30080` |

## Security notes

- `docs/creds.md` contains a real Azure OpenAI key. It is gitignored and dockerignored, but
  rotate the key once it has been shared via the assignment.
- The SSH password `dockeroot` (literal) should also be rotated as soon as key-based auth is
  verified working.
- The pipeline never echoes `AZURE_OPENAI_API_KEY`; Azure DevOps masks secret variables in
  task output. Do not print it from inline scripts.
- The container runs as a non-root user (`appuser`, uid 1000). The k8s `securityContext`
  enforces `runAsNonRoot: true`.
