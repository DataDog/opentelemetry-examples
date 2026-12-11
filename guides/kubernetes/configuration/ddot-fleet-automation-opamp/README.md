# DDOT on Kubernetes with Fleet Automation over OpAMP

This example installs the [Datadog Distribution of OpenTelemetry (DDOT) Collector][ddot] as a DaemonSet with the
upstream [OpenTelemetry Collector Helm chart][collector-chart]. An [OpAMP Bridge][opamp-bridge] in standalone mode then
connects the DaemonSet to [Fleet Automation][fleet-automation], so that you change the DDOT configuration from Fleet
Automation.

<!-- TODO before the PR: say who can use OpAMP remote configuration in Fleet Automation (Preview, org setting). -->

## How it works

DDOT runs on every node and reads its configuration from the `ddot-config` ConfigMap. You create this ConfigMap once.
The chart mounts it and leaves it unchanged, because `values.yaml` sets `configMap.create` to `false` and
`configMap.existingName` to `ddot-config`.

The OpAMP Bridge runs as one extra pod and connects to Fleet Automation on behalf of the DaemonSet. When you deploy a
configuration from Fleet Automation, the Bridge writes it into the `relay` key of `ddot-config` and restarts the
DaemonSet, so that DDOT loads it. The Bridge reports to Fleet Automation whether the configuration applied, how many
DDOT pods are ready, and the configuration in the ConfigMap.

## Files

| File | Content |
| :--- | :------ |
| `values.yaml` | Chart values: DaemonSet mode, the DDOT image, the API key and site from a Secret, and the existing ConfigMap |
| `ddot-config.yaml` | The starting DDOT configuration, as the `ddot-config` ConfigMap |
| `generate/make-ddot-config.sh` | Writes `ddot-config.yaml` from the chart's default configuration and `generate/seed-values.yaml` |
| `bridge/rbac.yaml` | The Bridge's service account and permissions |
| `bridge/config.yaml` | The Bridge configuration: the Fleet Automation endpoint, the capabilities, and the DaemonSet it manages |
| `bridge/deployment.yaml` | The Bridge Deployment |

## Before you begin

You need a Kubernetes cluster, `kubectl`, `helm`, and a Datadog API key.

The example was tested with chart 0.184.3 and DDOT 7.86.0.

## Install

All the resources go in the `ddot` namespace. Run the commands from this folder.

1. Create the namespace, and store your API key and [Datadog site][dd-site] in a Secret:

   ```bash
   kubectl create namespace ddot
   kubectl -n ddot create secret generic datadog-secret --from-literal=api-key=<DD_API_KEY> --from-literal=site=<DD_SITE>
   ```

2. Create the starting DDOT configuration. Use `kubectl create`, because Fleet Automation owns this ConfigMap once the
   Bridge runs:

   ```bash
   kubectl -n ddot create -f ddot-config.yaml
   ```

3. In `values.yaml`, replace `my-cluster` in the `DD_HOSTNAME` entry of `extraEnvs` with your cluster name. Then
   install DDOT:

   ```bash
   helm install ddot opentelemetry-collector --repo https://open-telemetry.github.io/opentelemetry-helm-charts \
     --version 0.184.3 -n ddot -f values.yaml
   ```

4. Install the OpAMP Bridge:

   ```bash
   kubectl apply -f bridge/
   ```

   `bridge/rbac.yaml` lets the Bridge update ConfigMaps and restart workloads in the `ddot` namespace. It also lets the
   Bridge read the `kube-system` namespace, whose UID identifies the cluster in the Collector ID.

5. Check that a DDOT pod runs on each node and that the Bridge pod runs:

   ```bash
   kubectl -n ddot get pods
   ```

   The `ddot-opentelemetry-collector-agent` DaemonSet then appears in Fleet Automation.

   <!-- TODO before the PR: check how Fleet Automation names the Collector. -->

## Change the configuration

Change the DDOT configuration from Fleet Automation only:

- Keep `ddot-config.yaml` out of `kubectl apply` and `kubectl replace` after the installation. Either command replaces
  the configuration from Fleet Automation without an error, and Fleet Automation doesn't detect the change.
- Exclude the `ddot-config` ConfigMap from GitOps tools such as Argo CD or Flux, for the same reason.
- Keep `configMap.existingName` in `values.yaml`. Without it, DDOT stops reading the ConfigMap that the Bridge writes.

`helm upgrade` with `values.yaml`, for example to change the DDOT image, keeps the configuration from Fleet Automation.

The Bridge reports a configuration as applied before the DDOT pods restart. To confirm a deployment, also check that
all the DDOT pods are ready.

If you change `bridge/config.yaml`, keep what Fleet Automation needs:

- one ConfigMap key for the DDOT DaemonSet, under `standalone.agents`;
- the capabilities `AcceptsRemoteConfig`, `ReportsRemoteConfig`, `ReportsEffectiveConfig`, and `ReportsHealth`;
- `heartbeatInterval`, because Fleet Automation sends a configuration only when the Bridge checks in.

## Limitations

- OpAMP isn't supported on the US1-FED and US2-FED [Datadog sites][dd-site], so this example doesn't work there. See
  [OpAMP Extension][opamp-extension].
- Fleet Automation supports the OpAMP Bridge in standalone mode only. This example doesn't cover DDOT that the
  OpenTelemetry Operator manages, such as the [OpenTelemetry Kube Stack installer](../opentelemetry-kube-stack/ddot/):
  the Operator restores its own ConfigMap right after the Bridge changes it.
- A deployment from Fleet Automation replaces the whole `relay` key, so the ConfigMap holds the full DDOT
  configuration. The chart's `config` value and the configuration part of its presets have no effect.
- The Bridge creates no ConfigMaps or workloads, and reads the workloads it manages at startup. To add a Collector, edit
  `standalone.agents` in `bridge/config.yaml`, run `kubectl apply -f bridge/`, and restart the Bridge with
  `kubectl -n ddot rollout restart deploy/opamp-bridge`.
- In standalone mode, DDOT also connects to Fleet Automation itself, so each DDOT pod appears as a separate entry next
  to the Bridge. These entries don't accept configurations. Their health doesn't show export errors yet, see
  [open-telemetry/opentelemetry-collector#9957][otelcol-9957].
- The chart lists the attributes of `service.telemetry.resource` as `name` and `value` pairs. Fleet Automation adds its
  own attribute as a key next to them, which the Collector rejects, so `generate/make-ddot-config.sh` writes all the
  attributes as keys. Remove this conversion from the script when OTAGENT-1521 is deployed.
- OpAMP Bridge v0.165.0 and earlier report the configuration with the content type `yaml`, which Fleet Automation
  doesn't store, so Fleet Automation doesn't show the DDOT configuration.
  [open-telemetry/opentelemetry-operator#6034][operator-6034] fixes this after v0.165.0.
- Keep the Bridge version pinned in `bridge/deployment.yaml`: a Bridge upgrade can change the Collector ID in Fleet
  Automation.

## Regenerate the starting configuration

`generate/make-ddot-config.sh` renders the chart's ConfigMap with `values.yaml` and `generate/seed-values.yaml`, and
writes it to `ddot-config.yaml`. Run it before step 2 of the installation, for example after you change
`CHART_VERSION` in the script.

## Stop using Fleet Automation

```bash
kubectl delete -f bridge/
```

The `ddot-config` ConfigMap keeps the last configuration from Fleet Automation, and you manage it again yourself.

[ddot]: https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/
[collector-chart]: https://github.com/open-telemetry/opentelemetry-helm-charts/tree/main/charts/opentelemetry-collector
[opamp-bridge]: https://github.com/open-telemetry/opentelemetry-operator/tree/main/cmd/operator-opamp-bridge
[fleet-automation]: https://docs.datadoghq.com/agent/fleet_automation/
[dd-site]: https://docs.datadoghq.com/getting_started/site/
[opamp-extension]: https://docs.datadoghq.com/opentelemetry/integrations/opamp_extension/
[otelcol-9957]: https://github.com/open-telemetry/opentelemetry-collector/issues/9957
[operator-6034]: https://github.com/open-telemetry/opentelemetry-operator/pull/6034
