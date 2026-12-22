# Send the telemetry to several observability backends

This demo shows that the DDOT SDKs follow the OpenTelemetry semantic conventions. The daemon OpenTelemetry Collector
sends the same telemetry to Datadog and to open source backends:

- traces to Datadog and to [Jaeger](jaeger), over OTLP gRPC;
- metrics to Datadog and to [Prometheus](prometheus), over OTLP HTTP.

Jaeger also computes request, error, and duration metrics from the spans, stores them in Prometheus, and shows them in
its Monitor tab.

## Install

1. Install the backends, Prometheus first, because Jaeger stores its span metrics in it:

   ```sh
   ./prometheus/install
   ./jaeger/install
   ```

2. Install the Datadog OTel Kube Stack with the
   [`export-to-datadog-jaeger-and-prometheus`](../../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
   overlay:

   ```sh
   cd ../../../guides/kubernetes/configuration/opentelemetry-kube-stack
   DD_INSTALL_FLOW=ddot ./install ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml
   ```

   To send the traces to Jaeger only, without Prometheus, skip the Prometheus install and use the
   [`export-to-datadog-and-jaeger`](../../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-and-jaeger/values.yaml)
   overlay instead: `DD_INSTALL_FLOW=ddot ./install ddot/examples/export-to-datadog-and-jaeger/values.yaml`. The Jaeger
   Monitor tab then shows errors, because it reads its metrics from Prometheus.

3. Deploy the astronomy store, from step 3 of [its README](../README.md).

## How the overlay works

- **Traces**: the `traces` pipeline of the daemon OpenTelemetry Collector exports to the `datadog/connector` and to
  `otlp_grpc/jaeger`. Jaeger gets every span that the SDKs send: the sampling of the `traces/sampling` pipeline only applies
  to Datadog.
- **Metrics**: Datadog requires delta temporality, and Prometheus requires cumulative temporality. The SDKs keep the
  delta temporality preference of the Datadog OTel Kube Stack, and the host and kubelet metrics are cumulative. The
  `metrics` pipeline sends all of them to a `forward/metrics` connector, which feeds two pipelines:
  - `metrics/datadog` converts the cumulative metrics to delta with `cumulative_to_delta` and `delta_to_rate`, and
    exports them to Datadog;
  - `metrics/prometheus` converts the delta metrics to cumulative with `delta_to_cumulative`, and exports them to
    Prometheus.

  See rules C-06 and S-04 of
  [ADAPT-EXISTING-CONFIG.md](../../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/ADAPT-EXISTING-CONFIG.md).
- **Daemon OpenTelemetry Collector image**: the DDOT Collector doesn't include the `delta_to_cumulative` processor, so
  the overlay runs the daemon OpenTelemetry Collector with the upstream OpenTelemetry Collector Contrib image,
  `otel/opentelemetry-collector-contrib`. The `cluster` OpenTelemetry Collector keeps the DDOT Collector. The comments
  of the overlay list what changes with the upstream OpenTelemetry Collector Contrib.
- **What stays in Datadog only**: the logs, the cAdvisor metrics, and the APM RED metrics: the request rate, error
  rate, and duration of each service and operation, which the Datadog documentation calls trace metrics (`trace.*`).
  The `datadog/connector` computes APM RED metrics, and only the `datadog` exporter handles them.
- **Request, error, and duration metrics in Prometheus**: Jaeger computes them from the spans that it receives, with
  its own `span_metrics` connector, and pushes them to Prometheus as `traces_span_metrics_*`. The daemon OpenTelemetry
  Collector doesn't compute them, so the requests aren't counted twice in Datadog. See [`jaeger`](jaeger).
- **What Prometheus also gets**: the host and kubelet metrics, and the OpenTelemetry Collector's internal metrics. The
  chart presets add the `host_metrics` and `kubelet_stats` receivers to the `metrics` pipeline, and the OpenTelemetry
  Collector exports its internal metrics to its own `otlp` receiver.
- **Cluster metrics**: the `cluster` OpenTelemetry Collector exports the kube-state-metrics metrics, the `k8s_cluster`
  metrics, the OpenTelemetry Operator metrics, and its internal metrics to Datadog and Prometheus. Its
  `metrics/prometheus` pipeline reuses the receivers of its Datadog pipelines, and leaves out their Datadog-specific
  processors, so the kube-state-metrics metrics keep their names and labels in Prometheus, such as `kube_pod_info` with
  `namespace` and `pod`. These metrics are cumulative, so the `cluster` OpenTelemetry Collector keeps the DDOT Collector
  image.

## Maintenance

When the DDOT Collector includes the `delta_to_cumulative` processor, remove `collectors.daemon.image` from the overlay,
and run `make generate-examples` in `guides/kubernetes/configuration/opentelemetry-kube-stack`.
