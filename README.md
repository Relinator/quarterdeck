# Quarterdeck

A Slack bot for Kubernetes operations on **OCI OKE (us-ashburn-1)**.
Runs inside the cluster via Socket Mode — no public ingress required.

## Features

| Command | Permission | Description |
|---|---|---|
| `/pods [namespace]` | viewer | List pods with status |
| `/pod-describe <pod> [namespace]` | viewer | Describe a pod |
| `/pod-logs <pod> [--namespace ns] [--lines n] [--container c]` | viewer | Fetch pod logs |
| `/pod-pin <pod>` | viewer | Pin a pod to your quick list |
| `/pod-unpin <pod>` | viewer | Unpin a pod |
| `/pod-pins` | viewer | Show your pinned pods |
| `/namespaces` | viewer | List all namespaces |
| `/use-ns <namespace>` | viewer | Set your default namespace |
| `/my-ns` | viewer | Show your current default namespace |
| `/deployments [namespace]` | viewer | List deployments with status |
| `/deployment-describe <deployment> [namespace]` | viewer | Describe a deployment |
| `/scale <deployment> <replicas> [namespace]` | operator | Scale a deployment |
| `/restart <deployment> [namespace]` | operator | Rollout restart a deployment |
| `/deploy <deployment> <image> [namespace]` | operator | Update container image |
| `/qd-grant @user <role>` | admin | Grant a role |
| `/qd-revoke @user` | admin | Revoke a role |
| `/qd-roles` | admin | List all user roles |
| `/qd-whoami` | any | Show your role |
| `/help` | any | Show available commands for your role |

**Roles:** `viewer` → `operator` → `admin`

---

## Prerequisites

- OCI OKE cluster in `us-ashburn-1`
- OCIR repository in `iad.ocir.io`
- A Slack app with Socket Mode enabled and the slash commands above registered
- `kubectl` configured for your cluster

---

## Slack App Setup

1. Create a new app at <https://api.slack.com/apps>.
2. Enable **Socket Mode** (Settings → Socket Mode). Copy the **App-Level Token** (`xapp-…`).
3. Add a **Bot User** (App Home → App Display Name).
4. Register each slash command (Slash Commands → Create New Command).
5. Add OAuth scopes under **Bot Token Scopes**:
   - `commands`, `chat:write`, `users:read`
6. Install the app to your workspace. Copy the **Bot User OAuth Token** (`xoxb-…`).

---

## Local Development

```bash
# 1. Clone and set up a virtual environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure environment
cp .env.example .env
# Edit .env with your Slack tokens and KUBECONFIG path

# 3. Run
python app.py
```

---

## Deploy to OKE

### 1. Bootstrap the namespace and RBAC

```bash
kubectl create namespace quarterdeck
kubectl apply -f k8s-manifests/rbac.yaml
kubectl apply -f k8s-manifests/pvc.yaml
```

### 2. Create the Slack secret

```bash
cp k8s-manifests/secret.yaml.example k8s-manifests/secret.yaml
# Edit secret.yaml with real tokens
kubectl apply -f k8s-manifests/secret.yaml
```

### 3. Create the OCIR image-pull secret

```bash
kubectl create secret docker-registry ocir-secret \
  --docker-server=iad.ocir.io \
  --docker-username='<tenancy-namespace>/oracleidentitycloudservice/<your-email>' \
  --docker-password='<oci-auth-token>' \
  -n quarterdeck
```

### 4. Build and push the image

```bash
docker build -t iad.ocir.io/<tenancy-namespace>/quarterdeck:latest .
docker push iad.ocir.io/<tenancy-namespace>/quarterdeck:latest
```

### 5. Deploy

Update `TENANCY_NAMESPACE` in `k8s-manifests/deployment.yaml`, then:

```bash
kubectl apply -f k8s-manifests/deployment.yaml
kubectl rollout status deployment/quarterdeck -n quarterdeck
```

---

## CI/CD (GitHub Actions)

The workflow in `.github/workflows/ci.yml` runs tests on every push/PR and
builds + pushes the image to OCIR on merges to `main`.

Required GitHub secrets:

| Secret | Description |
|---|---|
| `OCIR_TENANCY_NAMESPACE` | Your OCI tenancy namespace |
| `OCIR_USERNAME` | `<tenancy-ns>/oracleidentitycloudservice/<email>` |
| `OCIR_AUTH_TOKEN` | OCI auth token (not your password) |
| `OKE_KUBECONFIG` | Base64-encoded kubeconfig (optional, enables auto-deploy) |

---

## Initial Role Bootstrap

The first admin must be seeded directly into the state file on the PVC:

```bash
# Find the pod name
kubectl get pods -n quarterdeck

# Exec into it
kubectl exec -it <pod-name> -n quarterdeck -- python - <<'EOF'
from state.roles import set_role, load_roles
load_roles()
set_role("UYOURSLACKUSERID", "admin")
print("Done")
EOF
```

After that, use `/qd-grant @user admin` from Slack.

---

## Project Layout

```
quarterdeck/
├── app.py                     # Entry point
├── handlers/
│   ├── pods.py                # /pods, /pod-describe, /pod-pin*
│   ├── logs.py                # /pod-logs
│   ├── namespaces.py          # /namespaces, /use-ns, /my-ns
│   ├── deployments.py         # /deployments, /deployment-describe
│   ├── operations.py          # /scale, /restart, /deploy
│   └── admin.py               # /qd-grant, /qd-revoke, /qd-roles, /qd-whoami
├── state/
│   ├── roles.py               # RBAC for the bot itself
│   └── pod_store.py           # User preferences (default namespace, pinned pods)
├── k8s/
│   ├── client.py              # Kubernetes API wrappers
│   └── slack_utils.py         # Block Kit formatting helpers
├── k8s-manifests/
│   ├── rbac.yaml              # ServiceAccount + ClusterRole + Binding
│   ├── deployment.yaml        # Bot deployment (references OCIR image)
│   ├── pvc.yaml               # OCI Block Volume for state
│   └── secret.yaml.example    # Template – never commit real secret.yaml
├── tests/
│   ├── test_roles.py
│   ├── test_pod_store.py
│   ├── test_handlers.py
│   └── test_k8s_client.py
├── Dockerfile
├── requirements.txt
├── .env.example
└── .github/workflows/ci.yml
```

---

## Running Tests

```bash
pip install pytest pytest-cov
pytest tests/ -v
```
