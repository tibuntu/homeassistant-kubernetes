# Troubleshooting Guide

This guide helps you resolve common issues with the Kubernetes integration for Home Assistant.

## Authentication Issues (401 Unauthorized)

### Problem

You see errors like:

```
Failed to stop deployment longhorn-ui
Authentication failed while fetching kubernetes_<entry id> data: Kubernetes API rejected the configured token
```

Home Assistant also shows a reauthentication prompt. The probe line `aiohttp connection test failed with status: 401` appears at DEBUG level only.

### Solution

#### Step 1: Verify RBAC Setup

Check whether the ServiceAccount actually has the permission the failing call needs:

```bash
kubectl auth can-i list deployments \
  --as=system:serviceaccount:homeassistant:homeassistant-kubernetes-integration

# Everything the ServiceAccount is allowed to do
kubectl auth can-i --list \
  --as=system:serviceaccount:homeassistant:homeassistant-kubernetes-integration
```

If a verb is missing, install or upgrade the RBAC (see the next step). The full permission matrix is in the [RBAC Reference Guide](RBAC.md#complete-permission-matrix).

#### Step 2: Install or Upgrade the RBAC

1. Install the RBAC — with Helm:

```bash
helm install ha-k8s-rbac oci://ghcr.io/tibuntu/charts/homeassistant-kubernetes-rbac \
  --namespace homeassistant --create-namespace
```

Or with the plain manifests:

```bash
kubectl apply -f manifests/full/         # or manifests/read-only/
```

2. Extract the token:

```bash
kubectl get secret homeassistant-kubernetes-integration-token -n homeassistant -o jsonpath='{.data.token}' | base64 -d
```

#### Step 3: Verify Token Permissions

Test if your token has the correct permissions:

```bash
# Replace YOUR_TOKEN with the actual token
curl -H "Authorization: Bearer YOUR_TOKEN" https://YOUR_CLUSTER_HOST:6443/api/v1/

# Test deployment scaling permissions
curl -H "Authorization: Bearer YOUR_TOKEN" https://YOUR_CLUSTER_HOST:6443/apis/apps/v1/namespaces/default/deployments
```

#### Step 4: Update the Token in Home Assistant

When the cluster rejects the stored token, the integration detects it on the next poll and Home Assistant shows a **"Reauthentication needed"** notification for the entry. Click **Reconfigure** on that notification, paste the new token, and submit — the host, port, and TLS settings are kept as they are.

You can also update the token at any time without waiting for the prompt:

1. Go to **Settings** → **Devices & Services**
2. Find your Kubernetes integration, open the three-dot menu (**...**) and select **Reconfigure**
3. Update the API token with the new token from Step 2
4. Save the configuration

> **Note:** If Home Assistant runs inside the cluster with **Prefer in-cluster ServiceAccount token** enabled, routine token rotation is handled automatically — the integration re-reads the projected token and retries before ever asking you to re-authenticate. A reauthentication prompt in that setup usually means the ServiceAccount or its ClusterRoleBinding was deleted — submitting a token there also switches the entry off in-cluster mode so the pasted token takes effect. Re-enable **Prefer in-cluster ServiceAccount token** via **Reconfigure** once the ServiceAccount is back.

### Required RBAC Permissions

The service account needs these permissions:

```yaml
# Read permissions
- apiGroups: [""]
  resources: ["nodes", "services"]
  verbs: ["list", "watch"]
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list", "watch"]
- apiGroups: [""]
  resources: ["namespaces"]
  verbs: ["list"]

# Deployment permissions (restart and scaling)
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["list", "watch", "patch"]
- apiGroups: ["apps"]
  resources: ["deployments/scale"]
  verbs: ["patch"]
```

## Missing Permissions Repair Issue

### Problem

Home Assistant shows a repair issue titled **Missing permissions for `<resources>` on `<cluster>`**. If the ServiceAccount also lacks `list` on that resource, every poll fails and all of the integration's entities become unavailable until the permission is granted — the integration never shows a partial or empty cluster. The exceptions are `hpas`, `httproutes`, `certificates`, `pvcs` and `storageclasses`: none owns per-resource entities, so a forbidden HPA, HTTPRoute, Certificate, PersistentVolumeClaim or StorageClass list just turns that feature off (with a single warning in the log) and everything else keeps working.

### Solution

The ServiceAccount's ClusterRole lacks `list` or `watch` on the named resource — typically after upgrading to a release that monitors a new resource type. Re-apply the bundled RBAC (`helm upgrade` with the chart, or `kubectl apply -f` with the set you use, `manifests/full/` or `manifests/read-only/`), or add the rule to your custom manifest. For `hpas`, `httproutes`, `certificates` and `pvcs`/`storageclasses` you can instead opt out under **Configure → Disable data collection for → HorizontalPodAutoscalers** / **HTTPRoutes** / **Certificates** / **PersistentVolumeClaims** if you don't want to grant the `autoscaling` / `gateway.networking.k8s.io` / `cert-manager.io` / PVC and StorageClass rules; that also silences the repair issue. Each affected watch retries once a minute, and the issue clears on its own once every watch delivers an event or stays open (after a list 403, on the next successful list); reload the integration (**Settings → Devices & Services → Kubernetes → ⋮ → Reload**) if you don't want to wait.

If the issue appears right after restarting the API server (for example a k3s restart) although the RBAC is complete, it's transient: the authorizer denies requests until it has loaded its rules. It clears within a few minutes without any action — once the retried watch delivers its first event or bookmark. See the [RBAC Reference](RBAC.md) for the full permission matrix.

### Problem: HTTPRoutes don't appear in the Network tab

The Network tab only shows an HTTPRoutes section when the cluster has HTTPRoutes the integration may list. Check, in this order: the Gateway API CRDs are installed and serve `gateway.networking.k8s.io/v1` (Gateway API 1.0 or newer — the log says "Gateway API is not installed on this cluster" at info level otherwise; this is a normal state and raises no repair issue); the ServiceAccount may list and watch `httproutes` (a missing rule raises the *Missing permissions* repair issue above and logs "Listing HTTPRoutes is forbidden" — re-apply the bundled RBAC); **HTTPRoutes** is not selected under **Configure → Disable data collection for**; and, with namespace filtering, the routes live in a monitored namespace.

### Problem: Certificates don't appear in the Network tab, or Certificate Problems stays at 0

Both need cert-manager serving `cert-manager.io/v1` — the log says "cert-manager is not installed on this cluster" at info level otherwise (a normal state, no repair issue); the sensor exists regardless and simply shows 0. Then check that the ServiceAccount may list and watch `certificates` (a missing rule raises the *Missing permissions* repair issue above and logs "Listing Certificates is forbidden" — re-apply the bundled RBAC); that **Certificates** is not selected under **Configure → Disable data collection for**; and, with namespace filtering, that the Certificates live in a monitored namespace. Without cert-manager, disable **Certificates** to remove the sensor.

### Problem: A Pending PersistentVolumeClaim is not in PVC Problems, or one is that shouldn't be

A Pending claim counts only after 15 minutes, and not while its StorageClass binds `WaitForFirstConsumer` and no pod has been scheduled for it — such a claim waits for its first pod by design (local-path, the default class of k3s and kind, works this way). Once the scheduler picks a node (the `volume.kubernetes.io/selected-node` annotation) the claim is expected to bind, and counts again if it stays Pending. A claim that is meant to stay Pending longer (a PersistentVolume you create by hand later) is counted; check its events with `kubectl describe pvc`. An empty Storage tab with PVCs in the cluster usually means the ServiceAccount may not list `persistentvolumeclaims` (the log says "Listing PersistentVolumeClaims is forbidden" — re-apply the bundled RBAC).

## Pod Logs Dialog Shows an Error

### Problem

The **Logs** dialog in the panel's Pods tab shows an error instead of logs.

### Solution

- **Status 403** — the ServiceAccount lacks `get` on `pods/log`. Re-apply the bundled RBAC (`helm upgrade`, or `kubectl apply -f manifests/full/`); the `read-only` set does not grant it. With `rbac.writeNamespaces` set to namespace names, a 403 for a pod outside the listed namespaces is expected: logs are readable only in the listed namespaces. This never raises a repair issue, so the dialog is the only place it shows up. See the [RBAC Reference](RBAC.md#8-pod-log-dialog-pod-logs-request-failed-with-status-403).
- **Status 400 with "Previous container"** — the container has not restarted yet, so there is no previous run to show. Untick the option.
- **"Pod logs are disabled"** — turn on **Configure → Enable pod logs in the panel (experimental)**.
- **No Logs button at all** — the option is off for that cluster, or you are not a Home Assistant administrator (the panel hides it, and the server refuses non-admins anyway).

## Connection Issues

### Problem

Cannot connect to Kubernetes API server. While the API is unreachable (network outage, TLS error, 5xx from the API server) the coordinator's poll fails and every entity becomes **unavailable**; nothing is deleted, and the entities recover on the next successful poll. If the API is unreachable when Home Assistant starts, the integration shows "Retrying setup" and keeps retrying until the cluster answers — it no longer loads with empty entities.

### Solution

1. **Verify Cluster Accessibility**

   ```bash
   kubectl cluster-info
   ```

2. **Check Network Connectivity**

   ```bash
   # Test if the API server is reachable
   curl -k https://YOUR_CLUSTER_HOST:6443/api/v1/
   ```

3. **Verify SSL Certificate**
   - If using self-signed certificates, set `verify_ssl: false` in the configuration
   - For custom CA certificates, provide the certificate path in the configuration

## Deployment Scaling Issues

### Problem: "managed by a HorizontalPodAutoscaler; adjust the HPA's min/max replicas instead"

A HorizontalPodAutoscaler targets the workload and would reset any replica count other than 0 within seconds, so `scale_workload` and the replica number reject it up front. Change the HPA instead (`kubectl edit hpa NAME -n NAMESPACE`), or scale to 0 / turn the switch off, which the HPA leaves alone. See [HPA-managed workloads](ENTITIES.md#hpa-managed-workloads).

### Problem

Deployment scaling operations fail.

### Solution

1. **Check Deployment Exists**

   ```bash
   kubectl get deployments -n NAMESPACE
   ```

2. **Verify Namespace**
   - Ensure the deployment is in the correct namespace
   - Check if you're monitoring all namespaces or a specific one

3. **Check Resource Quotas**

   ```bash
   kubectl describe resourcequota -n NAMESPACE
   ```

## Common Configuration Issues

### Problem

Integration shows incorrect data or no data.

### Solution

1. **Check Namespace Configuration**
   - If `monitor_all_namespaces: false`, ensure the selected namespaces exist in your cluster
   - If `monitor_all_namespaces: true`, ensure you have cluster-wide permissions

2. **Verify Host Configuration**
   - Remove protocol prefixes (http://, https://) from the host
   - Use only the hostname or IP address

3. **Check Port Configuration**
   - Default Kubernetes API port is 6443
   - k3s also uses 6443; other distributions may differ
   - Verify with `kubectl config view`

## Debugging

### Enable Debug Logging

Add this to your `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.kubernetes: debug
```

### Check Home Assistant Logs

Look for detailed error messages in the Home Assistant logs:

```bash
# If running in Docker
docker logs homeassistant

# If running in Kubernetes
kubectl logs -n homeassistant deployment/homeassistant
```

### Test API Endpoints Manually

Use curl to test API endpoints directly:

```bash
# Test basic connectivity
curl -H "Authorization: Bearer YOUR_TOKEN" https://YOUR_CLUSTER_HOST:6443/api/v1/

# Test deployments endpoint
curl -H "Authorization: Bearer YOUR_TOKEN" https://YOUR_CLUSTER_HOST:6443/apis/apps/v1/namespaces/default/deployments

# Test scaling endpoint
curl -X PATCH \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/strategic-merge-patch+json" \
  -d '{"spec":{"replicas":0}}' \
  https://YOUR_CLUSTER_HOST:6443/apis/apps/v1/namespaces/default/deployments/DEPLOYMENT_NAME/scale
```

## Downloading Diagnostics for Bug Reports

Home Assistant can export a redacted snapshot of the integration's configuration and runtime state. Attaching this to a GitHub issue is the fastest way to get a useful response.

1. Go to **Settings** → **Devices & Services**.
2. Find the **Kubernetes** integration and click the **⋮** menu next to your cluster.
3. Choose **Download diagnostics**.
4. Attach the resulting JSON file to your GitHub issue.

The export includes the cluster host, namespaces, watch/panel options, coordinator status, and resource counts. The API token and CA certificate are automatically redacted before download.

## Getting Help

If you're still experiencing issues:

1. **Check the logs** with debug logging enabled
2. **Verify your Kubernetes cluster** is working correctly
3. **Test the API endpoints** manually using curl
4. **Create an issue** on the GitHub repository with:
   - Home Assistant version
   - Kubernetes version
   - Error logs
   - Diagnostics download (see section above)
   - Configuration (without sensitive data)

## Security Best Practices

1. **Use Service Accounts**: Always use service accounts instead of user tokens
2. **Principle of Least Privilege**: Only grant necessary permissions
3. **Regular Token Rotation**: Rotate tokens periodically
4. **Network Security**: Use network policies to restrict access
5. **Audit Logging**: Enable audit logging to monitor API access
