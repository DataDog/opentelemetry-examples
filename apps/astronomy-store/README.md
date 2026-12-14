Inspired by the OpenTelemetry Demo. Demonstrates OpenTelemetry automatic instrumentation.

Intended to be used with the `guides/kubernetes/configuration/opentelemetry-kube-stack/install` script, with
`DD_INSTALL_FLOW=ddot`.

This demo app is called `astronomy-store` instead of `astronomy-shop` to avoid confusion with the `astronomy-shop` demo
app that is part of the OpenTelemetry Demo while being similar.

The demo includes a single-node Kafka broker available to its workloads at
`kafka:9092`.

## Run the demo

### 1. Use a clean Kubernetes cluster

Use a Kubernetes cluster with no OpenTelemetry or Datadog installation, with `kubectl` and `helm` pointed at it
(`kubectl config current-context`). An existing OpenTelemetry Operator, Datadog Agent, or Datadog Operator conflicts
with the ones installed in the next step.

### 2. Install OpenTelemetry monitoring

We recommend installing Datadog's version of OpenTelemetry with the installer of the
[Datadog OTel Kube Stack](../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot) (see its
[installation guide](../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/INSTALL.md)). Upstream
OpenTelemetry also works: the services are instrumented with vendor-neutral OpenTelemetry, so any OpenTelemetry Operator
`Instrumentation` named `opentelemetry-kube-stack` in the `opentelemetry-operator-system` namespace, and any collector
receiving OTLP, works.

We recommend also exporting the telemetry to open source backends, such as Jaeger for the traces and Prometheus for the
metrics, to show that the same telemetry works with any backend:

1. Install Prometheus, then Jaeger, with [`demo-multi-o11y-backends/prometheus`](demo-multi-o11y-backends/prometheus)
   and [`demo-multi-o11y-backends/jaeger`](demo-multi-o11y-backends/jaeger). Jaeger stores the request, error, and
   duration metrics of its Monitor tab in Prometheus:

   ```sh
   ./demo-multi-o11y-backends/prometheus/install
   ./demo-multi-o11y-backends/jaeger/install
   ```

2. Install the Datadog OTel Kube Stack with the
   [`export-to-datadog-jaeger-and-prometheus`](../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
   overlay. The `daemon` collector then exports the traces to Datadog and Jaeger, and the metrics to Datadog and
   Prometheus:

   ```sh
   cd ../../guides/kubernetes/configuration/opentelemetry-kube-stack
   DD_INSTALL_FLOW=ddot ./install ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml
   ```

   For Jaeger only, skip the Prometheus install and use the
   [`export-to-datadog-and-jaeger`](../../guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/examples/export-to-datadog-and-jaeger/values.yaml)
   overlay instead: `DD_INSTALL_FLOW=ddot ./install ddot/examples/export-to-datadog-and-jaeger/values.yaml`. The
   Jaeger Monitor tab then shows errors, because it reads its metrics from Prometheus.

See [`demo-multi-o11y-backends`](demo-multi-o11y-backends) for more about this setup.

### 3. Build the container images

```sh
./build-images
```

`build-images` builds the images of the `ad`, `checkout`, `fraud-detection`, `frontend`, and `product-catalog` services,
named `<IMAGE_PREFIX>/<service>:<IMAGE_TAG>`. It also builds the `checkout` service with upstream OpenTelemetry
(`checkout/Dockerfile.upstream-otel`) as `<IMAGE_PREFIX>/checkout:<IMAGE_TAG>-upstream-otel`. Without arguments, it
builds the images locally with `docker build`. With `--push`, it builds them for `linux/amd64` with `docker buildx`,
pushes them to `IMAGE_PREFIX`, and records `IMAGE_PREFIX` and `IMAGE_TAG` in `.image-env` for `install-app`. It takes
these environment variables:

| Variable | Default | Description |
|---|---|---|
| `IMAGE_PREFIX` | `astronomy-store` | Image name prefix, typically your container registry, e.g. `ghcr.io/example/astronomy-store`. A trailing `/` is removed. |
| `IMAGE_TAG` | `latest`, or the short commit SHA with `--push` | Image tag. |
| `BUILDER` | `astronomy-store` | `docker buildx` builder name, with `--push` only. |

```sh
IMAGE_PREFIX=ghcr.io/example/astronomy-store IMAGE_TAG=v1.2.3 ./build-images --push
```

The script also reads the git metadata of the local checkout (remote URL, branch, commit) and passes it to the image
builds, see [Git/VCS metadata](#gitvcs-metadata). `./build-images --help` prints the usage.

The images must be available to the Kubernetes cluster's nodes (the manifests use `imagePullPolicy: IfNotPresent`):
with a local cluster such as Docker Desktop, the images built locally are directly available; otherwise, push them to a
registry the cluster can pull from (`./build-images --push`), or load them into the cluster (e.g. `kind load docker-image`).

### 4. Deploy the app

```sh
./install-app
```

`install-app` creates the `astronomy-store` namespace, deploys `astronomy-db`, `kafka`, `ad`, `product-catalog`,
`fraud-detection`, `checkout`, and `frontend`, waits for their rollouts, then deploys the `k6-load-generator` that
generates traffic. It takes the same `IMAGE_PREFIX` and `IMAGE_TAG` environment variables as `build-images`, to deploy
the images you built (defaulting to the values in `.image-env` after `./build-images --push`), plus `ROLLOUT_TIMEOUT`
(default `3m`), how long to wait for each rollout:

```sh
IMAGE_PREFIX=ghcr.io/example/astronomy-store IMAGE_TAG=v1.2.3 ./install-app
```

`DD_INSTALL_FLOW` selects the `checkout` image that matches the OpenTelemetry installation: `ddot` (default) deploys
the image instrumented with the DDOT SDK for Go, `upstream` its `-upstream-otel` variant:

```sh
DD_INSTALL_FLOW=upstream ./install-app
```

To browse the store, run `kubectl port-forward -n astronomy-store svc/frontend 8080:8080` and open
http://localhost:8080. To remove the app, run `./uninstall-app`.

## Demo goals

The `astronomy-store` is designed to showcase the value of the DDOT Suite:

* **Fully vendor-neutral OpenTelemetry instrumentation**: the services contain no Datadog-specific code.
* **Works with both upstream OpenTelemetry and Datadog's version of OpenTelemetry (DDOT)**: the same services can be
  instrumented with the upstream OTel SDKs or with the DDOT SDKs.
* **Datadog's version of OpenTelemetry adds Datadog-specific value on top of upstream OpenTelemetry**, demoed below
  (Database Monitoring, Data Streams Monitoring, Source Code Integration).

### OpenTelemetry instrumentation across programming languages

| Service | Language | Instrumentation |
|---|---|---|
| [`ad`](ad) | Java | OTel SDK injected by the OpenTelemetry Operator (`instrumentation.opentelemetry.io/inject-java`) |
| [`product-catalog`](product-catalog) | .NET | OTel SDK injected by the OpenTelemetry Operator (`instrumentation.opentelemetry.io/inject-dotnet`) |
| [`frontend`](frontend) | Node.js | OTel SDK injected by the OpenTelemetry Operator (`instrumentation.opentelemetry.io/inject-nodejs`) |
| [`fraud-detection`](fraud-detection) | Python | OTel SDK injected by the OpenTelemetry Operator (`instrumentation.opentelemetry.io/inject-python`) |
| [`checkout`](checkout) | Go | Compile-time instrumentation in the `Dockerfile`; the Operator only injects the SDK configuration (`instrumentation.opentelemetry.io/inject-sdk`) |

Go requires compile-time instrumentation, demoed at build time in the `checkout` service's Dockerfiles:

* [`checkout/Dockerfile.upstream-otel`](checkout/Dockerfile.upstream-otel) injects the upstream OpenTelemetry Go SDK
  with [otelc](https://opentelemetry.io/docs/zero-code/go/compile-time/). `build-images` publishes it with the
  `-upstream-otel` tag suffix.
* [`checkout/Dockerfile`](checkout/Dockerfile) injects the DDOT SDK for Go with
  [Orchestrion](https://github.com/datadog/orchestrion).

### DDOT value adds

* **Datadog Database Monitoring (DBM)**: the PostgreSQL database [`astronomy-db`](astronomy-db/kubernetes.yaml) is
  monitored by the Datadog Agent, configured with the `ad.datadoghq.com/astronomy-db.checks` pod annotation. The
  database is accessed by the `ad` service, whose queries are correlated with DBM through `DD_DBM_PROPAGATION_MODE`
  set in the `Instrumentation` CR.
* **Datadog Data Streams Monitoring (DSM)**: the Kafka broker [`kafka`](kafka/kubernetes.yaml) is monitored by the
  Datadog Agent, configured with the `ad.datadoghq.com/kafka.checks` pod annotation. Kafka is used by the `checkout`
  (producer) and `fraud-detection` (consumer) services, which report data streams through `DD_DATA_STREAMS_ENABLED`
  set in the `Instrumentation` CR. The same annotation configures the `kafka_consumer` check with
  `enable_kafka_console` for [Datadog Kafka Console](https://docs.datadoghq.com/integrations/kafka-consumer/)
  (requires Datadog Agent >= 7.84.0).
* **Datadog Source Code Integration**: each `Dockerfile` sets the `DD_GIT_REPOSITORY_URL` and `DD_GIT_COMMIT_SHA`
  env vars (see [Git/VCS metadata](#gitvcs-metadata)). Source Code Integration is typically used to demo the DDOT
  Full Host Profiler, Datadog Live Debugger, and Datadog Dynamic Instrumentation.
* ...

## Data Streams Monitoring pipeline

[`dsm-pipeline`](dsm-pipeline/README.md) is a Java producer, forwarder, and consumer for checking Datadog Data Streams
Monitoring end to end with OpenTelemetry Java auto-instrumentation:

```
dsm-producer -> dsm-orders -> dsm-forwarder -> dsm-orders-forwarded -> dsm-consumer
```

## Git/VCS metadata

Each service's `Dockerfile` accepts `VCS_REPOSITORY_URL_FULL`, `VCS_REF_HEAD_NAME`, `VCS_REF_TYPE`, and
`VCS_REF_HEAD_REVISION` build args (populated by `build-images` from the local git checkout) and bakes them into
the image as `DD_GIT_REPOSITORY_URL` and `DD_GIT_COMMIT_SHA` env vars, which Datadog tracers/agents use for
Source Code Integration (linking traces/errors back to the exact commit). `build-images` rewrites SSH remotes
(`git@github.com:org/repo.git`) to https URLs (`https://github.com/org/repo`), as Source Code Integration expects.

Each `Dockerfile` also sets [OCI image labels](https://specs.opencontainers.org/image-spec/annotations/), so an
image's origin can be read from the registry or with `docker inspect` without running it:

| Label | Value |
|---|---|
| `org.opencontainers.image.title` | `astronomy-store-<service>` |
| `org.opencontainers.image.description` | One-line description of the service |
| `org.opencontainers.image.source` | Repository https URL (`VCS_REPOSITORY_URL_FULL`) |
| `org.opencontainers.image.revision` | Full commit SHA (`VCS_REF_HEAD_REVISION`) |
| `org.opencontainers.image.version` | Short commit SHA (`IMAGE_VERSION`) |
| `org.opencontainers.image.created` | Commit date in UTC (`IMAGE_CREATED`), not the build time, so rebuilding the same commit produces the same labels |

Setting `title`, `version`, and `created` also overrides the labels inherited from base images (`eclipse-temurin`,
used by `ad`, otherwise labels the image `ubuntu` version `26.04`). These labels describe the image, not the running
workload: neither OpenTelemetry nor Datadog Source Code Integration reads them, which is why the `DD_GIT_*` env vars
are still needed.

In the `upstream` flow (upstream OpenTelemetry SDKs), the `ad`, `fraud-detection`, `frontend`, and
`product-catalog` images also report two OpenTelemetry [VCS semantic-convention resource attributes]
(https://opentelemetry.io/docs/specs/semconv/registry/entities/vcs/): `vcs.repository.url.full` and
`vcs.ref.head.revision`.

These can't be set with an image-level `OTEL_RESOURCE_ATTRIBUTES` env var. The OpenTelemetry Operator sets
`OTEL_RESOURCE_ATTRIBUTES` in the pod spec (with `k8s.*`, `service.*`, `deployment.environment.name`, etc.), and a
pod spec env var replaces an image `ENV` of the same name. Instead, each of these images bakes
`VCS_REPOSITORY_URL_FULL` and `VCS_REF_HEAD_REVISION` as env vars and starts through `otel-env.sh`, which runs
when the container starts, after the Operator's injection, appends the two `vcs.*` keys to the injected
`OTEL_RESOURCE_ATTRIBUTES`, then runs the container command:

- Keys already present in `OTEL_RESOURCE_ATTRIBUTES` (pod spec env, `Instrumentation` CR,
  `resource.opentelemetry.io/*` pod annotations) are not overridden.
- The script does nothing in the `ddot` flow (`DD_TRACE_OTEL_ENABLED=true`), where the Datadog SDKs read
  `DD_GIT_*` instead.
- A Deployment that sets `command:` replaces the image `ENTRYPOINT`, so it must start with
  `/usr/local/bin/otel-env.sh` to keep the `vcs.*` attributes. Setting only `args:` keeps it.
- `otel-env.sh` lives in `shared/`. Each image is built with its service directory as the build context, so
  the Dockerfiles copy the script from a `shared` named build context (`COPY --from=shared`), which
  `./build-images` passes with `--build-context shared=shared`. To build an image by hand, pass
  `--build-context shared=../shared` from its service directory.

`checkout` doesn't report `vcs.*`: its runtime image (`gcr.io/distroless/static-debian12`) has no shell to run
`otel-env.sh`.
