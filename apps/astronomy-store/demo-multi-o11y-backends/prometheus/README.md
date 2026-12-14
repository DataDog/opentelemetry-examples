# prometheus

Deploys a single Prometheus server for local development with the official
[`prometheus-community/prometheus`][chart] Helm chart. It receives metrics over OTLP from the daemon OpenTelemetry
Collector. There's no persistent volume, so the metrics are lost whenever the pod restarts.

## What this deploys

`values.yaml` configures the chart as follows:

- **OTLP receiver**: the `web.enable-otlp-receiver` flag serves OTLP over HTTP on `/api/v1/otlp/v1/metrics`. It
  accepts cumulative metrics only. See [Using Prometheus as your OpenTelemetry backend][prom-otel].
- **Out-of-order ingestion**: `server.tsdb.out_of_order_time_window` is `30m`, as the Prometheus guide recommends for
  OTLP.
- **Promoted resource attributes**: `server.otlp.promote_resource_attributes` turns the Kubernetes, host, environment,
  and version resource attributes into labels. Prometheus maps `service.namespace` and `service.name` to `job`, and
  `service.instance.id` to `instance`. It puts the other resource attributes on the `target_info` metric only.
- **No Kubernetes scrapes**: the OpenTelemetry Collector already collects the Kubernetes and host metrics. The chart's
  Alertmanager, kube-state-metrics, node exporter, and Pushgateway are disabled, as are its Kubernetes scrape jobs.
  Prometheus only scrapes itself.

## Who sends metrics to it

- The daemon OpenTelemetry Collector of the
  [`export-to-datadog-jaeger-and-prometheus`](../../../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
  example: the application, host, and kubelet metrics.
- The cluster OpenTelemetry Collector of the same example: the kube-state-metrics metrics (`kube_*`, `job` set to
  `kube-state-metrics`), the `k8s_cluster` metrics (`k8s_pod_phase`, `k8s_deployment_available`...), and the
  OpenTelemetry Operator metrics (`job` set to `opentelemetry-operator`).
- [Jaeger](../jaeger): the request, error, and duration metrics that its `span_metrics` connector computes from the
  spans (`traces_span_metrics_*`). Jaeger also queries them back for its Monitor tab.

## Prerequisites

- `helm` and `kubectl`, pointed at the target cluster.

## Install

```sh
./install
```

This creates the `prometheus` namespace if needed, adds the `prometheus-community` Helm repo, and installs or upgrades
the `prometheus` release from `values.yaml`.

## Send metrics to it

From inside the cluster, with an OTLP HTTP exporter and cumulative temporality:

```
http://prometheus-server.prometheus.svc.cluster.local:80/api/v1/otlp/v1/metrics
```

The OpenTelemetry Collector's `otlp_http` exporter appends `/v1/metrics` to its `endpoint`: set it to
`http://prometheus-server.prometheus.svc.cluster.local:80/api/v1/otlp`. See the
[`export-to-datadog-jaeger-and-prometheus`](../../../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
example of the Datadog OTel Kube Stack.

## View metrics

```sh
kubectl port-forward -n prometheus svc/prometheus-server 9090:80
open http://localhost:9090
```

## Uninstall

```sh
./uninstall
```

This removes the `prometheus` Helm release and all its metrics. It leaves the `prometheus` namespace in place.

[chart]: https://github.com/prometheus-community/helm-charts/tree/main/charts/prometheus
[prom-otel]: https://prometheus.io/docs/guides/opentelemetry/
