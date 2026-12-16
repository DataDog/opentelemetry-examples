# jaeger

Deploys a single-node, in-memory Jaeger instance for local development, using the official
[`jaegertracing/jaeger`][chart] Helm chart. All-in-one binary (Jaeger v2), no external storage
dependency — traces are held in memory and lost whenever the pod restarts.

## What this deploys

The chart's default config assumes Elasticsearch. `values.yaml` overrides it (via `userconfig`)
with a self-contained Jaeger v2 pipeline:

- **`otlp` receiver** — accepts traces over OTLP gRPC (4317) and HTTP (4318).
- **`jaeger_storage` extension** — an in-memory `memstore` backend, capped at 100,000 traces.
- **`jaeger_query` extension** — serves the UI (16686) and gRPC query API (16685) from `memstore`.
- **`healthcheckv2` extension** — backs the chart's default liveness/readiness probes.
- **Service Performance Monitoring (SPM)**: the Monitor tab of the Jaeger UI shows the request rate, error rate, and
  duration of each service and operation ([SPM documentation][spm]). The `span_metrics` connector computes these
  metrics from the spans that Jaeger receives. The `otlp_http/prometheus` exporter pushes them to the OTLP receiver of
  the Prometheus server of [`../prometheus`](../prometheus). The `prometheus` metric backend of the `jaeger_storage`
  extension reads them back for the UI.

## Prerequisites

- `helm` and `kubectl`, pointed at the target cluster.
- For SPM, the Prometheus server of [`../prometheus`](../prometheus), reachable at
  `prometheus-server.prometheus.svc.cluster.local:80`. Without it, the traces still work, but the Monitor tab shows
  errors and Jaeger logs export errors.

## Install

```sh
./install
```

This creates the `jaeger` namespace (if needed), adds the `jaegertracing` Helm repo, and
installs/upgrades the `jaeger` release from `values.yaml`.

## Send traces to it

From inside the cluster:

```
grpc://jaeger.jaeger.svc.cluster.local:4317
http://jaeger.jaeger.svc.cluster.local:4318
```

## View traces

```sh
kubectl port-forward -n jaeger svc/jaeger 16686:16686
open http://localhost:16686
```

The Monitor tab shows the metrics about one minute after the first traces: the `span_metrics` connector flushes its
metrics every 15 seconds, and SPM computes rates over a time window.

## Uninstall

```sh
./uninstall
```

Removes the `jaeger` Helm release (and all in-memory trace data with it). The `jaeger`
namespace itself is left in place.

[chart]: https://github.com/jaegertracing/helm-charts/tree/main/charts/jaeger
[spm]: https://www.jaegertracing.io/docs/latest/architecture/spm/
