# Values files for the OpenTelemetry Kube Stack Helm chart

Reference values files for the [opentelemetry-kube-stack][chart] Helm chart, configured to send Kubernetes telemetry to Datadog. 

## What this deploys

The `opentelemetry-kube-stack` chart installs the OpenTelemetry Operator and renders one `OpenTelemetryCollector` CR for each entry under `collectors:`. These values files configure two of them:

- **`cluster`** — a single-replica Deployment responsible for cluster-scope telemetry: scraping kube-state-metrics and watching Kubernetes objects.
- **`daemon`** — a DaemonSet running on every node, responsible for node-scope telemetry (host and kubelet metrics) and for terminating the OTLP endpoint that application workloads send traces, logs, and metrics to.

You can also install the **host profiler** OpenTelemetry Collector — a DaemonSet that runs the OpenTelemetry eBPF profiler on every node and exports profiles to Datadog. See [Host profiler (optional)](#host-profiler-optional).

## Prerequisites

- A Kubernetes secret named `datadog-secret` with keys `api-key` (required) and `dd-site` (optional; defaults to `datadoghq.com`).
- [cert-manager][cm] installed in the cluster, for the operator's admission webhook.
- For the optional host profiler only: Linux nodes with kernel >= 5.10 and Kubernetes >= 1.30.
  The host profiler's `securityContext` uses the container-level `appArmorProfile` field,
  introduced in 1.30.

## Quickstart

Configure the installer with environment variables, then run it:

| Variable | Description | Default |
|---|---|---|
| `DD_API_KEY` | Datadog API key. Required. | None |
| `DD_INSTALL_FLOW` | Installation flow: `upstream` (OTLP/HTTP exporter and upstream OpenTelemetry SDKs) or `ddot` (Datadog exporter, DDOT SDKs, and the Datadog Agent). | None (required) |
| `DD_SITE` | Datadog site, for example `datadoghq.eu`. | `datadoghq.com` |
| `K8S_CLUSTER_TYPE` | Kubernetes platform: `eks` (EKS), `gcp` (GKE), `aks` (AKS), or `other`. | `other` |
| `K8S_CLUSTER_NAME` | Kubernetes cluster name. For `eks`, `gcp`, and `aks`, overrides the auto-detected name. | Auto-detected for `eks`, `gcp`, and `aks`; unset otherwise |
| `DEPLOYMENT_ENVIRONMENT_NAME` | Value of the `deployment.environment.name` resource attribute. | `production` |
| `DD_AGENT_ENABLED` | Install the Datadog Agent in the `ddot` flow: `true` or `false`. | `true`, or `false` when `DD_COLLECTOR_ENABLED` is `false` |
| `DD_APP_KEY` | Datadog application key. Enables Fleet Automation for the Datadog Agent. | Unset |
| `DD_AUTOINSTRUMENTATION_ENABLED` | Enable autoinstrumentation: `true` or `false`. | `true` |
| `DD_COLLECTOR_ENABLED` | Install the OpenTelemetry Collectors: `true` or `false`. | `true` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OTLP/HTTP endpoint of the OpenTelemetry Collector that autoinstrumented workloads send telemetry to, for example `http://my-collector.my-namespace.svc.cluster.local:4318`. Required when `DD_COLLECTOR_ENABLED` is `false`. | Unset |
| `DD_HOST_PROFILER_ENABLED` | Enable the eBPF host profiler: `true` or `false`. See [Host profiler (optional)](#host-profiler-optional). | `false` |
| `DD_HOST_PROFILER_NETWORK_POLICY` | Host profiler egress policy: `none`, `standard`, `cilium`, or `auto`. | `auto` on new installs |
| `DD_INSTRUMENTATION_TELEMETRY_ENABLED` | Send install telemetry to Datadog when the installation exits: `true` or `false`. See [Install telemetry](#install-telemetry). | `true` |

```sh
DD_API_KEY="<your-datadog-api-key>" \
DD_INSTALL_FLOW=upstream \
K8S_CLUSTER_TYPE=eks \
bash -c "$(curl -fsSL https://raw.githubusercontent.com/DataDog/opentelemetry-examples/v0.1.1/guides/kubernetes/configuration/opentelemetry-kube-stack/install)"
```

Alternatively, copy `.env.example` to `.env`, fill it in, and load it before running the installer:

```sh
cp .env.example .env
# Edit .env
source .env
bash -c "$(curl -fsSL https://raw.githubusercontent.com/DataDog/opentelemetry-examples/v0.1.1/guides/kubernetes/configuration/opentelemetry-kube-stack/install)"
```

When you re-run the installer, variables that are not set, except `DD_API_KEY`, `DD_APP_KEY`, and `OTEL_EXPORTER_OTLP_ENDPOINT`, take their value from the previous run.

For EKS, GKE, and AKS, the installer enables the matching resource-detection preset.

It then:

- creates the `opentelemetry-operator-system` namespace and, when it installs the OpenTelemetry Collectors, the `datadog-secret` secret;
- installs cert-manager when needed;
- installs or upgrades the OpenTelemetry Kube Stack Helm chart with `upstream/values.yaml` (`upstream`) or `ddot/values.yaml` (`ddot`), and optionally enables the host profiler; and
- for `ddot`, unless `DD_AGENT_ENABLED=false`, installs or upgrades the Datadog Agent.

## Install with values files

To perform the same installation without the interactive script, create a Kubernetes secret for the Datadog credentials,
install cert-manager, then apply a platform-specific values overlay.

Set the Datadog credentials:

```sh
export DD_API_KEY="<your-datadog-api-key>"
export DD_SITE="datadoghq.com" # Use your Datadog site when different.
```

Create the namespace and secret consumed by the OpenTelemetry Collectors:

```sh
kubectl create namespace opentelemetry-operator-system \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl create secret generic datadog-secret \
  --namespace opentelemetry-operator-system \
  --from-literal="api-key=$DD_API_KEY" \
  --from-literal="dd-site=$DD_SITE" \
  --dry-run=client -o yaml | kubectl apply -f -
```

Install cert-manager:

```sh
helm repo add jetstack https://charts.jetstack.io
helm repo update
helm upgrade --install cert-manager jetstack/cert-manager \
  --namespace cert-manager \
  --create-namespace \
  --set crds.enabled=true \
  --wait \
  --timeout 5m
```

Create `deployment/values.yaml` by copying the example for the cluster platform, then set its deployment environment.
EKS, GKE, and AKS enable the appropriate resource detector and automatically determine `k8s.cluster.name`:

```sh
mkdir -p deployment

# Choose one:
cp upstream/examples/eks-deployment/values.yaml deployment/values.yaml
cp upstream/examples/gcp-deployment/values.yaml deployment/values.yaml
cp upstream/examples/aks-deployment/values.yaml deployment/values.yaml
```

For other Kubernetes platforms, start with the manual cluster-name example and replace `my-k8s-cluster` and `production`
with the cluster name and deployment environment. `DD_SITE` continues to be sourced from `datadog-secret`.

```sh
mkdir -p deployment
cp upstream/examples/manually-set-k8s-cluster-name/values.yaml deployment/values.yaml
```

The selected file is an overlay for this directory's base `upstream/values.yaml`; add any deployment-specific configuration to
`./deployment/values.yaml`. Install or upgrade the chart with both files:

```sh
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
helm upgrade --install opentelemetry-kube-stack \
  open-telemetry/opentelemetry-kube-stack \
  --version 0.29.0 \
  --namespace opentelemetry-operator-system \
  --values ./upstream/values.yaml \
  --values ./deployment/values.yaml
```

## Host profiler (optional)

This OpenTelemetry Collector runs the [Datadog host profiler][dd-host-profiler], Datadog's distribution of the [OpenTelemetry eBPF profiler][ebpf-profiler], as a DaemonSet on every node and exports profiles to Datadog's OTLP intake.

The host profiler is opt-in because its pods need more privileges than the other OpenTelemetry Collectors. Set `DD_HOST_PROFILER_ENABLED=true` before you run the installer. This enables the OpenTelemetry Collector and applies `ddot/host-profiler-rbac-values.yaml`.

Set `DD_HOST_PROFILER_NETWORK_POLICY` to choose its egress policy:

- `none`: The installer adds no policy.
- `standard`: Applies `ddot/host-profiler-network-policy.yaml`. It requires a CNI that enforces Kubernetes NetworkPolicy. The policy allows TCP 443 and 6443 to any destination. TCP 6443 covers clusters that evaluate egress after the Kubernetes Service translates TCP 443 to the API server's backend port.
- `cilium`: Applies `ddot/host-profiler-cilium-network-policy.yaml`. It scopes Datadog intake egress by hostname and requires Cilium with DNS policy support.
- `auto` (default on new installs): With no remembered or existing policy, the installer selects Cilium if Kubernetes discovery lists `CiliumNetworkPolicy`, or standard if discovery succeeds without listing it. It checks admission with a server-side dry-run before applying the selected manifest (the Cilium manifest requires `cilium.io/v2`). API discovery and dry-run do not verify traffic enforcement. If discovery or apply fails, the installer warns and does not try another kind.

On reruns, the installer uses the saved mode unless you set `DD_HOST_PROFILER_NETWORK_POLICY` explicitly. Older installs without a saved mode keep the previous default, `none`.

In `auto`, the installer remembers the kind of policy it finds or successfully applies. It leaves policies unchanged if
it finds both kinds, finds a policy that conflicts with the remembered kind, or remembers Cilium and its policy API is unavailable.
To switch, delete the previous installer policy if it still exists, then rerun the installer with the new mode explicitly set:

```sh
# Remove the standard policy:
kubectl delete networkpolicy -n opentelemetry-operator-system opentelemetry-kube-stack-host-profiler-egress
# Or remove the Cilium policy:
kubectl delete ciliumnetworkpolicy -n opentelemetry-operator-system opentelemetry-kube-stack-host-profiler-egress
```

In `auto`, the installer skips applying the standard policy if it finds any other Kubernetes egress policy in
`opentelemetry-operator-system` or can't list policies there. Kubernetes combines policy allows, so adding the standard
policy could widen an existing allowlist. This check can skip the standard policy even if the other policy only selects
unrelated pods.

For `auto` before the next tagged installer release, [run the installer from a local checkout](ddot/INSTALL.md#copy-the-configuration-files-locally).

## Cluster name detection

For EKS, AKS, and GKE, the installer enables the corresponding resource-detection preset in both OpenTelemetry
Collectors. The OpenTelemetry Collector then automatically populates `k8s.cluster.name`, unless `K8S_CLUSTER_NAME` is
set.

 For other Kubernetes platforms, the
installer sets `resourceAttributes.k8s.cluster.name` to `K8S_CLUSTER_NAME` if that variable is set.

See `upstream/examples/` for rendered values and manifests for each deployment type.

## Install telemetry

When the installation exits, the installer sends the following to Datadog:

- Exit code
- Step that failed, if any
- Whether the installer ran before on the cluster
- Installer version
- Install options
- Operating system
- Bash, Helm, kubectl, and Kubernetes versions

Nothing is sent on `ddog-gov.com` sites.

## Resource allocation

Both OpenTelemetry Collectors default to `500m` CPU / `1Gi` memory limits and `200m` CPU / `500Mi` memory requests. Scale up for large clusters.

## Chart version

Verified against:

- `opentelemetry-kube-stack` chart `>= 0.29.0`
- Upstream OpenTelemetry Collector Contrib image `otel/opentelemetry-collector-contrib >= 0.165.0` (set in the values files under `opentelemetry-operator.manager.collectorImage`)

[chart]: https://github.com/open-telemetry/opentelemetry-helm-charts/tree/main/charts/opentelemetry-kube-stack
[cm]: https://cert-manager.io/docs/installation/
[dd-host-profiler]: https://github.com/DataDog/datadog-agent/tree/main/cmd/host-profiler
[ebpf-profiler]: https://github.com/open-telemetry/opentelemetry-ebpf-profiler

## Appendix

### OpenTelemetry Operator Internal Metrics

The `cluster` OpenTelemetry Collector scrapes the operator manager's own Prometheus metrics via the
`prometheus/otel_operator` receiver (`values.yaml`, `collectors.cluster.config.receivers`).

As of v0.154.0 of the OpenTelemetry Operator, like any [controller-runtime][controller-runtime]-based operator, the
manager exposes the standard controller-runtime metrics registry (documented in the
[Kubebuilder metrics reference][kubebuilder-metrics]) on its `--metrics-bind-address` (secured with
`--metrics-secure`, port `8443` by default in this Helm chart, fronted by [kube-rbac-proxy][kube-rbac-proxy]). These are
generic reconciler metrics, not anything OTel-specific — the same set any Kubebuilder/controller-runtime operator emits:

- `controller_runtime_reconcile_total`, `controller_runtime_reconcile_errors_total`,
  `controller_runtime_reconcile_time_seconds` — reconcile loop counts, errors, and latency, per controller. A
  *reconciliation* is one run of a controller's control loop: whenever a watched resource (e.g. an
  `OpenTelemetryCollector` or `Instrumentation` custom resource) is created, updated, or deleted, the controller is
  asked to look at that object's current state and drive the cluster's actual
  state toward the desired state described in the resource spec — creating/updating the Deployment, ConfigMap,
  webhooks, etc. it owns. Reconciliations are also re-run periodically and after transient errors, so these metrics
  are the best signal for whether the operator is keeping up and succeeding.
- `workqueue_depth`, `workqueue_adds_total`, `workqueue_queue_duration_seconds`,
  `workqueue_work_duration_seconds` — health of each controller's *work queue*. Each controller has a work queue that
  decouples "an object changed" (an event from the informer/watch cache) from "process that object" (a
  reconciliation): watch events enqueue the object's key, and a pool of workers dequeues keys one at a time and runs
  the reconcile function for each. This queue also deduplicates rapid-fire updates to the same object and provides
  retry-with-backoff by re-enqueueing keys whose reconciliation failed. `workqueue_depth` is the number of items
  waiting to be processed (a sustained rise means the operator can't keep up), `workqueue_queue_duration_seconds` is
  how long items wait before a worker picks them up, and `workqueue_work_duration_seconds` is how long the actual
  reconcile takes once dequeued.
- `controller_runtime_active_workers` — number of reconcile workers currently running per controller.
- `controller_runtime_webhook_requests_total`, `controller_runtime_webhook_requests_in_flight`,
  `controller_runtime_webhook_latency_seconds` — count, concurrency, and latency of admission webhook calls, labeled
  by `webhook` path (e.g. the pod-mutating webhook that injects instrumentation, and the validating/mutating webhooks
  for the `OpenTelemetryCollector`/`Instrumentation` CRs). Distinct from the reconcile metrics above: webhooks run
  synchronously inside the Kubernetes API request path (at `Pod`/CR admission time), while reconciliation runs
  asynchronously afterwards.
- Standard Go/process runtime metrics (`go_*`, `process_*`).

kube-rbac-proxy sits in front of the metrics endpoint and, for any HTTP client to be let through, requires an
`Authorization: Bearer <token>` header over TLS — it forwards the token to the Kubernetes API server's
TokenReview/SubjectAccessReview endpoints to authenticate the caller and authorize the request (see
[kube-rbac-proxy's authentication/authorization docs][kube-rbac-proxy-auth]). The `prometheus/otel_operator` scrape
config (`values.yaml`, `collectors.cluster.config.receivers`) satisfies this by setting `scheme: https`,
`bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token` (the OpenTelemetry Collector pod's own
ServiceAccount token, mounted automatically), and `tls_config.insecure_skip_verify: true` since kube-rbac-proxy's
default self-signed serving certificate isn't in the scraper's trust store.

[controller-runtime]: https://github.com/kubernetes-sigs/controller-runtime
[kubebuilder-metrics]: https://book.kubebuilder.io/reference/metrics-reference
[kube-rbac-proxy]: https://github.com/brancz/kube-rbac-proxy
[kube-rbac-proxy-auth]: https://github.com/brancz/kube-rbac-proxy#authentication--authorization

