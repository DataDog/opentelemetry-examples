# Install or adapt OpenTelemetry for Datadog with a coding agent

Use this guide, alone or with a coding agent, to install OpenTelemetry for Datadog or to adapt existing application
instrumentation and Kubernetes telemetry infrastructure to it, with DDOT components where they're available, as Datadog
recommends, and upstream OpenTelemetry components elsewhere. It supports applications with no instrumentation, upstream
OpenTelemetry, existing Datadog instrumentation, or a mixture of these. It adapts the components already installed,
and adds the missing ones, without reinstalling them with the [`install` script][install]. See
[When to use this guide](#when-to-use-this-guide).

The guide also supports upstream OpenTelemetry components. Datadog recommends DDOT, and each DDOT component works
with the upstream equivalents of the others: choose DDOT or upstream for the OpenTelemetry Collector and for the SDK of
each workload, in
[Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component).
Every rule applies to the DDOT components unless its `Target` line says otherwise. That section lists the rules that
each upstream choice skips or replaces.

The public Datadog tracing documentation owns language-specific SDK installation and activation. This guide owns the
migration decisions that span those SDKs: inventory the existing setup, choose one instrumentation path, move compatible
configuration into environment variables, preserve intentional features, and verify each signal. The Kubernetes rules
then adapt the OpenTelemetry Collector, OpenTelemetry Operator, and Datadog Agent. The application workflow applies
to every deployment. Apply the remaining rules only when the corresponding Kubernetes component is present.

Each Kubernetes requirement is a rule with an ID, what to check, how to fix it, and how it can conflict with an existing
setup. [`values.yaml`][values] and [`datadog-agent.yaml`][dd-agent-yaml] are the executable reference for this
repository's Kubernetes architecture. They do not replace intentional choices in another valid architecture.

Contents:

- [When to use this guide](#when-to-use-this-guide)
- [Instructions for coding agents](#instructions-for-coding-agents)
- [Adapt applications](#adapt-applications)
- [Target architecture](#target-architecture)
- [OpenTelemetry Collector rules](#opentelemetry-collector-rules)
- [OpenTelemetry Operator and `Instrumentation` rules](#opentelemetry-operator-and-instrumentation-rules)
- [DDOT SDK environment rules](#ddot-sdk-environment-rules)
- [Datadog Agent and Datadog Operator rules](#datadog-agent-and-datadog-operator-rules)
- [Known gaps](#known-gaps)
- [Verify and report](#verify-and-report)

## When to use this guide

Choose the path from what already runs in the environment:

| Starting point | Path |
|---|---|
| A Kubernetes cluster with neither an OpenTelemetry Collector nor a Datadog Agent | Install the DDOT components, following [Install on a Kubernetes cluster without DDOT components](#install-on-a-kubernetes-cluster-without-ddot-components). Then apply [Adapt applications](#adapt-applications) to each application. |
| A Kubernetes cluster with a Datadog Agent, an OpenTelemetry Collector, or the OpenTelemetry Operator | Follow this guide. It adapts the installed components. When the Kubernetes cluster has no OpenTelemetry Collector to receive OTLP, [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) chooses where to add one. |
| Applications with no instrumentation, on either kind of Kubernetes cluster | Apply [Adapt applications](#adapt-applications): it installs and activates one DDOT SDK in each application. |
| Docker, Docker Compose, Amazon ECS, another container environment outside Kubernetes, or a Linux, Windows, or macOS host | Apply [Adapt applications](#adapt-applications), and choose and configure the OpenTelemetry Collector with [Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes), which lists the rules that apply. |

### Choose DDOT or upstream OpenTelemetry for each component

Datadog recommends DDOT: the DDOT Collector is in Public Preview, and DDOT SDKs are in Preview
([DDOT Collector][dd-ddot-collector], [DDOT SDKs][dd-ddot-sdks]). Each DDOT component replaces its upstream
equivalent, and works with the upstream equivalents of the others: DDOT SDKs work with an upstream OpenTelemetry
Collector, and upstream OpenTelemetry SDKs work with the DDOT Collector. Choose each component separately,
before you apply its rules, and record each choice in the report (step 8 of
[Instructions for coding agents](#instructions-for-coding-agents)):

| Component | Recommended | Upstream alternative | Rules |
|---|---|---|---|
| OpenTelemetry Collector | DDOT Collector | An upstream OpenTelemetry Collector of the user's choice. The reference configuration uses OpenTelemetry Collector Contrib (`otel/opentelemetry-collector-contrib`). The user can also build their own with the [OpenTelemetry Collector Builder (OCB)][otel-ocb], with the components of the configuration, such as the `otlp_http` exporter and the `span_metrics` connector of [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) | [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) |
| SDK of each workload | DDOT SDK | Upstream OpenTelemetry SDK, injected with the OpenTelemetry Operator's images or installed in the image. Suggest a Datadog Agent next to it, as the Datadog Agent row says | DDOT: [S-01](#s-01-enable-the-ddot-sdks), [O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource). Upstream: [S-14](#s-14-configure-the-upstream-opentelemetry-sdks), [O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource), [O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go) |
| Export to Datadog | Follows the OpenTelemetry Collector. With the DDOT Collector: the Datadog exporter and the Datadog connector | With an upstream OpenTelemetry Collector: the OTLP HTTP exporter to Datadog's OTLP intake and the `span_metrics` connector | DDOT Collector: [C-01](#c-01-export-to-datadog-with-the-datadog-exporter), [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling). Upstream OpenTelemetry Collector: [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter), [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) |
| Datadog Agent | Deployed next to the OpenTelemetry setup, whatever the other choices. It's needed when a workload runs a DDOT SDK feature that uses it or a Datadog SDK, or when the user needs the Kubernetes events or a Datadog Agent feature, such as Universal Service Monitoring | None, when the user or a policy excludes it | [S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent), [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors) to A-06 |

One Kubernetes cluster can mix the choices. Typically, the workloads run DDOT SDKs in the languages that have one, such
as Java, .NET, Node.js, and Python, and upstream OpenTelemetry SDKs in the languages that don't, such as PHP or Rust,
all with the DDOT Collector. In a language that has both, such as Python, point the workloads that need the other SDK at
a second `Instrumentation` custom resource
([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)). Install the upstream
OpenTelemetry SDK in the image for the languages that the OpenTelemetry Operator doesn't inject, such as PHP and Rust
([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)).

The export follows the OpenTelemetry Collector, whatever the SDKs. Each exporter goes with its own connector, which
computes the APM RED metrics: the request rate, error rate, and duration of each service and operation. The Datadog
documentation calls them [trace metrics][dd-trace-metrics], and their names start with `trace.`. Use the Datadog
connector only with the Datadog exporter, and the `span_metrics` connector only with the OTLP HTTP exporter. The other
pairings produce no APM RED metrics
([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)). Change an exporter and its
connector together.

**Reference configurations.** The [`install` script][install] installs one of two combinations. Adapt the result
afterward, component by component:

| | `DD_INSTALL_FLOW=ddot` | `DD_INSTALL_FLOW=upstream` |
|---|---|---|
| Values | `ddot/values.yaml` and `ddot/datadog-agent.yaml` | `upstream/values.yaml` |
| OpenTelemetry Collector | DDOT Collector | Upstream OpenTelemetry Collector Contrib |
| SDKs | DDOT SDKs | Upstream OpenTelemetry SDKs |
| Export to Datadog | Datadog exporter and Datadog connector | OTLP HTTP exporter and `span_metrics` connector |
| Datadog Agent | Installed, unless `DD_AGENT_ENABLED=false` | Not installed by the `install` script, which fails when `DD_AGENT_ENABLED=true` is set. Recommended: install one afterward, with the Datadog Operator and `ddot/datadog-agent.yaml` ([Install on a Kubernetes cluster without DDOT components](#install-on-a-kubernetes-cluster-without-ddot-components)) |

For upstream OpenTelemetry SDKs with the DDOT Collector, start from `DD_INSTALL_FLOW=ddot`, and point the workloads that
run upstream OpenTelemetry SDKs at a second `Instrumentation` with the images of
[O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource). Keep the Datadog Agent
that `DD_INSTALL_FLOW=ddot` installs, even when no workload needs it, as recommended in "Datadog Agent when no workload
needs it" below. Set `DD_AGENT_ENABLED=false` only when the user or a policy excludes it. For DDOT SDKs with an upstream OpenTelemetry Collector, start from
`DD_INSTALL_FLOW=ddot` too, then set the image of the upstream OpenTelemetry Collector
([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)) and replace the export with
[C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and
[C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling).

**How to choose:**

- Recommend the DDOT component for each choice, and give its status, as above. DDOT SDKs keep the Datadog features
  listed below available without a later migration. Moving between the DDOT Collector and an upstream OpenTelemetry
  Collector changes the image and replaces the export: the Datadog exporter and the Datadog connector with the DDOT
  Collector, [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and
  [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) with an upstream
  OpenTelemetry Collector ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)).
- Choose the upstream component when the user asks for it, or when an upstream-only policy of the user covers it. A
  policy can cover the SDKs only, the OpenTelemetry Collector only, or both: choose upstream only for the components
  that it covers, and recommend DDOT for the others. Before you choose an upstream SDK because of a policy, tell the
  user which Datadog features the workloads lose (the list below), so that they can confirm the policy for the SDKs
  or ask for an exception.
- When the user's request doesn't say DDOT or upstream for a component, for example "install OpenTelemetry", ask
  before choosing, once, after the inventory: DDOT, which Datadog recommends, or upstream OpenTelemetry, for the
  OpenTelemetry Collector and for the SDKs. Skip the components that an upstream-only policy covers or that have no
  DDOT version, such as the SDK of a PHP workload. In the question:
  - Say that Datadog recommends DDOT, and give the status of each DDOT component, as above.
  - Present what DDOT adds over upstream OpenTelemetry: for the SDKs, the Datadog features of the list below, each
    with its need for a Datadog Agent; for the OpenTelemetry Collector, the export with the Datadog exporter and the
    Datadog connector, instead of the export over OTLP and its gaps (the differences below).
  - Say that each choice can change later, one workload at a time.

  Don't choose for the user. When the user is unsure, help them choose with the questions below. When the existing
  setup already runs upstream components, say so in the question: keeping them is the smallest change.
- When the user or a policy chooses upstream for a component, follow the choice: don't recommend or present the DDOT
  component for it again. Keep recommending DDOT for the other components.
- Don't change the choice of a running component without the user's approval. When you move workloads from the
  Datadog SDKs or the DDOT SDKs to the upstream OpenTelemetry SDKs, apply
  [S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks).

**When the user is unsure.** Inspect the existing setup first
([Inspect the existing setup](#1-inspect-the-existing-setup)), then ask the user these questions, and show each
answer's consequence. Answer the questions that the repository and the cluster already answer, and say so:

| Question | When the answer is yes |
|---|---|
| Is the Datadog site `app.ddog-gov.com` or `us2.ddog-gov.com`? | DDOT Collector, with the Datadog exporter and the Datadog connector ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter), [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)). Datadog's OTLP intake isn't available on these sites ([Datadog OpenTelemetry Collector setup][dd-collector-setup]), so [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) don't apply. With an upstream OpenTelemetry Collector, use the Datadog exporter and the Datadog connector of OpenTelemetry Collector Contrib, or include them in a custom build |
| Do you have an upstream-only policy, which allows only the versions of the OpenTelemetry components that the OpenTelemetry project produces, and excludes the versions that vendors produce, such as DDOT? | Ask which components the policy covers: the SDKs, the OpenTelemetry Collector, or both. Choose upstream only for the components that it covers, and recommend DDOT for the others: DDOT SDKs with an upstream OpenTelemetry Collector, or upstream OpenTelemetry SDKs with the DDOT Collector. For the OpenTelemetry Collector: an upstream OpenTelemetry Collector, such as OpenTelemetry Collector Contrib, exporting with [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling). For the SDKs: upstream OpenTelemetry SDKs, after telling the user which Datadog features the workloads lose (the list below) |
| Does a policy exclude the vendor components outside OpenTelemetry, such as the Datadog Agent and the Datadog Operator? | DDOT Collector and DDOT SDKs, without a Datadog Agent. The DDOT SDK features that use Remote Configuration, the Continuous Profiler, and Data Streams Monitoring stop. App and API Protection, Code Security IAST, and SQL query-level Database Monitoring correlation keep working, because their data travels in the traces ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)) |
| Does a workload use, or plan to use, a Datadog feature of the list below, such as the Continuous Profiler, App and API Protection, Database Monitoring correlation, or Live Debugger? | DDOT SDK for that workload. Upstream OpenTelemetry SDKs don't provide these features. Some of them also need a Datadog Agent ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)) |
| Do you need the Kubernetes events in Datadog Event Management? | A Datadog Agent, whatever the SDKs. Only the Datadog Agent sends them (OTEL-3509, [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)) |
| Do workloads run a language that has no DDOT SDK, such as PHP, Ruby, or Rust? | Mix the SDKs: DDOT SDKs for the languages that have one, Java, .NET, Node.js, Python, and Go ([DDOT SDKs][dd-ddot-sdks]), and the upstream OpenTelemetry SDK for the others, such as [PHP](https://opentelemetry.io/docs/zero-code/php/), [Ruby](https://opentelemetry.io/docs/languages/ruby/), or [Rust](https://opentelemetry.io/docs/languages/rust/). The OpenTelemetry Operator injects no upstream OpenTelemetry SDK for these languages: install it in the image ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks), [S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)). A workload that keeps a Datadog SDK instead, for example because its code or image can't change now, or nginx with the Datadog module, needs a Datadog Agent. The answer doesn't decide the SDK of the other workloads |
| Do workloads already run upstream OpenTelemetry SDKs, configured in code? | Recommend the DDOT SDK. Keeping the upstream OpenTelemetry SDK is the smallest change, and it works with the DDOT Collector and the Datadog exporter: point it at the `daemon` OpenTelemetry Collector ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)). Let the user choose for each workload |

Also tell the user these differences, which no question above covers:

- **Maturity:** the DDOT Collector is in Public Preview, and DDOT SDKs are in Preview. Switching between the DDOT
  Collector and an upstream OpenTelemetry Collector changes the image and replaces the export with
  [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and
  [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling), or back
  ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)).
- **Footprint:** the Datadog Agent is optional, and recommended. With it, the reference DDOT installation adds the
  Datadog Operator, the Datadog Agent DaemonSet, and the Datadog Cluster Agent to the OpenTelemetry Operator and the
  OpenTelemetry Collectors ([Changes to the Kubernetes cluster](INSTALL.md#changes-to-the-kubernetes-cluster) in
  `INSTALL.md`).
- **Changing later:** each choice can change later, one workload at a time. DDOT SDKs and upstream OpenTelemetry SDKs
  read the standard `OTEL_*` variables, and the application code stays on the OpenTelemetry API. Moving a workload
  from a DDOT SDK to an upstream OpenTelemetry SDK switches the images of its `Instrumentation` and removes the
  `DD_*` variables
  ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)).

When one answer points to DDOT and another to upstream for the same component, show the conflict and let the user
decide. When the answers point to neither, recommend DDOT for each component, and say why: DDOT SDKs keep the Datadog
features available without a later migration. Record the questions, the answers, and the choice for each component
in the report.

**What the upstream OpenTelemetry SDKs don't provide.** Datadog's
[feature compatibility table][dd-otel-compatibility-upstream], for upstream OpenTelemetry SDKs with an upstream
OpenTelemetry Collector, marks these features as supported: distributed tracing, RED metrics (named "Trace Metrics"
in the table), runtime metrics, correlated traces, metrics, and logs, span links, the infrastructure host list,
Kubernetes monitoring, Cloud SIEM, and source code integration. It doesn't mark the following features as supported, so tell the user that the workloads
on upstream OpenTelemetry SDKs don't get them. With DDOT SDKs, each one works without a Datadog Agent or needs one
([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), as marked:

- Database Monitoring (DBM) correlation, at the SQL query level: works without a Datadog Agent, because its data
  travels in the traces.
- Data Streams Monitoring (DSM): needs a Datadog Agent.
- Continuous Profiler: needs a Datadog Agent.
- App and API Protection: detection with the rules built into the DDOT SDK works without a Datadog Agent. Blocking
  works without one only with a ruleset file that the user maintains (`DD_APPSEC_RULES`). Rule updates, the IP and
  user blocking lists, and turning it on from Datadog need Remote Configuration, which needs a Datadog Agent. Source:
  [`AppSecConfigServiceImpl.java`][dd-trace-java-appsec-config] in the DDOT SDK for Java, which stops subscribing to
  the Remote Configuration products of App and API Protection when `DD_APPSEC_RULES` is set. Only the DDOT SDK for
  Java was checked: for the other languages, report blocking without a Datadog Agent as `untested`.
- Code Security: IAST works without a Datadog Agent. Runtime SCA works without one only with `DD_API_KEY` set in each
  workload: the DDOT SDK then sends the dependency inventory to Datadog's telemetry intake directly. Source:
  [`TelemetryRouter.java`][dd-trace-java-telemetry-router] in the DDOT SDK for Java, which falls back to the telemetry
  intake when no Datadog Agent answers and an API key is set. Only the DDOT SDK for Java was checked: for the other
  languages, report Runtime SCA without a Datadog Agent as `untested`.
- Live Debugger and Dynamic Instrumentation: need a Datadog Agent, for Remote Configuration.
- Feature Flags: needs a Datadog Agent, for Remote Configuration. Not verified yet.
- Remote Configuration of head sampling: needs a Datadog Agent.

The table also marks Remote Configuration of the OpenTelemetry Collector as unsupported. It's a feature of the
OpenTelemetry Collector, which doesn't depend on the SDKs or on a Datadog Agent: see Fleet Automation in
[C-07](#c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension).

The table also leaves out Universal Service Monitoring (USM), Live Containers, Live Processes, and Cloud Network
Monitoring. The Datadog Agent collects them, whatever the SDKs: they need a Datadog Agent, and no DDOT SDK.

Datadog's OTLP intake isn't available on the `app.ddog-gov.com` and `us2.ddog-gov.com` sites
([Datadog OpenTelemetry Collector setup][dd-collector-setup]). On these sites, export with the Datadog exporter and
the Datadog connector, also from an upstream OpenTelemetry Collector. When a policy excludes them on these
sites, report the export as `blocked`, and ask the user how to proceed.

**Datadog Agent when no workload needs it.** The Datadog Agent serves the workloads that run a DDOT SDK or a Datadog
SDK. When the user chooses upstream OpenTelemetry SDKs for every workload, or uses no DDOT SDK feature that needs it, no
workload needs it. Recommend a Datadog Agent next to the OpenTelemetry instrumentation anyway, also when the user
chooses the upstream OpenTelemetry SDKs, with the features that the
OpenTelemetry Collectors already collect turned off
([A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)): the user can then turn on the Datadog
features that need it without a new installation, such as the many infrastructure monitoring integrations of the Datadog
Agent ([Datadog integrations][dd-integrations]), Universal Service Monitoring, Cloud Network Monitoring, the Kubernetes
events, or a DDOT SDK feature in a workload. Keep an existing Datadog Agent, and install one when there's none, as
[`datadog-agent.yaml`][dd-agent-yaml] does: the `DD_INSTALL_FLOW=upstream` reference configuration installs none, so
add one with the Datadog Operator steps of
[Install on a Kubernetes cluster without DDOT components](#install-on-a-kubernetes-cluster-without-ddot-components).

Make this recommendation without pressure. An upstream-only policy that covers the OpenTelemetry Collector likely
excludes the Datadog Agent too: ask whether it does before recommending it, and don't recommend it when it does.
Otherwise, recommend it once, with its reason, and let the user decide. Say that the traces, metrics, and logs flow
without it, and that turning on some Datadog Agent features adds to the Datadog bill. When the user declines, don't repeat the recommendation, and don't make it a condition of the other steps:
the setup without a Datadog Agent is fully supported.

When the user or a policy excludes the Datadog Agent, an existing one stays only as a bridge, while workloads still
depend on it during the migration:

- a workload that keeps a Datadog SDK, which sends its traces only to a Datadog Agent, such as a Ruby or nginx
  workload that the OpenTelemetry Operator can't instrument
  ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks));
- the pod logs and the Kubernetes and host metrics, until the OpenTelemetry Collectors collect them (the
  "Level 1 for APM only" conflict of [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)).

The SDK features listed above need a DDOT SDK in the workloads that use them, with a Datadog Agent for some of them. The
Kubernetes events (OTEL-3509) and the Datadog Agent's own features, such as Universal Service Monitoring, Live
Processes, and Cloud Network Monitoring, need a Datadog Agent, whatever the SDKs. When the user still wants the Datadog
Agent removed, plan its removal as the last step of the migration: migrate or report as `blocked` each workload that
keeps a Datadog SDK, move the logs and the infrastructure metrics with
[A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors), then prepare the removal of the Datadog
Agent and the Datadog Operator, and report it as `blocked` for the user or the owner of the Kubernetes cluster, who runs
it. A coding agent never removes an existing operator or its custom resource definitions
([Troubleshooting](INSTALL.md#troubleshooting) in `INSTALL.md`). Until then, report the Datadog Agent as `blocked` by
the workloads that still need it. Prepare the removal this way:

- **Replace the Datadog Agent checks first.** For each `ad.datadoghq.com/<container>.checks` annotation, and each
  check of the `DatadogAgent` or the `datadog` Helm chart values, such as `postgres`, `redisdb`, or `nginx`, add an
  OpenTelemetry Collector receiver ([C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node)),
  and check its metrics in Datadog. Then remove the annotation. Its metrics have other names: list the monitors and
  dashboards that use the metrics of the check. Mirror the `source` of an `ad.datadoghq.com/<container>.logs`
  annotation with `datadog.log.source` ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)).
- **The removal itself:** with the Datadog Operator, delete the `DatadogAgent` custom resource. The Datadog Operator
  then removes the Datadog Agent DaemonSet and the Datadog Cluster Agent. Remove the Datadog Operator and its custom
  resource definitions as a separate step, once no `DatadogAgent` is left. With the `datadog` Helm chart, uninstall
  its Helm release. A Storedog dry run on 2026-12-21 deleted the `DatadogAgent` custom resource on the user's
  request, and kept the Datadog Operator: the traces, the APM RED metrics, the logs, and the middleware metrics kept
  flowing through the OpenTelemetry Collectors.

**Rules for the upstream choices.** Apply each row to the components that the user chose upstream, and the other
rules to the DDOT components:

| Section or rule | Applies to | Upstream choice |
|---|---|---|
| [Instructions for coding agents](#instructions-for-coding-agents) | Every choice | Use the `dd-apm` skill when the user chooses DDOT for every component: it applies DDOT to every component. For any other choice, a mix or upstream for every component, use the prompt of this section, and give it the upstream choices. |
| [Install on a Kubernetes cluster without DDOT components](#install-on-a-kubernetes-cluster-without-ddot-components) | The OpenTelemetry Collector and the export | `DD_INSTALL_FLOW=upstream` installs cert-manager when it's missing, the OpenTelemetry Operator, and the upstream OpenTelemetry Collector Contrib with the export over OTLP. It adds no Datadog Operator and no Datadog Agent: the `install` script fails when `DD_AGENT_ENABLED=true` is set with `DD_INSTALL_FLOW=upstream`. For the other combinations, start from `DD_INSTALL_FLOW=ddot` (Reference configurations, above). |
| [Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes) | Workloads on upstream OpenTelemetry SDKs, and the export over OTLP | Skip. That section configures the DDOT SDKs and the Datadog exporter. This guide's upstream OpenTelemetry SDK and OTLP export rules cover Kubernetes only. Outside Kubernetes, tell the user, and ask how to proceed. When the user already asked for the upstream SDKs there, or a skill that covers this setup loads this guide, such as `dd-instrument-otel`, proceed with [S-14](#s-14-configure-the-upstream-opentelemetry-sdks). Otherwise, report these choices as `blocked`. OTEL-3548 tracks the upstream rules for Docker Compose ([Known gaps](#known-gaps)). |
| [Adapt applications](#adapt-applications) | Workloads on upstream OpenTelemetry SDKs | Apply, with the upstream actions of [Inspect the existing setup](#1-inspect-the-existing-setup). [S-14](#s-14-configure-the-upstream-opentelemetry-sdks) replaces the DDOT SDK documentation and minimum versions of [Install or reuse one SDK](#2-install-or-reuse-one-sdk). |
| [Containers outside Kubernetes](#containers-outside-kubernetes) | Workloads on upstream OpenTelemetry SDKs, and the export over OTLP | Skip, as [Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes): it configures the DDOT SDKs in Docker Compose. When the user chooses to proceed, still apply its log collection: the `resource.opentelemetry.io/datadog.log.source` label of each service and the JSON logs. They depend on neither the SDK nor the OpenTelemetry Collector distribution, and without the label, every container log gets `source:otlp_log_ingestion`. Observed in a Docker Compose dry run with upstream components on 2026-12-22 ([cyrille-leclerc/retail-store-sample-app#9](https://github.com/cyrille-leclerc/retail-store-sample-app/pull/9)). |
| [Target architecture](#target-architecture) | The `DD_INSTALL_FLOW=upstream` reference configuration | Apply its upstream paragraph. |
| [Chart version](#chart-version), C-04, C-06, C-08 to C-13, C-17 | Every choice | Apply. |
| C-03 | Every choice | Apply, including the `resource.opentelemetry.io/datadog.log.source` annotation of each pod template, and the `resource.opentelemetry.io/service.name` and `resource.opentelemetry.io/datadog.log.source` annotations of the middleware pods. The `k8s_attributes` processor of `upstream/values.yaml` reads them as `values.yaml` does (`otel_annotations: true`, from the chart's `kubernetesAttributes` preset). Without them, every pod log gets `source:otlp_log_ingestion`, and the middleware logs show under the service of their application. A dry run with upstream components on 2026-12-22 skipped them in its first pass ([cyrille-leclerc/retail-store-sample-app#8](https://github.com/cyrille-leclerc/retail-store-sample-app/pull/8)). |
| C-01, C-02 | An upstream OpenTelemetry Collector | Skip. [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) replace them, except on the `ddog-gov.com` sites. |
| C-07 | Every choice | Apply. The `datadog` extension is a component of OpenTelemetry Collector Contrib, and `upstream/values.yaml` keeps it. Include it in a custom build. |
| C-14 | An upstream OpenTelemetry Collector | Apply level 1, with the image of the upstream OpenTelemetry Collector: OpenTelemetry Collector Contrib, as in `opentelemetry-operator.manager.collectorImage` of `upstream/values.yaml`, or the user's own build. Skip the fix that moves to the DDOT Collector. Levels 2 and 3 run in a Datadog Agent. When the Kubernetes cluster already runs a Datadog Agent that no workload needs, start with the "Level 1 for APM only" conflict of C-14, which is the recommended option: the OpenTelemetry Collectors receive the OTLP of the migrated workloads, and the Datadog Agent keeps collecting the pod logs and the Kubernetes and host metrics. Then move the logs and the infrastructure metrics with A-01, as separate steps. Keep the Datadog Agent, recommended, unless the user or a policy excludes it ([Datadog Agent when no workload needs it](#choose-ddot-or-upstream-opentelemetry-for-each-component)). |
| O-01, O-02 | Workloads on upstream OpenTelemetry SDKs | Skip. [O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource) replaces them. |
| O-03 | Workloads on upstream OpenTelemetry SDKs | Apply the musl annotation. Skip the DDOT SDK image version. |
| O-04, O-05 | Every choice | Apply. |
| O-06 | Go workloads on the upstream OpenTelemetry SDK | Skip. [O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go) replaces it. |
| S-01, S-02, S-06, S-07, S-09, S-12 | Workloads on upstream OpenTelemetry SDKs | Skip. [S-14](#s-14-configure-the-upstream-opentelemetry-sdks) covers the upstream OpenTelemetry SDKs. |
| S-03, S-04, S-05, S-08 | Every choice | Apply, without the `DD_*` variables in the workloads on upstream OpenTelemetry SDKs. |
| S-10 | Every choice | Apply its requirements. [S-14](#s-14-configure-the-upstream-opentelemetry-sdks) lists the logs that each upstream OpenTelemetry SDK exports. |
| S-11 | Workloads on upstream OpenTelemetry SDKs | Skip. Keep the `tags.datadoghq.com/*` labels while a Datadog Agent collects the workload's logs or metrics ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)). |
| S-13 | Workloads on upstream OpenTelemetry SDKs | Skip. [S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks) migrates in the other direction. |
| S-16, S-17 | Every choice | Apply S-16 to the workloads that export straight to Datadog, on Kubernetes and outside it, and S-17 whenever you check an export. |
| S-18 to S-22 | Every choice | Apply the rule of the workload's language when the OpenTelemetry Operator doesn't instrument it, with the SDK that the user chose. |
| A-01 | An upstream OpenTelemetry Collector, with a Datadog Agent that workloads need | Keep `orchestratorExplorer` in the Datadog Agent: its equivalent in the OpenTelemetry Collectors needs the Datadog exporter. Apply the rest of A-01. |
| A-01 to A-06 | A Datadog Agent that no workload needs | Apply: the Datadog Agent stays, recommended, with the features that the OpenTelemetry Collectors already collect turned off ([Datadog Agent when no workload needs it](#choose-ddot-or-upstream-opentelemetry-for-each-component)). In A-01, `orchestratorExplorer` and `eventCollection` have no equivalent with the export over OTLP: the equivalent of `orchestratorExplorer` needs the Datadog exporter. Keep them. When the user or a policy excludes the Datadog Agent, tell the user that the Orchestrator Explorer and the Kubernetes events stop when it goes. |
| [Known gaps](#known-gaps), [Verify and report](#verify-and-report) | Every choice | Apply, with the upstream entries for the upstream choices. |

## Instructions for coding agents

Run the coding agent from the repository that owns the applications and deployment configuration.

A coding agent that supports Agent Skills, such as Claude Code, Codex, or Cursor, can use the `dd-apm` skill of
[datadog-labs/agent-skills](https://github.com/datadog-labs/agent-skills) instead. Its OpenTelemetry on Kubernetes
sub-skills apply this guide at a pinned revision, with DDOT for every component, and keep the OpenTelemetry
instrumentation that the applications already have. They stop for approval at the same points as the prompt below.
When the user chooses upstream for any component, use the prompt below instead of the skill. To install the skill:

```sh
npx skills add https://github.com/datadog-labs/agent-skills --skill dd-apm --full-depth -y
```

Statuses to give when recommending DDOT components: the [DDOT SDKs][dd-ddot-sdks] are in Preview, the
[DDOT Collector][dd-ddot-collector], which runs without the Datadog Agent, is in Public Preview, the
[Agent's Collector][dd-agents-collector] (the DDOT Collector bundled in the Datadog Agent) is generally available, and
the [DDOT Full-Host Profiler][dd-full-host-profiler], which [`INSTALL.md`](INSTALL.md) can install, is in Limited
Availability. Update this paragraph when a status changes.

Without the skill, give the coding agent this prompt:

> [!TIP]
> ```text
> Install OpenTelemetry for Datadog, or adapt this repository's applications and telemetry configuration to it,
> following
> https://raw.githubusercontent.com/DataDog/opentelemetry-examples/main/guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/ADAPT-EXISTING-CONFIG.md
> The guide is long: read "Instructions for coding agents" first, then only the sections and rules that apply.
> Work in phases, and stop for my approval after each one:
> 1. Inventory, read-only: the existing instrumentation, OpenTelemetry Collectors, Datadog Agent, and
>    OpenTelemetry Operator, who owns each, the service, env, and version that each workload reports today,
>    and any policy that limits the versions of these components, such as an upstream-only policy, and which
>    components it covers.
> 2. Choose and audit, read-only. For the OpenTelemetry Collector and the SDKs that I haven't chosen yet, ask me
>    whether to use DDOT, which Datadog recommends, or upstream OpenTelemetry, with what DDOT adds over upstream
>    and the status of each DDOT component, as "How to choose" says. Then audit against the rules: propose the
>    changes, with DDOT where it's available and my choices and policies allow it, and upstream OpenTelemetry
>    elsewhere.
> 3. Prepare the approved changes in Git, for the repository's own review and delivery. Don't run
>    kubectl apply, kubectl delete, helm upgrade, or restart pods without my confirmation. Approving a plan
>    or a dry run doesn't approve a change to the cluster.
> 4. Roll out one workload at a time, after checking that the OTLP endpoint answers, and verify each enabled
>    signal through the OpenTelemetry Collector and in Datadog.
> Prefer OpenTelemetry APIs and standard configuration. Activate each DDOT SDK with all the settings of S-01.
> Give each workload on an upstream OpenTelemetry SDK one SDK only (O-07) and no DD_* variable (S-14).
> Preserve the OpenTelemetry instrumentation, explicit disables, and secondary exporters, and report conflicts
> before changing them. Never delete an existing operator or its custom resource definitions.
> Never ask me to paste the Datadog API key, and never write it to files, command lines, or logs: reference a
> Kubernetes Secret.
> Report each rule as applied, already satisfied, skipped, or blocked, with the owner of each blocked change,
> and list the checks that you couldn't run.
> ```

1. **Adapt each application.** Record its starting point, SDK activation, whether application code or an injected SDK
   registers the `TracerProvider`, `MeterProvider`, and `LoggerProvider` and configures their exporters, effective
   environment, destinations, and enabled signals. For the applications that already report to Datadog APM, also
   record the `service`, `env`, and `version` in effect, from the startup configuration line of the Datadog SDK or
   from Datadog APM, and the default `env` of the Datadog Agent
   ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)).
2. **Find the Kubernetes components** in the repository: OpenTelemetry Collector configurations (Helm values of the
   `opentelemetry-kube-stack` or `opentelemetry-collector` charts, `OpenTelemetryCollector` custom resources, raw
   OpenTelemetry Collector YAML), `Instrumentation` custom resources, workload manifests with
   `instrumentation.opentelemetry.io/*` annotations or `OTEL_*`/`DD_*` environment variables, `DatadogAgent` custom
   resources, and Helm values of the `datadog` or `datadog-operator` charts. Only apply the rule sections of the
   components you found in the repository or the cluster, or that the user confirmed.
   The Datadog Agent, the OpenTelemetry Collectors, and the OpenTelemetry Operator often live in other repositories,
   owned by a platform team. When you have access to the cluster, also find them there, with read-only commands:

   ```sh
   # One command per resource type: when one type doesn't exist, a combined `kubectl get a,b,c` fails as a whole
   # and hides the resources of the other types. An error that the resource type doesn't exist means that its
   # operator isn't installed
   for type in datadogagents opentelemetrycollectors instrumentations; do
     kubectl get "$type" --all-namespaces
   done
   # Releases of the datadog, datadog-operator, opentelemetry-kube-stack, opentelemetry-collector,
   # and opentelemetry-operator charts
   helm list --all-namespaces
   # Components installed another way: look for the datadog/agent, DDOT Collector, and opentelemetry-collector images
   kubectl get daemonsets,deployments --all-namespaces \
     -o custom-columns='NS:.metadata.namespace,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'
   # With Argo CD: the repository that deploys each component, which tells who owns it
   kubectl get applications.argoproj.io --all-namespaces
   # With Flux: the sources that deploy the components
   kubectl get kustomizations.kustomize.toolkit.fluxcd.io,helmreleases.helm.toolkit.fluxcd.io --all-namespaces
   ```

   Without access to the cluster, ask the user how the Datadog Agent is installed, with the Datadog Operator or the
   `datadog` Helm chart, and its version, whether an OpenTelemetry Collector or the OpenTelemetry Operator exists, and
   who owns each of them. Until the user answers, report the rules that depend on them as `blocked`. Apply the rules of
   the components that live in other repositories as `blocked` changes for their owner (step 8): don't skip them.
   Before the workloads export OTLP, check that the OTLP endpoint answers from their namespace. For a Service
   endpoint, send an empty OTLP request from a one-off pod: any HTTP status code proves that the endpoint is
   reachable, and `000` means that it isn't, for example because the OpenTelemetry Collector pods are still starting
   or aren't deployed, the host or port is wrong, or a NetworkPolicy blocks the traffic:

   ```sh
   # Read the output from the pod's logs: `kubectl run --rm -i` can lose it when the pod ends before the attach
   kubectl run otlp-check --restart=Never --namespace <namespace> --image=curlimages/curl --command -- \
     curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Content-Type: application/json' -d '{}' \
     http://<OTLP endpoint host>:4318/v1/traces
   kubectl wait pod/otlp-check --namespace <namespace> --for=jsonpath='{.status.phase}'=Succeeded --timeout=60s
   kubectl logs otlp-check --namespace <namespace>
   kubectl delete pod otlp-check --namespace <namespace>
   ```

   For the node IP endpoint of
   [S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors), which differs per
   node, switch one canary workload first, and check that its traces arrive in Datadog.
   When no OTLP receiver exists yet, for example on a Kubernetes cluster that only runs a Datadog Agent, run this check
   after deploying the receiver that [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) selects,
   and before switching the first workload.
   When the Kubernetes cluster has neither an OpenTelemetry Collector nor a Datadog Agent, there's no existing
   installation to adapt: install the DDOT components first
   ([Install on a Kubernetes cluster without DDOT components](#install-on-a-kubernetes-cluster-without-ddot-components)),
   then apply the application workflow and the rules of the workloads.
   For Docker, Docker Compose, Amazon ECS, another container environment outside Kubernetes, or a Linux, Windows, or
   macOS host, find the application commands and environment, the OpenTelemetry Collector service and configuration,
   and any Datadog Agent service.
   Then apply the application workflow, and
   [Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes).
   When part of the configuration lives in other repositories, for example a base image that a platform team
   maintains, or a shared Helm chart, inspect what's deployed instead: the configuration of the built image, such as
   its `ENTRYPOINT`, `CMD`, and environment, with `docker inspect` or the image registry, and a running pod, with
   `kubectl exec` as in [S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image).
3. **Preserve existing configuration.** Keep existing receivers, exporters, pipelines, and environment variables unless a rule
   says otherwise. Follow the rule's **Conflicts** line when settings differ; ask the user when it does not cover the
   conflict.
4. **Account for Helm list replacement.** Repeat every item of an overridden list, including pipeline
   `receivers`/`processors`/`exporters`, `env`, and `operators`. When the deployment already sets list items with
   indexed `--set` flags, such as `--set agents.containers.otelAgent.env[0].name=...`, add the new items with the next
   indexes in the same place, instead of in a values file: Helm merges an indexed `--set` into the item of the same
   index of the values files, and mixes the fields of both items.
   After every change to an OpenTelemetry Collector configuration, render it, and check that every component a pipeline
   or `service.extensions` uses is declared with its kind, and that every declared component is used. An OpenTelemetry
   Collector doesn't start when a pipeline uses a component that the configuration doesn't declare, for example after
   removing a processor's definition and keeping its entry in a pipeline. Check each kind separately: a receiver and an
   exporter can have the same name, such as `otlp`, and a pipeline's receivers and exporters can also be connectors,
   which must be used both as an exporter and as a receiver. Render the configuration with `helm template` for the Helm
   charts, or `kubectl kustomize` for Kustomize, and convert each `OpenTelemetryCollector` document to JSON. After the
   rollout, `kubectl get opentelemetrycollector <name> -o json` gives the same JSON. This command prints the components
   used but not declared, with their pipeline and kind, then the components declared but not used, and the connectors
   not used both as an exporter and as a receiver, and nothing when there are none:

   ```sh
   jq -r '.spec.config as $c
     | ($c.service.pipelines // {}) as $p
     | def decl($k): $c[$k] // {} | keys;
       def uses($f): [$p[] | .[$f][]?] | unique;
       ($p | to_entries[] | .key as $n | .value
         | (.receivers[]? | select(. as $x | decl("receivers") + decl("connectors") | index($x) | not)
             | "\($n): receiver \(.) used, not declared"),
           (.processors[]? | select(. as $x | decl("processors") | index($x) | not)
             | "\($n): processor \(.) used, not declared"),
           (.exporters[]? | select(. as $x | decl("exporters") + decl("connectors") | index($x) | not)
             | "\($n): exporter \(.) used, not declared")),
       (($c.service.extensions // [])[] | select(. as $x | decl("extensions") | index($x) | not)
         | "service.extensions: \(.) used, not declared"),
       (("receivers", "processors", "exporters") as $k | decl($k)[] | select(. as $x | uses($k) | index($x) | not)
         | "\($k): \(.) declared, not used"),
       (decl("connectors")[] | select(. as $x | (uses("exporters") | index($x)) and (uses("receivers") | index($x)) | not)
         | "connectors: \(.) not used as both an exporter and a receiver"),
       (decl("extensions")[] | select(. as $x | $c.service.extensions // [] | index($x) | not)
         | "extensions: \(.) declared, not used")' collector.json
   ```

   Fix every component used but not declared before deploying. A component declared but not used doesn't stop the
   OpenTelemetry Collector, which doesn't start it: remove it, add it to the pipeline it belongs to, or keep it on
   purpose, such as a `debug` exporter kept for troubleshooting, and say so in the report. With the OpenTelemetry
   Collector Helm chart or raw OpenTelemetry Collector YAML, convert the OpenTelemetry Collector configuration to JSON,
   and replace `.spec.config` with `.` in the command.
5. **Use placeholders for unknown values.** List every placeholder in the report. Reference Kubernetes Secrets for API
   and application keys.
6. **Use current reference versions.** Read image versions from [`values.yaml`][values] and
   [`datadog-agent.yaml`][dd-agent-yaml], and chart versions from the [`install`][install-script] script, instead of
   copying versions from prose. For an older OpenTelemetry Kube Stack Helm chart, see
   [Chart version](#chart-version).
7. **Explain workarounds in the generated files.** When a setting only works around a missing feature or a known issue
   of a tool, for example a Helm chart that doesn't detect the new name of an OpenTelemetry Collector component, add a
   comment next to it. The comment says what the setting works around, links the issue when one exists, and says what
   to remove once it's fixed. Users then know why the setting is there, and can remove it later. The rules mark these
   settings as workarounds.
8. **Report** every rule as `applied`, `already satisfied`, `skipped` with a reason, or `blocked` by a known gap or
   missing value. Report a change that another repository or team owns as `blocked`, with the owner and the change
   needed, for example "base image: remove `${JAVA_TOOL_OPTIONS}` from the `java` command of the startup script
   (S-09)", instead of skipping it.
   When every rule is `already satisfied`, change nothing: report that the setup already follows this guide, and list
   the optional changes as proposals for the user to accept. For example, these changes are optional:
   - setting `k8s.cluster.name` explicitly when the resource detection preset of EKS, GKE, or AKS discovers it
     ([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere));
   - changing the default site of `${env:DD_SITE:-datadoghq.com}` when a Secret already sets `DD_SITE`
     ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter),
     [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter));
   - adding resource attributes, annotations, or documentation that no rule requires.

### Install on a Kubernetes cluster without DDOT components

When the Kubernetes cluster runs neither an OpenTelemetry Collector nor a Datadog Agent, install the DDOT components
before adapting the applications. The installation changes the whole Kubernetes cluster, so prepare it with the user:

1. **Confirm with the user before installing.** List what the installation adds, from
   [Changes to the Kubernetes cluster](INSTALL.md#changes-to-the-kubernetes-cluster) in `INSTALL.md`: cert-manager
   when it's missing, the OpenTelemetry Operator and the Datadog Operator with their custom resource definitions and
   admission webhooks, the OpenTelemetry Collectors, and a Datadog Agent. Install only after the user approves.
2. **Check the prerequisites** in [Before you begin](INSTALL.md#before-you-begin) in `INSTALL.md`, including the
   `kubectl` context of the target Kubernetes cluster and permissions to create Kubernetes cluster-scoped resources.
3. **Keep the Datadog API key out of the repository and the conversation.** Ask the user to set `DD_API_KEY` in their
   own shell, or in a `.env` file that Git ignores, as in
   [Configure the installation](INSTALL.md#2-configure-the-installation) in `INSTALL.md`. Don't ask the user to
   paste the key, and don't write it to files, command lines, or logs.
4. **Choose how to apply the installation.** Look for the deployment tooling of the Kubernetes cluster, such as Argo CD
   or Flux resources, or Helm values and manifests of Kubernetes cluster components in the repository (step 2).
   - When the repository or a GitOps tool manages the Kubernetes cluster, write the installation to the repository that
     owns the Kubernetes cluster components, following
     [Install without the `install` script](INSTALL.md#install-without-the-install-script) in `INSTALL.md`, and
     deliver it through that repository's review and sync. Reference the Datadog API key from a Secret that the
     repository's existing secret mechanism creates. Running the `install` script would change the Kubernetes cluster
     outside that tooling, and the next sync could revert or conflict with it. When another team owns that repository,
     report the installation as `blocked` for that owner (step 8).
   - Otherwise, run the [`install` script][install], as described in `INSTALL.md`.
5. **Verify the installation**, following [Verify the installation](INSTALL.md#4-verify-the-installation) in
   `INSTALL.md`, before switching the first workload. Then apply [Adapt applications](#adapt-applications) and the
   rules of the workloads, such as [O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation).

To install the upstream reference configuration (upstream OpenTelemetry Collector Contrib, upstream OpenTelemetry
SDKs, and no Datadog Agent), follow the same steps with `DD_INSTALL_FLOW=upstream`, as in the
[Quickstart](../README.md#quickstart) of the parent folder's README. The installation then adds cert-manager when it's
missing, the OpenTelemetry Operator with its custom resource definitions and admission webhook, and the OpenTelemetry
Collectors configured with `upstream/values.yaml`. It adds no Datadog Operator and no Datadog Agent, and the `install`
script fails when `DD_AGENT_ENABLED=true` is set with `DD_INSTALL_FLOW=upstream`. The script also refuses to switch an
existing installation from one flow to the other: change its Helm values instead, or have the user remove the previous
installation first. A coding agent never removes an existing operator.

**Datadog Agent next to the upstream OpenTelemetry SDKs.** When the user chooses the upstream OpenTelemetry SDKs,
suggest installing a Datadog Agent next to the OpenTelemetry instrumentation, once and without pressure, as described in
"Datadog Agent when no workload needs it" of
[Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component):
the traces, metrics, and logs flow without it, and with it the user can turn on Datadog Agent features later without a
new installation, such as the infrastructure integrations, Universal Service Monitoring, Cloud Network Monitoring, and
the Kubernetes events (OTEL-3509). Skip the suggestion when the user or a policy excludes the Datadog Agent, and when the
Kubernetes cluster already runs one. When the user accepts, install the Datadog Operator and the `DatadogAgent` custom
resource of `ddot/datadog-agent.yaml` after the upstream installation, as in the last step of
[Install without the `install` script](INSTALL.md#install-without-the-install-script) in `INSTALL.md`. The
`DatadogAgent` custom resource turns off the Datadog Agent features that the OpenTelemetry Collectors of
`upstream/values.yaml` already collect: the logs, the Kubernetes state metrics, the cluster checks, and the processes
([A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)). It also turns off the Orchestrator
Explorer, which the DDOT Collector's Datadog exporter replaces. With `upstream/values.yaml`, the export over OTLP has
no equivalent, so the commands below turn the Orchestrator Explorer back on in the Datadog Agent (the A-01 rows of "Rules for the upstream choices" in
[Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)). `DD_ORCHESTRATOR_EXPLORER_KUBELET_CONFIG_CHECK_ENABLED=false` of
`spec.override.nodeAgent.containers.agent.env` in `ddot/datadog-agent.yaml` stays: it only turns off the kubelet
configuration of the Orchestrator Explorer. It turns
on `dynamicInstrumentation`, which only serves the Live Debugger of the DDOT SDK for Go: remove it when no workload runs
a DDOT SDK for Go. Run these commands from the `opentelemetry-kube-stack` folder of a clone of this repository:

```sh
# The DatadogAgent custom resource only references a Secret in its own namespace: copy datadog-secret into the
# datadog namespace, with the jq command above when the source Secret exists, or create it from DD_API_KEY in the
# user's shell. Source: the "Install without the install script" section of ddot/INSTALL.md.
kubectl create namespace datadog --dry-run=client -o yaml | kubectl apply -f -
kubectl create secret generic datadog-secret --namespace datadog \
  --from-literal="api-key=$DD_API_KEY" --from-literal="dd-site=$DD_SITE" \
  --dry-run=client -o yaml | kubectl apply -f -

helm repo add datadog https://helm.datadoghq.com
helm repo update
# K8S_CLUSTER_NAME: the cluster name of <overlay>.yaml, or empty on EKS, GKE, and AKS, where the Datadog Agent detects it
OPERATOR_HELM_ARGS=(--set apiKeyExistingSecret=datadog-secret --set-string site="$DD_SITE")
# Log source of the Datadog Operator's logs (A-05)
OPERATOR_HELM_ARGS+=(--set-string "podAnnotations.resource\.opentelemetry\.io/datadog\.log\.source=agent")
if [[ -n "$K8S_CLUSTER_NAME" ]]; then
  OPERATOR_HELM_ARGS+=(--set-string clusterName="$K8S_CLUSTER_NAME")
fi
helm upgrade --install datadog-operator datadog/datadog-operator \
  --version <Datadog Operator chart version of the install script> \
  --namespace datadog "${OPERATOR_HELM_ARGS[@]}" --wait --timeout 5m

# DEPLOYMENT_ENVIRONMENT_NAME: the deployment.environment.name of <overlay>.yaml (C-11), set as the env tag
GLOBAL_JSON="\"site\":\"$DD_SITE\",\"tags\":[\"env:$DEPLOYMENT_ENVIRONMENT_NAME\"]"
if [[ -n "$K8S_CLUSTER_NAME" ]]; then
  GLOBAL_JSON+=",\"clusterName\":\"$K8S_CLUSTER_NAME\""
fi
# The Orchestrator Explorer stays in the Datadog Agent: with upstream/values.yaml, the OpenTelemetry Collectors export
# over OTLP and have no equivalent (A-01). ddot/datadog-agent.yaml turns it off for the DDOT Collector.
kubectl patch --local -f ddot/datadog-agent.yaml --type merge \
  -p "{\"spec\":{\"global\":{$GLOBAL_JSON},\"features\":{\"orchestratorExplorer\":{\"enabled\":true}}}}" -o yaml \
  | kubectl apply --namespace datadog -f -
```

Read the Datadog Operator chart version from the `--version` flag of the `helm upgrade` command of `datadog-operator`
in the [`install`][install-script] script: `2.33.0` on 2026-12-21. The `env` tag in `spec.global.tags` and the
Datadog Operator flags come from the same script, which also adds provenance labels
([Changes to the Kubernetes cluster](INSTALL.md#changes-to-the-kubernetes-cluster) in `INSTALL.md`).

The `install` script reads the Datadog API key from `DD_API_KEY` and creates the `datadog-secret` Secret
([Changes to the Kubernetes cluster](INSTALL.md#changes-to-the-kubernetes-cluster) in `INSTALL.md`). When the
Kubernetes cluster already has a Secret with the Datadog API key, for example the Secret of an existing Datadog Agent,
don't decode it to set `DD_API_KEY`. Copy the Secret without decoding it, with the first commands below, which need
`jq`, then install without the script, as in
[Install without the `install` script](INSTALL.md#install-without-the-install-script) in `INSTALL.md`:

- **`DD_INSTALL_FLOW=ddot`:** copy the Secret into the `opentelemetry-operator-system` and `datadog` namespaces,
  because a `DatadogAgent` custom resource only references a Secret in its own namespace. Then follow `INSTALL.md`
  from the step after the creation of `datadog-secret`, with `ddot/values.yaml`, the Datadog Operator, and the
  Datadog Agent.
- **`DD_INSTALL_FLOW=upstream`:** copy the Secret into the `opentelemetry-operator-system` namespace, and install
  with `upstream/values.yaml` in place of `ddot/values.yaml`, as the rest of the commands below do. When the user
  accepts the Datadog Agent of "Datadog Agent next to the upstream OpenTelemetry SDKs" above, also copy the Secret into
  the `datadog` namespace, in place of the `kubectl create secret` command of that paragraph.

```sh
# The OpenTelemetry Collectors read the keys api-key and dd-site of datadog-secret in their namespace
# (defaultCRConfig.env in values.yaml and upstream/values.yaml). Copy an existing Secret without decoding its values:
# jq only renames the keys of the base64-encoded data. Replace <source-namespace> and the key names when they differ.
# With DD_INSTALL_FLOW=ddot, run the Secret commands again with the datadog namespace.
kubectl create namespace opentelemetry-operator-system --dry-run=client -o yaml | kubectl apply -f -
kubectl get secret datadog-secret --namespace <source-namespace> -o json \
  | jq '{apiVersion: "v1", kind: "Secret", type: "Opaque",
         metadata: {name: "datadog-secret", namespace: "opentelemetry-operator-system"},
         data: {"api-key": .data["api-key"]}}' \
  | kubectl apply -f -
# Add dd-site, which is not secret, when the source Secret doesn't have it
kubectl patch secret datadog-secret --namespace opentelemetry-operator-system \
  --type merge -p '{"stringData": {"dd-site": "<DD_SITE>"}}'

helm repo add jetstack https://charts.jetstack.io
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
# Skip cert-manager when it's already installed
helm upgrade --install cert-manager jetstack/cert-manager --namespace cert-manager --create-namespace \
  --version <cert-manager version of the install script> --set crds.enabled=true --wait --timeout 5m
# <overlay>.yaml: the overlay values file of the Kubernetes cluster, such as
# upstream/examples/manually-set-k8s-cluster-name/values.yaml, with its cluster name and deployment environment
helm upgrade --install opentelemetry-kube-stack open-telemetry/opentelemetry-kube-stack \
  --version <chart version of the install script> \
  --namespace opentelemetry-operator-system \
  --values upstream/values.yaml \
  --values <overlay>.yaml
# The OpenTelemetry Operator creates the OpenTelemetry Collectors after helm returns
kubectl rollout status daemonset/opentelemetry-kube-stack-daemon-collector --namespace opentelemetry-operator-system
kubectl rollout status deployment/opentelemetry-kube-stack-cluster-collector --namespace opentelemetry-operator-system
```

Read the chart versions from the `--version` flags of the `helm upgrade` commands of `cert-manager` and
`opentelemetry-kube-stack` in the [`install`][install-script] script: on 2026-12-14, cert-manager `v1.21.3` and
`0.29.0`. A dry run on 2026-12-14 hit this case: a Storedog deployment with a Datadog Agent and its `datadog-secret`.

### Run the OpenTelemetry Collector outside Kubernetes

In Docker, Docker Compose, Amazon ECS, the other container environments outside Kubernetes, and on Linux, Windows,
and macOS hosts, choose DDOT or upstream OpenTelemetry for the OpenTelemetry Collector and the SDK of each service as on Kubernetes, and ask the user
when the request doesn't say
([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component),
"How to choose"). Then choose where the OpenTelemetry Collector runs with the same order of preference as on Kubernetes
([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)):

1. **The DDOT Collector, deployed as a service of the environment,** for example a Docker Compose service, or an Amazon
   ECS task or sidecar container. When the user or a policy chooses upstream, or when the DDOT Collector can't be
   used, an upstream OpenTelemetry Collector, such as OpenTelemetry Collector Contrib or an [OCB][otel-ocb] build, is
   the solution. It exports with
   [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and
   [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling), which this guide covers
   on Kubernetes only. Take the image repository and tag of the DDOT Collector from
   `opentelemetry-operator.manager.collectorImage` in [`values.yaml`][values], its `repository` and `tag`, for example
   `datadog/ddot-collector:7.87.0`. When the DDOT Collector can't be used, migrate to the upstream OpenTelemetry
   Collector Contrib, with the same configuration, instead:
   - **No DDOT Collector package for the platform:** the DDOT Collector ships as a container image. On a Linux,
     Windows, or macOS host that doesn't run containers, run the upstream OpenTelemetry Collector Contrib, from its
     [packages and binaries][otel-collector-install]. The [DDOT Collector][dd-ddot-collector] page also points to the
     upstream OpenTelemetry Collector outside Kubernetes.
   - **Components that the DDOT Collector doesn't include:** when the existing configuration uses a receiver,
     processor, exporter, connector, or extension that isn't in the DDOT Collector's included components, keep or
     move to the upstream OpenTelemetry Collector Contrib. Check the components as the **Fix** of
     [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) describes.
2. **The DDOT Collector bundled in the Datadog Agent,** when a separate OpenTelemetry Collector service isn't an
   option. See [DDOT Collector][dd-ddot-collector] for the environments that Datadog documents.
3. **OTLP ingest in the Datadog Agent,** when the bundled DDOT Collector isn't an option
   ([OTLP ingest in the Datadog Agent][dd-otlp-ingest-setup]).

When neither an OpenTelemetry Collector nor a Datadog Agent can run, or when the user prefers it for a trial, the SDKs
export straight to Datadog, with the API key in each service
([S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog)).

The reasons are the same as on Kubernetes: the OpenTelemetry Collector stays interchangeable between the DDOT
Collector and an upstream OpenTelemetry Collector, and keeps the same receivers and processors. Only the image and the
export change ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)).

**Rules that apply.** Outside Kubernetes, apply the [application workflow](#adapt-applications) and these rules:

- the OpenTelemetry Collector rules that don't depend on Kubernetes:
  [C-01](#c-01-export-to-datadog-with-the-datadog-exporter) and
  [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling) with the DDOT Collector,
  [C-04](#c-04-dont-stamp-the-opentelemetry-collectors-own-identity-on-incoming-telemetry),
  [C-06](#c-06-convert-cumulative-metrics-to-delta),
  [C-07](#c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension),
  [C-08](#c-08-export-the-opentelemetry-collectors-internal-metrics-through-its-own-pipeline),
  [C-09](#c-09-receive-otlp-over-both-grpc-and-http), and [C-11](#c-11-set-the-deployment-environment);
- the converter setting of the DDOT Collector, from level 1 of
  [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes), in
  [Configure the DDOT Collector service](#configure-the-ddot-collector-service);
- the DDOT SDK environment rules, with the environment variables in the container's environment, such as the
  `environment` of a Docker Compose service or the `environment` of an Amazon ECS container definition:
  [S-01](#s-01-enable-the-ddot-sdks) to [S-07](#s-07-enable-runtime-metrics-where-supported),
  [S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image),
  [S-10](#s-10-send-each-log-line-to-datadog-once),
  [S-13](#s-13-migrate-workloads-from-the-datadog-sdks),
  [S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog) without an OpenTelemetry Collector, and
  [S-17](#s-17-see-the-export-errors-of-the-sdks), and the rule that installs the SDK of each language,
  [S-18](#s-18-install-the-java-sdks-without-the-opentelemetry-operator) to
  [S-22](#s-22-install-the-go-sdks-without-the-opentelemetry-operator);
- the compile-time instrumentation of Go, [O-06](#o-06-instrument-go-applications-at-compile-time), which doesn't need
  the OpenTelemetry Operator. For
  [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) and
  [S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity), set the service
  identity with environment variables, as
  [Service identity and endpoints](#service-identity-and-endpoints) describes.

The rules about Kubernetes resources don't apply: the `k8s_attributes` processor, the cluster name
([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere)), the `daemon` OpenTelemetry Collector's node-local
Service ([C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node),
[C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)), the OpenTelemetry Operator rules other
than O-06, and the Datadog Agent and Datadog Operator rules.

Then configure the services and the OpenTelemetry Collector with
[Containers outside Kubernetes](#containers-outside-kubernetes): the service identity, the endpoints, and the DDOT
Collector service in any container environment, then the collection of the container logs and metrics, the rollout,
and the verification in Docker Compose.

## Adapt applications

Apply this workflow to each application before changing its deployment infrastructure. Prefer OpenTelemetry APIs and
standard configuration wherever possible to keep application instrumentation portable and minimize vendor lock-in.

### 1. Inspect the existing setup

Record the runtime, architecture, package manager, lockfile, resolved SDK versions, process command, and image build.
Find every instrumentation activation mechanism. For traces, metrics, and logs, find code that creates or globally
registers a `TracerProvider`, `MeterProvider`, or `LoggerProvider`, and find code or configuration that selects an
exporter, such as OTLP. Also find every `OTEL_*` and `DD_*` setting, OpenTelemetry Collector or Datadog Agent
destination, and direct telemetry path. Include configuration in application code, container environments, Compose
files, Kubernetes manifests, ConfigMaps, Secrets, image `ENV` instructions, and startup scripts.

Classify the application and choose its migration path:

| Starting point | Action |
|---|---|
| No instrumentation | Install and activate one DDOT SDK. |
| Upstream OpenTelemetry | Keep API instrumentation. Determine whether application code or auto-instrumentation creates each `TracerProvider`, `MeterProvider`, or `LoggerProvider` and configures its exporter before replacing the upstream OpenTelemetry SDK setup. |
| Datadog instrumentation | Reuse the installed Datadog SDK when it can be converted by configuration into a DDOT SDK. See [S-13](#s-13-migrate-workloads-from-the-datadog-sdks). |
| Mixed instrumentation | Resolve components that instrument the same libraries or both register a global `TracerProvider`, `MeterProvider`, or `LoggerProvider` for the same signal before enabling another loader. |

For the workloads that will run an upstream OpenTelemetry SDK, apply these actions instead:

| Starting point | Action, upstream OpenTelemetry SDK |
|---|---|
| No instrumentation | Inject one upstream OpenTelemetry SDK with the OpenTelemetry Operator ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)), or install it in the image ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)). For Go, see [O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go). |
| Upstream OpenTelemetry | Keep it. Find which component creates each `TracerProvider`, `MeterProvider`, and `LoggerProvider`: application code, such as a Spring Boot starter or a `NodeSDK`, or an injected SDK. Keep one per signal ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)), then point it at the `daemon` OpenTelemetry Collector ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)). |
| Datadog instrumentation or DDOT SDKs | Get the user's approval of the features that the upstream OpenTelemetry SDKs don't provide, then migrate with [S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks). |
| Mixed instrumentation | Same as for a DDOT SDK: resolve the duplicates before enabling another loader. |

Preserve explicit disables and intentional secondary exporters until the user approves a change. Prevent duplicate
activation, such as two Java agents, two Node.js initialization hooks, a CLR profiler with another injection mechanism,
or a Go binary compiled by two instrumentation tools.

Also list the upstream OpenTelemetry instrumentation libraries that the application wires itself, in its code or
through its dependencies. Examples are a `*Telemetry` wrapper of a client, such as
`OkHttpTelemetry.builder(openTelemetry)` in Java, or an `-autoconfigure` artifact that registers itself through the
Java service loader, such as `opentelemetry-aws-sdk-2.2-autoconfigure`. These libraries call the OpenTelemetry API,
which the DDOT SDKs implement. They stay active when the upstream OpenTelemetry SDK of the application is disabled,
for example with `otel.sdk.disabled: true` in a Spring Boot application, and they duplicate the DDOT SDK's own
instrumentation of the same library: each call gets two client spans. For each library that the DDOT SDK also
instruments, remove it, or register it only when the upstream OpenTelemetry SDK runs. For the Java details, such as
the `-autoconfigure` artifacts and the OpenTelemetry Spring Boot starter, see
[S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image).

In Java, disable the upstream OpenTelemetry SDK of the application in the application's own configuration, such as
`otel.sdk.disabled: true` in the `application.yml` of a Spring Boot application. Don't disable it with the
`OTEL_SDK_DISABLED` environment variable or the `otel.sdk.disabled` system property: the DDOT SDK Java agent reads
them too, and turns itself off ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)). The same holds
for the upstream OpenTelemetry Java agent
([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)).

When a deployment that isn't migrated still needs the upstream OpenTelemetry SDK that the application starts in its
code, for example a Docker Compose setup, keep it, and start it only when no DDOT SDK is loaded. For example, the
DDOT SDK for Node.js sets `global._ddtrace` when it loads. Gate the creation of the upstream instrumentations too, not
only the start of the SDK: in Node.js, they patch the modules as soon as they're created. For a workload on an
upstream OpenTelemetry SDK, gate them on the upstream SDK that the OpenTelemetry Operator injects
([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)): the `global._ddtrace`
check doesn't detect it.

### 2. Install or reuse one SDK

For the workloads on an upstream OpenTelemetry SDK, apply [S-14](#s-14-configure-the-upstream-opentelemetry-sdks)
instead of this step's DDOT SDK documentation and minimum versions. The rest of this step applies to the DDOT SDKs.

Use the public setup documentation below only to install and activate the selected SDK. Use the
[OTLP export support matrix][dd-otlp-export] to configure its transport. We recommend deploying a Datadog Agent
alongside the OpenTelemetry setup to enable Datadog-specific capabilities. The basic OTLP path works without one;
Datadog Agent-backed features require it, as described in
[Configure destinations and preserve optional features](#4-configure-destinations-and-preserve-optional-features).

| Language | Setup documentation | Without the OpenTelemetry Operator |
|---|---|---|
| Java | [Java tracing setup][java-setup] | [S-18](#s-18-install-the-java-sdks-without-the-opentelemetry-operator) |
| Node.js | [Node.js tracing setup][node-setup] | [S-19](#s-19-install-the-nodejs-sdks-without-the-opentelemetry-operator) |
| Python | [Python tracing setup][python-setup] | [S-20](#s-20-install-the-python-sdks-without-the-opentelemetry-operator) |
| .NET | [.NET tracing setup][dotnet-setup] | [S-21](#s-21-install-the-net-sdks-without-the-opentelemetry-operator) |
| Go | [Go tracing setup][go-setup] and [Orchestrion][orchestrion] | [S-22](#s-22-install-the-go-sdks-without-the-opentelemetry-operator) |

Ruby, PHP, and the Datadog modules of web servers and proxies, for example `nginx-datadog`, have no DDOT SDK;
keep their existing SDK and exporter. Verify that their traces stay connected with the migrated workloads
([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

Check [OpenTelemetry API support][dd-otel-api] and the [OTLP export support matrix][dd-otlp-export] for the selected
version. Use the application's package manager and lockfile, pin the resolved version, and verify that exactly one
loader, profiler, runtime agent such as a Java agent, or compile-time tool activates instrumentation. For OpenTelemetry Operator
injection, take the current image reference from `instrumentation.<language>.image` in [`values.yaml`][values].

When the image already contains a Datadog SDK, check its version against these minimums of the
[OTLP export support matrix][dd-otlp-export], which is authoritative when they change, and upgrade and pin it before
switching the workload. Java has more minimums per feature
([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)):

| Datadog SDK | OTLP trace export | OpenTelemetry semantic conventions of HTTP (`DD_TRACE_OTEL_SEMANTICS_ENABLED`) | Runtime metrics over OTLP ([S-07](#s-07-enable-runtime-metrics-where-supported)) |
|---|---|---|---|
| `dd-java-agent` | 1.62.0 | 1.68.0 | 1.63.0 |
| `ddtrace` (Python) | 4.8.0 | 4.17.0 | 4.18.0 |
| `dd-trace` (Node.js) | 5.98.0 | 5.110.0 | 5.107.0 |
| `dd-trace-go` v2 | 2.8.0 | 2.12.0, which also reads the shared `OTEL_EXPORTER_OTLP_ENDPOINT` ([O-06](#o-06-instrument-go-applications-at-compile-time)) | 2.10.0 |
| .NET tracer | 3.41.0 | 3.55.0 | 3.44.0, on .NET 6 and later |

With a version older than the runtime metrics column, the SDK sends its runtime metrics through DogStatsD: keep the
DogStatsD path to the Datadog Agent, or upgrade the SDK ([S-07](#s-07-enable-runtime-metrics-where-supported)).

An upgrade can raise the requirements of the build too: for example, `dd-trace-go` v2.12.0 requires Go 1.26.0 in
`go.mod`, so the image needs a Go 1.26 builder, or a Go toolchain download at build time. For Python, install the
`opentelemetry` extra of the package, for example `ddtrace[opentelemetry]==<version>`: it adds the
`opentelemetry-sdk` and `opentelemetry-exporter-otlp` packages that the metrics and logs need
([S-01](#s-01-enable-the-ddot-sdks)).

Check that the runtime of the application is supported by the selected SDK version, from its
[compatibility requirements][dd-compatibility], before switching the workload. Some SDKs don't load on an unsupported
runtime, and don't log it by default. For example, the DDOT SDK for Node.js 6.x requires Node.js 22 or later. On
Node.js 20, it aborts its own loading, and the application runs without it. The reason only shows with
`DD_TRACE_DEBUG=true`, as `Found incompatible runtime Node.js <version>`. Upgrade the runtime of the image, use an
older release line of the SDK that supports the runtime, such as the DDOT SDK for Node.js 5.x for Node.js 18 and 20,
from 5.110.0, the first 5.x version with the OpenTelemetry semantic conventions of HTTP, or keep
the workload on its current instrumentation. After the switch, check that the SDK logs its
`DATADOG TRACER CONFIGURATION` startup line ([Verify and report](#verify-and-report)).

When the workload moves from an upstream OpenTelemetry SDK to a DDOT SDK, also compare the spans of each workload
before and after the switch: the two SDKs don't instrument the same libraries. For example, the DDOT SDK Java agent
(`dd-java-agent` 1.70.0) creates no server spans for the JDK's built-in HTTP server, `com.sun.net.httpserver`, which
the upstream OpenTelemetry Java agent instruments (`io.opentelemetry.java-http-server`), while it still creates
the client spans of `HttpURLConnection` (observed on 2026-12-18). A workload whose server spans disappear after the
switch keeps its upstream OpenTelemetry SDK until the DDOT SDK instruments its server, and OTEL-3533 lists it.

When the application switches from the upstream OpenTelemetry SDKs, the span names and attributes change, also with
`DD_TRACE_OTEL_SEMANTICS_ENABLED=true`, which covers the HTTP spans
([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). For example, observed with `dd-trace-go` v2.12.0 and
`dd-trace` 6.27.0 in Docker Compose (2026-12-16), on the AWS retail store sample application: its trace assertions
against Jaeger, [`src/e2e/scripts/assert-traces.sh`][retail-store-assert-traces], passed 8 of 8 before the switch,
and 3 of 8 failed after it, on the first three points below (finding 19 of the dry run's
[`skill-findings.md`][retail-store-compose-findings], in
[cyrille-leclerc/retail-store-sample-app#7][retail-store-compose-dry-run-7]). Check these points again when you
update the DDOT SDKs:

- the Gin server span of the DDOT SDK for Go is named `GET /catalog/products`, where the upstream OpenTelemetry
  instrumentation of Gin names it `/catalog/products`;
- the database spans of the DDOT SDK for Go keep the Datadog attribute names, such as `db.name`, `out.host`, and
  `sql.query_type`, without `db.statement` or `db.query.text`;
- the Redis spans of the DDOT SDK for Node.js carry `db.type: redis`, without `db.system` or `db.system.name`;
- the spans also carry Datadog attributes, such as `_sampling_priority_v1`, `runtime-id`, `w3c.tracestate`, and
  `internal.span.format`;
- the DDOT SDK also activates the OpenTelemetry API spans of the libraries that the application uses, for example many
  `internal` spans of the Kiota clients in Java: they aren't duplicates, but the services send more spans. About 10
  `internal` spans per call, in the Kubernetes dry run
  [cyrille-leclerc/retail-store-sample-app#3][retail-store-k8s-dry-run-3], with the DDOT SDK Java agent 1.69.1.

When the traces also go to another backend, such as Jaeger, list its tests, queries, and dashboards that use span
names or database attributes, and update them with the switch.

APMAPI-3077 (2026-12-17, open) tracks these differences from the upstream OpenTelemetry SDKs, to decide per language
which ones are bugs, such as the database attributes and the Datadog attributes exported over OTLP, and which ones
stay as documented migration differences. When it closes, update the list above.

### 3. Move compatible configuration to environment variables

Use standard `OTEL_*` environment variables for common configuration shared by upstream OpenTelemetry SDKs and DDOT
SDKs, including service identity, resource attributes, exporter destinations, protocols, headers, signal selection,
sampling, and propagation. This keeps deployment configuration under the control of the team operating the application.
Refactor application code only when an environment variable provides equivalent behavior. Keep code that implements
custom processors, readers, exporters, or other behavior that environment variables cannot express. Do not register a
second global `TracerProvider`, `MeterProvider`, or `LoggerProvider` for the same signal.

Keep OpenTelemetry API calls. Apply the language-and-signal-specific [OpenTelemetry API migration
documentation][dd-otel-api] separately to traces, metrics, and logs. The DDOT SDK might register a `TracerProvider` and
configure its exporter while application code still registers a `MeterProvider` or `LoggerProvider`. Remove code that
creates or registers one of these SDK components, its SDK package, or its exporter only when the relevant
language and signal documentation says the DDOT SDK replaces it. If a signal must also reach another backend, send it
once to the OpenTelemetry Collector and configure an exporter for each backend there when possible. This avoids
maintaining two in-process export pipelines for the same signal. If a custom in-process processor, reader, or exporter
has no DDOT or OpenTelemetry Collector equivalent, report the migration as blocked. For OpenTelemetry Operator injection, check
whether the injected SDK registers the `TracerProvider`, `MeterProvider`, or `LoggerProvider` before retaining
application bootstrap code for that signal.

Set the service identity explicitly and use the same values for every signal:

```text
OTEL_SERVICE_NAME=<SERVICE_NAME>
OTEL_RESOURCE_ATTRIBUTES=service.namespace=<NAMESPACE>,service.version=<VERSION>,deployment.environment.name=<ENVIRONMENT>
```

On Kubernetes, follow the [OpenTelemetry Kubernetes resource-attribute conventions][otel-semconv-k8s-attributes].
Always set `deployment.environment.name` and `k8s.cluster.name` in the OpenTelemetry Collector's pipelines, as
defaults, and also on the workloads when the deployment tooling can provide them for each environment
([C-11](#c-11-set-the-deployment-environment)).
Prefer using the OpenTelemetry Operator to inject these attributes from the `resource.opentelemetry.io/*` pod-template
annotations, without setting `OTEL_SERVICE_NAME` or `OTEL_RESOURCE_ATTRIBUTES` in the container
([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). For manually
configured SDKs, align the environment variables with the pod annotations so application telemetry and telemetry
collected by the OpenTelemetry Collector use the same identity
([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)).
In environments without an annotation mechanism that OpenTelemetry standardizes, such as Docker, Docker Compose, and
Amazon ECS, set `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` in the container's environment
([Service identity and endpoints](#service-identity-and-endpoints)).

When moving existing Datadog instrumentation from the Datadog SDK to the DDOT SDK, migrate `DD_SERVICE`, `DD_ENV`,
`DD_VERSION`, and compatible `DD_TAGS` values to `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`, or, on
Kubernetes with the OpenTelemetry Operator, to the `resource.opentelemetry.io/*` pod annotations. On Kubernetes,
also align the Unified Service Tagging labels
([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). Convert Datadog tag
syntax to OpenTelemetry resource-attribute syntax instead of copying the `DD_TAGS` string. The `DD_*` identity
settings can take precedence over the OpenTelemetry values, so keep their values aligned with the canonical
OpenTelemetry identity.
On Kubernetes, don't delete the `DD_SERVICE`, `DD_VERSION`, and `DD_ENV` variables: read them from the
`tags.datadoghq.com/*` labels, and mark them as removable
([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). Verify that both
paths produce the same `service`, `env`, and `version`. Merge
existing resource attributes instead of replacing them. See [OpenTelemetry environment variable
interoperability][dd-otel-env] for mappings and precedence.

Enable traces, metrics, and logs by default. An existing `OTEL_TRACES_EXPORTER`, `OTEL_METRICS_EXPORTER`, or
`OTEL_LOGS_EXPORTER` set to `none` is an explicit disable: keep it, and report it with the change that would enable
the signal, as [Inspect the existing setup](#1-inspect-the-existing-setup) says of explicit disables.
Check the selected SDK's support and required packages for each signal, then verify all three signals
independently. When an SDK cannot export a signal, or the application intentionally
registers that signal's `TracerProvider`, `MeterProvider`, or `LoggerProvider` and exporter, record the exception and
keep that signal disabled in the DDOT SDK until the missing support or duplicate registration is resolved. Successful
trace export does not establish metrics or logs support. The Kubernetes reference configuration keeps the complete
shared environment list in `instrumentation.env` in [`values.yaml`][values].

### 4. Configure destinations and preserve optional features

Point each enabled signal at a reachable OTLP endpoint. Use the SDK's documented protocol default when the endpoint
accepts it. Set a shared or signal-specific protocol only when the selected SDK or destination requires an override.
Check the [OTLP export support matrix][dd-otlp-export] when changing an SDK version. That page owns the trace-export
switches and supported transports; [environment variable interoperability][dd-otel-env] owns Datadog/OpenTelemetry
mappings and precedence.

For an SDK configured manually, use one shared endpoint when traces, metrics, and logs go to the same local
OpenTelemetry Collector:

```text
OTEL_EXPORTER_OTLP_ENDPOINT=http://<COLLECTOR_HOST>:4318
```

Without an OpenTelemetry Collector or a Datadog Agent, the SDK exports straight to Datadog, with another endpoint and a
header that holds the API key: apply
[S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog).

**Advanced configuration:** use a signal-specific endpoint only when that signal has a different destination.
Signal-specific endpoints override the shared endpoint. For OTLP/HTTP, include the signal path, such as `/v1/traces`,
`/v1/metrics`, or `/v1/logs`. For OTLP/gRPC, use the host and port without an HTTP signal path.

The destination pipeline depends on the deployment. This repository's reference configurations export with the Datadog
exporter from the DDOT Collector ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter),
[C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)), and with the OTLP HTTP exporter
from an upstream OpenTelemetry Collector ([C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter),
[C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). Preserve intentional
secondary exporters and custom routing, and verify that no path sends a second copy of the same signal. Preserve a
compatible existing export path instead of replacing it only to match this repository. For a new OpenTelemetry Collector
deployment, choose where it runs with [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) on
Kubernetes, and with [Run the OpenTelemetry Collector outside
Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes) in the other container environments.

We recommend deploying a Datadog Agent alongside the OpenTelemetry setup to enable Datadog-specific capabilities.
The basic OTLP path from the SDK to an OpenTelemetry Collector works without a Datadog Agent.
Features such as Remote Configuration, Live Debugger, Dynamic Instrumentation, and DogStatsD use the Datadog Agent.
Set `DD_AGENT_HOST` to the reachable Datadog Agent. Allow SDK access to TCP `8126` for Datadog Agent-backed features
and, when runtime metrics use DogStatsD, UDP `8125`. Preserve these paths when switching trace export to OTLP; see
[Datadog Agent network configuration][dd-agent-network]. The Datadog SDK
[runtime-metrics guide][dd-runtime-metrics] owns the language-specific defaults and metric names. If the application
sends OTLP directly to a Datadog Agent, enable its OTLP receiver and use Datadog Agent 7.48.0 or later for logs
([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)). Avoid
sending the same signal through both OpenTelemetry Collector and Datadog Agent paths.

Switch trace export from the native Datadog Agent path to OTLP only after OTLP trace delivery succeeds. Do not disable
the tracer; follow the [OTLP export documentation][dd-otlp-export] for the exporter switch. Review direct log
submission, file tailing, DogStatsD, and runtime metrics independently because they do not all follow the trace
exporter. Send each log line once: see [S-10](#s-10-send-each-log-line-to-datadog-once). For a Java agent bundled in
the image, see [S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image).

## Containers outside Kubernetes

These instructions apply the rules that
[Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes) selects,
after the choice of DDOT or upstream OpenTelemetry for each component
([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
The service identity, the endpoints, and the DDOT Collector service apply to Docker, Docker Compose, Amazon ECS,
and the other container environments outside Kubernetes, with Docker Compose examples. The other subsections are
specific to Docker Compose.

### Service identity and endpoints

**Service identity.** These environments have no annotation mechanism that OpenTelemetry standardizes, such as the
`resource.opentelemetry.io/*` pod annotations of Kubernetes
([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)). Set the service identity in the
environment variables of the container, `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`:

- When the workload has `DD_SERVICE`, `DD_VERSION`, or `DD_ENV`, use their values. Set each `DD_*` variable and its
  OpenTelemetry equivalent from the same variable of the deployment, so that they can't drift. Keep the `DD_*`
  variables: the Datadog Agent tags the logs and the metrics it collects about the container with them, and they can
  take precedence over the OpenTelemetry values in the DDOT SDKs
  ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)).
- Set `deployment.environment.name` in `OTEL_RESOURCE_ATTRIBUTES` when the workload has a Datadog environment,
  `DD_ENV`, as on Kubernetes ([C-11](#c-11-set-the-deployment-environment)).

For example, in a Docker Compose service that already sets `DD_SERVICE=store-ads`,
`DD_ENV=${DD_ENV:-production}`, and `DD_VERSION=${DD_VERSION_ADS:-1.0.0}`:

```yaml
services:
  ads:
    environment:
      OTEL_SERVICE_NAME: store-ads
      OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=${DD_ENV:-production},service.version=${DD_VERSION_ADS:-1.0.0}
```

**Host.** For a service on an upstream OpenTelemetry SDK, turn off the SDK's host resource detector in the
container's environment, as the `host.name` requirement of
[S-14](#s-14-configure-the-upstream-opentelemetry-sdks) says: otherwise, Datadog shows the container's hostname as a
host. The DDOT SDKs don't set `host.name` in containers.

**Endpoints.** Point the SDKs at the OpenTelemetry Collector service, for example
`OTEL_EXPORTER_OTLP_ENDPOINT=http://ddot-collector:4318` in Docker Compose, where the services of the same network
resolve each other by service name. In Docker Compose, also add `depends_on: [ddot-collector]` to each migrated
service, so that the DDOT Collector starts first. Keep `DD_AGENT_HOST` pointed at the Datadog Agent for the
Datadog-specific features ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), and for the workloads
that stay on the Datadog SDK, such as Ruby, PHP, and `nginx-datadog`
([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

### Prevent double instrumentation in Docker

Single Step APM Instrumentation on Docker sets the `dd-shim` runtime as the default runtime of the Docker daemon, and
then injects a Datadog SDK into every new container ([Single Step APM Instrumentation on Docker][dd-ssi-docker]). A
service that runs a DDOT SDK, or an upstream OpenTelemetry SDK, would then get a second SDK. Check the default runtime
with `docker system info --format '{{.DefaultRuntime}}'`, and the runtime of a container with
`docker inspect --format '{{.HostConfig.Runtime}}' <container>`. When it's `dd-shim`, set
`DD_INSTRUMENT_SERVICE_WITH_APM=false` in the environment of each service that keeps or gets another SDK, and recreate
its container ([Remove instrumentation for specific services][dd-ssi-docker]). On Kubernetes, the equivalent is
[A-04](#a-04-disable-single-step-apm-instrumentation-or-exclude-opentelemetry-instrumented-pods).

### Configure the DDOT Collector service

- **Hostname:** the DDOT Collector ignores the `hostname` setting of the `datadog` exporter, and logs
  `hostname "<value>" is ignored in the embedded collector`. It reads the hostname from the `DD_HOSTNAME` environment
  variable instead. When a Datadog Agent runs next to it, set `DD_HOSTNAME` to the hostname of the Datadog Agent, so
  that the traces and the metrics that the DDOT Collector exports have the same host as the host and container
  metrics of the Datadog Agent. In containers, the DDOT SDKs don't set `host.name` in their OTLP resource
  attributes, so the DDOT Collector's hostname applies. Observed with `datadog/ddot-collector:7.86.0`,
  `dd-java-agent` 1.69.1, `ddtrace` 4.17.2, and `dd-trace` 6.23.0, in Docker Compose (2026-12-14). With the
  upstream OpenTelemetry Collector Contrib, set `hostname` in the `datadog` exporter instead.

  Source: the DDOT Collector's `datadog` exporter logs this warning by design, and gets the hostname from the
  Datadog Agent's configuration ([`addEmbeddedCollectorConfigWarnings` in `factory.go`][ddot-exporter-hostname],
  Datadog Agent 7.87.0). No issue tracks a change. When you update the DDOT Collector version, check that function:
  if the warning is gone, the exporter's `hostname` setting may apply, and this item can then recommend it.
- **Converter:** set `DD_OTELCOLLECTOR_CONVERTER_FEATURES=pprof,zpages`. At startup, the DDOT Collector's converter
  adds components to the configuration, and the variable selects them. Its default, in Datadog Agent 7.87.0, enables
  all of them ([`all_settings.go`][ddot-converter-defaults], [converter README][ddot-converter]):
  - a `prometheus` receiver that scrapes the internal metrics on `0.0.0.0:8888`, in its own pipeline to each
    `datadog` exporter. With the OTLP export of the internal metrics of
    [C-08](#c-08-export-the-opentelemetry-collectors-internal-metrics-through-its-own-pipeline), and no `pull`
    reader, nothing listens on port 8888, and the receiver logs `Failed to scrape Prometheus endpoint` every 60
    seconds. With a `pull` reader too, the internal metrics would reach Datadog twice;
  - a `cumulative_to_delta` processor in each metrics pipeline that exports to a `datadog` exporter. When that pipeline
    also has another exporter, such as `debug`, the processor converts its metrics too, and the DDOT Collector logs a
    warning. To also send cumulative metrics to another backend, use separate pipelines, as
    [C-06](#c-06-convert-cumulative-metrics-to-delta) describes (OTEL-3514);
  - an `infraattributes` processor in each pipeline that exports to a `datadog` exporter. It adds the Datadog container
    tags from the DDOT Collector's tagger. It isn't tested outside Kubernetes in this repository, so this value leaves
    it out;
  - the `pprof`, `zpages`, `health_check`, and `ddflare` extensions, and the `opamp` extension in standalone mode, when
    the configuration doesn't declare them.

  The converter also adds the `dogtel` extension in standalone mode, whatever the variable: the
  `datadog/ddot-collector` image runs in standalone mode, with `DD_OTEL_STANDALONE=true`. Verified with
  `datadog/ddot-collector:7.86.0` and Docker Compose (2026-12-14): with `pprof,zpages`, the converter adds the
  `pprof`, `zpages`, and `dogtel` extensions, and nothing else.

  The converter then doesn't add `cumulative_to_delta`: declare it in each metrics pipeline that exports to a
  `datadog` exporter ([C-06](#c-06-convert-cumulative-metrics-to-delta)), as the example below does. The DDOT SDKs
  export delta metrics ([S-04](#s-04-export-delta-metrics)), but the upstream OpenTelemetry SDKs without the delta
  preference, and receivers such as `docker_stats` and `host_metrics`, send cumulative metrics. Found with the AWS
  retail store sample application in Docker Compose (2026-12-16).

  Leaving out `prometheus` is a workaround ([instructions for coding agents](#instructions-for-coding-agents), step
  7): OTEL-3513 tracks adding the scrape only when the DDOT Collector serves its internal metrics in the Prometheus
  format. Once it's fixed, check the converter of the new version, and update this item: the value may then keep the
  default features.

For example, a Docker Compose service, next to the existing `dd-agent` service, with its configuration in
`ddot-collector/config.yaml`:

```yaml
services:
  ddot-collector:
    image: datadog/ddot-collector:7.87.0 # opentelemetry-operator.manager.collectorImage in values.yaml
    command: ["--config=/etc/otelcol/config.yaml"]
    restart: always
    labels:
      # Its own logs have the text format of the Datadog Agent (C-17). When dd-agent collects the container logs, it
      # doesn't read this label: use com.datadoghq.ad.logs: '[{"source": "agent", "service": "ddot-collector"}]'
      resource.opentelemetry.io/datadog.log.source: agent
    environment:
      DD_API_KEY: ${DD_API_KEY}
      DD_SITE: ${DD_SITE:-datadoghq.com}
      DD_ENV: ${DD_ENV:-production}
      # The DDOT Collector ignores the hostname setting of the datadog exporter: same host as the Datadog Agent
      DD_HOSTNAME: ${DD_HOSTNAME}
      DD_OTELCOLLECTOR_CONVERTER_FEATURES: pprof,zpages
    volumes:
      - ./ddot-collector/config.yaml:/etc/otelcol/config.yaml:ro
```

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
processors:
  # Only for the telemetry that has no deployment.environment.name: insert keeps the SDK's value (C-11)
  resource/global:
    attributes:
      - action: insert
        key: deployment.environment.name
        value: ${env:DD_ENV}
  # The converter doesn't add it with DD_OTELCOLLECTOR_CONVERTER_FEATURES=pprof,zpages (C-06)
  cumulative_to_delta: {}
connectors:
  datadog/connector:
    traces:
      compute_stats_by_span_kind: true
      compute_top_level_by_span_kind: true
      peer_tags_aggregation: true
exporters:
  datadog/exporter:
    api:
      key: ${env:DD_API_KEY}
      site: ${env:DD_SITE}
extensions:
  datadog:
    api:
      key: ${env:DD_API_KEY}
      site: ${env:DD_SITE}
  health_check:
    endpoint: 0.0.0.0:13133
service:
  extensions: [health_check, datadog]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [resource/global]
      exporters: [datadog/connector]
    traces/sampling:
      receivers: [datadog/connector]
      exporters: [datadog/exporter]
    metrics/span_metrics:
      receivers: [datadog/connector]
      exporters: [datadog/exporter]
    metrics:
      receivers: [otlp]
      processors: [resource/global, cumulative_to_delta]
      exporters: [datadog/exporter]
    logs:
      receivers: [otlp]
      processors: [resource/global]
      exporters: [datadog/exporter]
  telemetry:
    metrics:
      readers:
        - periodic:
            exporter:
              otlp:
                endpoint: http://localhost:4318
                protocol: http/protobuf
```

This configuration is adapted from the `daemon` OpenTelemetry Collector of `collectors.daemon.config` in
[`values.yaml`][values], without its Kubernetes components, and was tested with Storedog in Docker Compose
(2026-12-14), and with `cumulative_to_delta` with the AWS retail store sample application (2026-12-16).

### Collect the container logs and metrics in Docker Compose

The configuration of [Configure the DDOT Collector service](#configure-the-ddot-collector-service) receives OTLP
only. The logs that the SDKs don't export over OTLP reach Datadog only when something collects the standard output
of the containers. Choose what collects it, and the container metrics. Use one collection of the container logs,
never both ([S-10](#s-10-send-each-log-line-to-datadog-once)):

| Situation | What collects the container logs and metrics |
|---|---|
| The application has a Datadog Agent that collects the container logs | The existing Datadog Agent: **Keep the Datadog Agent's collection** below |
| The application has no Datadog Agent | A new Datadog Agent service: **When the application has no Datadog Agent** below. Or the DDOT Collector |
| You want the setup closest to Kubernetes, where the `daemon` OpenTelemetry Collector tails the pod logs | The DDOT Collector: **Collect them with the DDOT Collector** below. The Datadog Agent only serves the Datadog-specific features of the SDKs |

**Keep the Datadog Agent's collection.** An existing Datadog Agent keeps collecting the container logs
([S-10](#s-10-send-each-log-line-to-datadog-once)), the container metrics, the DogStatsD metrics, the profiles, and
the checks of the middleware, such as PostgreSQL and Redis. Set the DDOT Collector's `DD_HOSTNAME` to its hostname
([Configure the DDOT Collector service](#configure-the-ddot-collector-service)).

**When the application has no Datadog Agent.** Without a Datadog Agent, nothing collects the standard output of the
containers, and the configuration of the DDOT Collector service has no receiver for it. The logs that the SDKs don't
export over OTLP then don't reach Datadog: for example, the logs of Logback, Log4j 2, and `java.util.logging` with the
DDOT SDK Java agent, and the logs of the NestJS logger, winston, pino, or bunyan with the DDOT SDK for Node.js
([S-10](#s-10-send-each-log-line-to-datadog-once)).

The DDOT SDKs depend more on the collection of the standard output than the upstream OpenTelemetry SDKs do. The
upstream OpenTelemetry instrumentation exports the logs of the common logging libraries over OTLP: the upstream
OpenTelemetry Java agent instruments Logback, Log4j 2, Log4j 1, JBoss Log Manager, and `java.util.logging`
([supported libraries][otel-java-supported-libraries]), and the upstream OpenTelemetry instrumentations of winston,
pino, and bunyan for Node.js send their logs to the OpenTelemetry Logs SDK by default ([winston][otel-js-winston],
[pino][otel-js-pino], [bunyan][otel-js-bunyan]). An application on the upstream OpenTelemetry SDKs can then export all
its logs over OTLP, and collecting its standard output is unnecessary, or sends the same logs twice. Applications
migrated from the upstream OpenTelemetry SDKs often have no collection of the standard output for this reason. After
the migration to the DDOT SDKs, their logs stop reaching Datadog until a Datadog Agent, or an OpenTelemetry Collector
that tails the logs, collects the standard output.

Add a Datadog Agent service that collects the container logs,
with the same `DD_HOSTNAME` as the DDOT Collector, and point `DD_AGENT_HOST` of the SDKs at it
([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)). It also collects the container metrics, and
serves the Datadog-specific features of the SDKs, such as Remote Configuration. For example:

```yaml
services:
  dd-agent:
    image: gcr.io/datadoghq/agent:7.87.0 # same version as the DDOT Collector
    restart: always
    cgroup: host # the host cgroup namespace, for the container metrics on cgroup v2
    environment:
      DD_API_KEY: ${DD_API_KEY}
      DD_SITE: ${DD_SITE:-datadoghq.com}
      DD_ENV: ${DD_ENV:-production}
      DD_HOSTNAME: ${DD_HOSTNAME} # same as the ddot-collector service
      DD_LOGS_ENABLED: "true"
      DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "true"
      DD_CONTAINER_EXCLUDE_LOGS: "name:dd-agent"
      DD_APM_ENABLED: "true"
      DD_APM_NON_LOCAL_TRAFFIC: "true"
      DD_DOGSTATSD_NON_LOCAL_TRAFFIC: "true"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /proc/:/host/proc/:ro
      - /sys/fs/cgroup/:/host/sys/fs/cgroup:ro
```

The volumes and variables come from [Docker Agent][dd-docker-agent] and
[Docker log collection][dd-docker-logs]. `cgroup: host` is the Compose equivalent of the `--cgroupns host` option of
[Docker Agent][dd-docker-agent]: without it, on cgroup v2, the Datadog Agent logs `Usage of cgroupv2 detected but the
Agent does not seem to run in host cgroup namespace`, observed with `gcr.io/datadoghq/agent:7.86.0` (2026-12-16).

**When this Datadog Agent also receives OTLP,** add `pid: host` to its service, as in the `docker run` command of
[Docker Agent][dd-docker-agent]. In `compose.yaml`, add these keys to the `dd-agent` service above:

```yaml
services:
  dd-agent:
    pid: host # the OTLP receiver doesn't start without it when /proc is mounted
    environment:
      DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT: 0.0.0.0:4318
      DD_OTLP_CONFIG_LOGS_ENABLED: "true" # OTLP logs are off by default
```

With `/proc` mounted and without `pid: host`, the OTLP receiver doesn't start, and the Datadog Agent only logs `failed to
register process metrics: process does not exist`
([datadog-agent#32947](https://github.com/DataDog/datadog-agent/issues/32947)). Observed on 2027-01-01 with 7.80.0,
7.85.5, and 7.87.0. `pid: host` gives the container a view of the processes of the host. When a policy forbids it, use
another workaround that Datadog documents ([OTLP ingest in the Datadog Agent][dd-otlp-ingest]). With it, the Datadog
Agent sees only the processes of its own container:

```yaml
services:
  dd-agent:
    environment:
      HOST_PROC: /proc # instead of pid: host
      DD_OTLP_CONFIG_RECEIVER_PROTOCOLS_HTTP_ENDPOINT: 0.0.0.0:4318
      DD_OTLP_CONFIG_LOGS_ENABLED: "true" # OTLP logs are off by default
```

Both start the receiver with 7.87.0. With `HOST_PROC=/proc`, the system metrics (CPU, memory, load, disk, I/O, and
network) and the container metrics keep the same series as with `pid: host`, but the process collection of the
Datadog Agent returned 14 processes instead of 171. Don't use it when the user relies on the processes of the host in
Datadog. Compared on 2027-01-01 with the checks of `gcr.io/datadoghq/agent:7.87.0`, in Docker on one Linux virtual
machine. Keep the `/proc` mount: without it, the receiver starts, but the host network metrics and the processes are
missing.

Check `agent status` in the container: the `OTLP` section must show
`Collector status: Running`. `Status: Enabled` only means that the receiver is configured. Remove `HOST_PROC` once the
issue is fixed in the version that you use. Keep `pid: host`, which Datadog's `docker run` command includes.

To tag the container logs with the service identity, set the Docker labels of
Unified Service Tagging on each service, `com.datadoghq.tags.service`, `com.datadoghq.tags.env`, and
`com.datadoghq.tags.version`, from the same variables as `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`
([Unified Service Tagging][dd-ust-docker]). For example, for the `ads` service of the service identity example above:

```yaml
services:
  ads:
    labels:
      com.datadoghq.tags.service: store-ads
      com.datadoghq.tags.env: ${DD_ENV:-production}
      com.datadoghq.tags.version: ${DD_VERSION_ADS:-1.0.0}
    environment:
      OTEL_SERVICE_NAME: store-ads
      OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=${DD_ENV:-production},service.version=${DD_VERSION_ADS:-1.0.0}
```

These labels also name the service on the logs that another log-collection component of the same Docker host sends, when
it reads them. When each line arrives twice, look for a second log-collection component, such as the OpenTelemetry
Collector or the Datadog Agent of another project (observed on 2027-01-01 with an OpenTelemetry Collector).

Keep the logs in JSON with the trace and span IDs, so that they link to
their traces ([S-10](#s-10-send-each-log-line-to-datadog-once)). Tested with the AWS retail store sample application
in Docker Compose (2026-12-14), with `datadog/ddot-collector:7.86.0` and `gcr.io/datadoghq/agent:7.86.0`.

**Collect them with the DDOT Collector.** To stay closest to the `daemon` OpenTelemetry
Collector of Kubernetes, which tails the pod logs ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)),
the DDOT Collector service can collect the container logs, the container metrics, and the host metrics itself. The
Datadog Agent then only serves the Datadog-specific features of the SDKs
([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), such as Remote Configuration and the DogStatsD
metrics. Tested with the AWS retail store sample application in Docker
Compose (2026-12-16), with `datadog/ddot-collector:7.86.0` and `gcr.io/datadoghq/agent:7.86.0`: traces, container
logs with their trace IDs, and container and host metrics reached Datadog.

**Prerequisite:** the `file_log` receivers read the files of Docker's `json-file` logging driver, the default, under
`/var/lib/docker/containers`. Check the logging driver of each service,
`docker inspect -f '{{.HostConfig.LogConfig.Type}}' <container>`, and the Docker root directory,
`docker info -f '{{.DockerRootDir}}'`. When a service uses another logging driver, such as `local` or `journald`,
the receivers can't read its logs: collect the container logs with a Datadog Agent instead of this option, which
turns its collection off (**Keep the Datadog Agent's collection** and **When the application has no Datadog Agent**
above). When the Docker root directory isn't `/var/lib/docker`, mount its `containers` folder and adapt the
`include` path.

**Existing log exclusions:** with `DD_LOGS_ENABLED: "false"`, the Datadog Agent's container filters no longer apply,
and the `receiver_creator/logs` rules below collect the logs of every running container. Before the switch, list the
filters of the `dd-agent` service that apply to logs ([container discovery management][dd-container-discovery]):
`DD_CONTAINER_EXCLUDE_LOGS`, `DD_CONTAINER_EXCLUDE`, `DD_CONTAINER_INCLUDE_LOGS`, `DD_CONTAINER_INCLUDE`, and the
`DD_CEL_WORKLOAD_EXCLUDE` rules whose `products` contain `logs` or `global`. Each filter is a space-separated list of
unanchored regular expressions on `name:` or `image:`, and an inclusion takes precedence over an exclusion. Translate
each filter into a clause that you append to the rules of both `file_log/ust` and `file_log/other`, so that the
DDOT Collector skips the same containers. In the rules, `name` is the container name without its leading `/`,
`image` is the image name without its tag, and `tag` is the image tag ([receiver_creator][otel-receiver-creator], and
the [Docker observer source][otel-docker-observer-endpoint]). The Datadog Agent matches `image:` against the full
image name with its tag, so match `image + ":" + tag`. For example, for
`DD_CONTAINER_EXCLUDE_LOGS: "name:dd-agent image:^redis:"` and `DD_CONTAINER_INCLUDE_LOGS: "name:^cache-audit$"`:

```yaml
      file_log/ust:
        rule: >-
          type == "container" && port == 0 && labels["com.datadoghq.tags.service"] != "" &&
          (name matches "^cache-audit$" || !(name matches "dd-agent" || (image + ":" + tag) matches "^redis:"))
      file_log/other:
        rule: >-
          type == "container" && port == 0 && labels["com.datadoghq.tags.service"] == "" &&
          (name matches "^cache-audit$" || !(name matches "dd-agent" || (image + ":" + tag) matches "^redis:"))
```

Keep each excluded container excluded, in particular the containers whose SDK exports logs over OTLP: the
`file_log` receivers would send their logs a second time
([S-10](#s-10-send-each-log-line-to-datadog-once)). When a filter can't be translated into these rules, such as a
`DD_CEL_WORKLOAD_EXCLUDE` rule on fields that the Docker observer doesn't expose, keep the Datadog Agent's log
collection instead (**Keep the Datadog Agent's collection** above).

**Opt-in log collection:** when the `dd-agent` service doesn't set `DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "true"`,
the Datadog Agent collects only the logs of the containers that have a log configuration, such as a
`com.datadoghq.ad.logs` label: "If `container_collect_all` is not enabled, you need to individually enable log
collection per container with autodiscovery based configurations"
([container log collection troubleshooting][dd-container-collect-all]). The rules above cover every running
container. Add the same selection to the rules of both `file_log/ust` and `file_log/other`:

```yaml
      file_log/ust:
        rule: >-
          type == "container" && port == 0 && labels["com.datadoghq.tags.service"] != "" &&
          labels["com.datadoghq.ad.logs"] != ""
      file_log/other:
        rule: >-
          type == "container" && port == 0 && labels["com.datadoghq.tags.service"] == "" &&
          labels["com.datadoghq.ad.logs"] != ""
```

When a log configuration doesn't come from a container label, such as a configuration file mounted in the `dd-agent`
service, list its containers by name in the rules instead, `(name matches "^<container>$" || ...)`. List the
containers whose logs the Datadog Agent collects with `docker compose exec dd-agent agent status`, in its **Logs
Agent** section, and check that the DDOT Collector reads the same containers after the switch.

**Log processing rules:** with `DD_LOGS_ENABLED: "false"`, the Datadog Agent no longer applies its log processing
rules: `DD_LOGS_CONFIG_PROCESSING_RULES`, for all the containers, and the `log_processing_rules` of a
`com.datadoghq.ad.logs` label, for one container ([advanced log collection][dd-advanced-log-collection]). The logs
that these rules dropped or masked then reach Datadog unchanged. Translate each rule into a processor of the `logs`
pipeline, after `resource/global`, and check its result before the switch. `receiver_creator` sets the
`container.name` resource attribute of the container logs ([receiver_creator][otel-receiver-creator-attributes]), so
the conditions can select one container, and leave the OTLP logs of the applications unchanged:

```yaml
processors:
  # exclude_at_match and include_at_match: the filter processor drops the logs that match its conditions
  filter/dd_processing_rules:
    error_mode: ignore
    log_conditions:
      # exclude_at_match of the cart container
      - resource.attributes["container.name"] == "cart" and IsMatch(log.body, "GET /health")
      # include_at_match of the ui container: drop the other lines
      - resource.attributes["container.name"] == "ui" and not IsMatch(log.body, "ERROR|WARN")
  # mask_sequences: replace_pattern with the pattern and the replacement of the rule
  transform/dd_processing_rules:
    error_mode: ignore
    log_statements:
      # mask_sequences of DD_LOGS_CONFIG_PROCESSING_RULES, for all the containers
      - replace_pattern(log.body, "\\d{4}-\\d{4}-\\d{4}-(\\d{4})", "XXXX-XXXX-XXXX-$$1")
        where resource.attributes["container.name"] != nil
service:
  pipelines:
    logs:
      receivers: [otlp, receiver_creator/logs]
      processors: [resource/global, filter/dd_processing_rules, transform/dd_processing_rules]
      exporters: [datadog/exporter]
```

The configuration syntax is in the [filter processor][otel-filter-processor-v0163] and the
[transform processor][otel-transform-processor-v0163] documentation. In the replacement, `$$1` stands for the first
capture group: "when using OTTL within the collector's configuration file, `$` must be escaped to `$$`"
([`replace_pattern`][otel-ottl-replace-pattern]). When a rule can't be translated, keep the Datadog Agent's log
collection (**Keep the Datadog Agent's collection** above). The rules and processors of these examples pass
`otelcol-contrib validate` of the upstream OpenTelemetry Collector Contrib 0.164.0 (2026-12-17), but weren't tested
on logs.

A `multi_line` rule becomes a `recombine` operator in the `operators` of a `file_log` receiver, with
`is_first_entry` set to the rule's pattern, anchored at the start of the body with `^`
([recombine operator][otel-recombine-operator]). A rule of a `com.datadoghq.ad.logs` label applies to one container:
give that container its own `file_log` receiver in `receiver_creator/logs`, and add
`&& !(name matches "^<container>$")` to the rules of `file_log/ust` and `file_log/other`, so that only one receiver
reads its file. For example, for this rule of the [advanced log collection][dd-advanced-log-collection]
documentation:

```json
{
  "type": "multi_line",
  "name": "new_log_start_with_date",
  "pattern": "\\d{4}-(0?[1-9]|1[012])-(0?[1-9]|[12][0-9]|3[01])"
}
```

Add this receiver to `ddot-collector/config.yaml`:

```yaml
receivers:
  receiver_creator/logs:
    receivers:
      # The container with the multi_line rule. Add && !(name matches "^<container>$") to the rules of file_log/ust
      # and file_log/other
      file_log/multi_line:
        rule: type == "container" && port == 0 && name matches "^<container>$"
        config:
          include:
            - /var/lib/docker/containers/`container_id`/`container_id`-json.log
          start_at: beginning
          storage: file_storage
          include_file_path: false
          operators:
            - type: container
              id: container-parser
              format: docker
              add_metadata_from_filepath: false
            # The multi_line rule: an event starts with a date, and the other lines, such as the frames of a stack
            # trace, join the event before them. The docker format keeps the final newline of each line in the
            # body, so combine_with is empty. Per stream, since stdout and stderr share the file
            - type: recombine
              id: multi-line-recombine
              combine_field: body
              combine_with: ""
              is_first_entry: 'body matches "^\\d{4}-(0?[1-9]|1[012])-(0?[1-9]|[12][0-9]|3[01])"'
              source_identifier: attributes["log.iostream"]
              max_log_size: 102400
        # The resource_attributes of file_log/ust
        resource_attributes:
          service.name: '`labels["com.datadoghq.tags.service"]`'
          service.version: '`labels["com.datadoghq.tags.version"]`'
          deployment.environment.name: '`labels["com.datadoghq.tags.env"]`'
          datadog.log.source: '`labels["resource.opentelemetry.io/datadog.log.source"]`'
```

With the `recombine` operator of Docker's partial lines
([S-10](#s-10-send-each-log-line-to-datadog-once)), put that one first, so that this one gets whole lines.
Tested on 2026-12-17 with the upstream OpenTelemetry Collector Contrib 0.164.0, its `docker_observer`, and Docker
Engine 29.9.2: a container printed a dated line followed by a Java stack trace of three lines, and the `debug`
exporter got them as one log, with single newlines, and the next dated line as another log.

Add these settings to the `ddot-collector` service, and reduce the log and container collection of the `dd-agent`
service:

```yaml
services:
  ddot-collector:
    volumes:
      - ./ddot-collector/config.yaml:/etc/otelcol/config.yaml:ro
      # Container discovery and metrics, container logs, and host metrics
      - /var/run/docker.sock:/var/run/docker.sock:ro
      - /var/lib/docker/containers:/var/lib/docker/containers:ro
      - /proc:/hostfs/proc:ro
      - /sys:/hostfs/sys:ro
      - /:/hostfs:ro
      # Read positions of the container logs
      - ddot-collector-storage:/var/lib/otelcol/file_storage
  dd-agent:
    environment:
      # The DDOT Collector collects the container logs and metrics. Keep the Docker socket of the dd-agent service:
      # the Datadog Agent still tags the DogStatsD metrics with their container.
      DD_LOGS_ENABLED: "false"
      # Live Debugger requires DD_LOGS_ENABLED: "true" or this override, as on Kubernetes (A-03)
      DD_APM_DEBUGGER_LOGS_ENABLED_OVERRIDE: "true"
      # Also stops the Autodiscovery checks of these containers: see "Integration checks" below
      DD_CONTAINER_EXCLUDE_METRICS: "name:.*"
      # The containers whose Autodiscovery checks stay, such as Database Monitoring of a database:
      # DD_CONTAINER_INCLUDE_METRICS: "name:^<container>$ name:^<container>$"
      # Only when the user doesn't use Live Processes: the DDOT Collector has no equivalent, and the processes
      # scraper of host_metrics only counts the processes (A-01). Otherwise, leave the existing setting unchanged.
      DD_PROCESS_CONFIG_PROCESS_COLLECTION_ENABLED: "false"
volumes:
  ddot-collector-storage:
```

**Integration checks:** the Datadog Agent doesn't run the Autodiscovery checks of the containers that
`DD_CONTAINER_EXCLUDE_METRICS` excludes, such as the Redis or PostgreSQL checks and Database Monitoring
([container discovery management][dd-container-discovery]: "Any containers restricted from metric collection are also
restricted for any Autodiscovery-based Agent integrations"). `docker_stats` and `host_metrics` don't replace these
checks. Before you set `DD_CONTAINER_EXCLUDE_METRICS`, list the checks that the Datadog Agent runs on containers:

```shell
docker compose exec dd-agent agent configcheck
```

Look for the `com.datadoghq.ad.checks` labels in the Compose files too, and for the `auto_conf.yaml` checks that the
Datadog Agent schedules from the image name, such as `redisdb` and `postgres`. Keep each container that has a check in
`DD_CONTAINER_INCLUDE_METRICS`: inclusion takes precedence over exclusion, so the Datadog Agent keeps its checks. The
Datadog Agent then also sends the generic container metrics of these containers, which `docker_stats` sends too. When
most containers have a check, list instead in `DD_CONTAINER_EXCLUDE_METRICS` only the containers without one, such as
`name:^ui$ name:^cart$`. After the switch, check that the metrics of each integration still reach Datadog.

And these components to `ddot-collector/config.yaml`, next to those of
[Configure the DDOT Collector service](#configure-the-ddot-collector-service):

```yaml
receivers:
  # One file_log receiver per running container, discovered through the Docker socket
  receiver_creator/logs:
    watch_observers: [docker_observer]
    receivers:
      # The services with the Docker labels of Unified Service Tagging. port == 0: the port-less endpoint of
      # include_all_containers, one per container.
      file_log/ust:
        rule: type == "container" && port == 0 && labels["com.datadoghq.tags.service"] != ""
        config: &file_log
          include:
            - /var/lib/docker/containers/`container_id`/`container_id`-json.log
          # From the start of each file, with the read positions in file_storage
          start_at: beginning
          storage: file_storage
          include_file_path: false
          operators:
            # Docker's json-file format: the log line, its stream, and its time
            - type: container
              id: container-parser
              format: docker
              add_metadata_from_filepath: false
        resource_attributes:
          # A missing label is an empty string
          service.name: '`labels["com.datadoghq.tags.service"]`'
          service.version: '`labels["com.datadoghq.tags.version"]`'
          deployment.environment.name: '`labels["com.datadoghq.tags.env"]`'
          # Selects the Datadog log integration pipeline, from the same label as the Kubernetes pod annotation (C-03).
          # Without the label, the logs get source:otlp_log_ingestion
          datadog.log.source: '`labels["resource.opentelemetry.io/datadog.log.source"]`'
      # The other containers, such as the databases, named after their image
      file_log/other:
        rule: type == "container" && port == 0 && labels["com.datadoghq.tags.service"] == ""
        config: *file_log
        resource_attributes:
          service.name: '`image`'
          datadog.log.source: '`labels["resource.opentelemetry.io/datadog.log.source"]`'
  docker_stats:
    endpoint: unix:///var/run/docker.sock
  host_metrics:
    root_path: /hostfs
    scrapers:
      cpu: {}
      disk: {}
      filesystem:
        exclude_mount_points:
          mount_points: [/dev/*, /proc/*, /sys/*, /run/*, /var/lib/docker/*, /hostfs/proc/*, /hostfs/sys/*]
          match_type: regexp
        exclude_fs_types:
          fs_types: [autofs, binfmt_misc, bpf, cgroup2, configfs, debugfs, devpts, devtmpfs, fusectl, hugetlbfs, iso9660, mqueue, nsfs, overlay, proc, procfs, pstore, rpc_pipefs, securityfs, selinuxfs, squashfs, sysfs, tracefs]
          match_type: strict
      load: {}
      memory: {}
      paging: {}
      processes: {}
extensions:
  docker_observer:
    endpoint: unix:///var/run/docker.sock
    include_all_containers: true
  file_storage:
    directory: /var/lib/otelcol/file_storage
    create_directory: true
service:
  extensions: [health_check, datadog, docker_observer, file_storage]
  pipelines:
    metrics:
      receivers: [otlp, docker_stats, host_metrics]
      # docker_stats and host_metrics send cumulative metrics: cumulative_to_delta after them (C-06)
      processors: [resource/global, cumulative_to_delta]
      exporters: [datadog/exporter]
    logs:
      receivers: [otlp, receiver_creator/logs]
      processors: [resource/global]
      exporters: [datadog/exporter]
```

Source: the tested configuration, [`src/app/otel-collector-config.yml`][retail-store-compose-dry-run]. Check these
points:

- **`include_all_containers`:** without it, `docker_observer` creates one endpoint per exposed port, and a container
  with several ports, such as OpenSearch with 9200 and 9600, gets one `file_log` receiver per port, each reading the
  same file. The option gives one endpoint per container, without a port. It was added in
  [opentelemetry-collector-contrib#48252](https://github.com/open-telemetry/opentelemetry-collector-contrib/pull/48252)
  (2026-05), and `datadog/ddot-collector:7.86.0` has `docker_observer` v0.163.0. With the upstream OpenTelemetry
  Collector Contrib, check its version.
- **`start_at: beginning` with `file_storage`:** `receiver_creator` starts the `file_log` receiver of a new container
  after the container has started. With `start_at: end`, the first lines of the container are lost, such as the
  startup logs of a Spring Boot application. `file_storage` keeps the read positions in a volume, so that a restart of
  the DDOT Collector neither reads the files again nor skips lines, as the `logsCollection` preset of the
  OpenTelemetry Collector Helm chart does with `storeCheckpoints`. The read position of a file is stored with the
  endpoint of its container: a container that restarts with another IP address is read again from the beginning.
- **First start, when the Datadog Agent collected the logs:** the `ddot-collector-storage` volume has no read
  positions yet, so `start_at: beginning` reads each existing log file from its start, including the lines that the
  Datadog Agent already sent. The stored read positions only take effect after this first start: they "allow the
  receiver to pick up where it left off in the case of a collector restart"
  ([File Log Receiver][otel-filelog-receiver]), and `start_at` applies only to the files without one. The services
  that you switch to the DDOT SDK don't replay: Compose recreates their containers when their `environment` changes,
  and the new containers get new log files. For the other containers, such as the databases, cut over in this order:
  1. Start the DDOT Collector the first time with `start_at: end`, while the Datadog Agent still collects the logs.
  2. Once the DDOT Collector reads the logs, turn off the Datadog Agent's log collection, `DD_LOGS_ENABLED: "false"`.
  3. Set `start_at: beginning`, and restart the DDOT Collector: it resumes the existing files from their stored read
     positions, and reads the files of the containers created later from their start.

  The lines written between steps 1 and 2 reach Datadog twice. This procedure wasn't tested in the dry run.
- **`datadog.log.source`:** the Datadog Agent sets the `source` log tag from the image name, but the container logs
  that the DDOT Collector reads get `source:otlp_log_ingestion`, so no integration pipeline parses them. Set the
  `resource.opentelemetry.io/datadog.log.source` label on each Compose service whose logs an integration pipeline
  parses, with the same value as the pod annotation of
  [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs): the language of an application, or
  the middleware, such as `postgresql`. Docker doesn't interpret this label: the `receiver_creator` rules of the
  example copy it to the `datadog.log.source` resource attribute, which Datadog maps to the `source` log tag. When a
  service has a Datadog `com.datadoghq.ad.logs` label with a `source`, such as `'[{"source": "java"}]'`, add this label
  with the same value: it's the OpenTelemetry equivalent.

  ```yaml
  services:
    ads:
      labels:
        resource.opentelemetry.io/datadog.log.source: java
  ```

- **JSON logs:** the `container` operator only parses the Docker format, so a JSON log line reaches Datadog as the log
  body, and Datadog parses it, as it does for the Datadog Agent. The integration pipeline then maps the field names of
  the formats it knows: the Java pipeline maps those of the Logstash JSON encoder (`level`, `logger_name`,
  `thread_name`, `stack_trace`), which Spring Boot structured logging writes with
  `logging.structured.format.console=logstash`. It doesn't map the ECS format of
  `logging.structured.format.console=ecs` yet (OTEL-3528): the status stays `info` whatever `log.level` says, and
  `log.logger` and `error.stack_trace` aren't remapped. For ECS logs, switch the application to the Logstash format,
  add a custom pipeline in Datadog for `log.level`, `log.logger`, and `error.stack_trace`, or parse them in the DDOT
  Collector with `json_parser` and `move` operators. The custom pipeline and the operators are workarounds
  ([instructions for coding agents](#instructions-for-coding-agents), step 7): once OTEL-3528 is fixed, check the
  mapping of an ECS line again, and remove them when the Java pipeline maps `log.level`, `log.logger`, and
  `error.stack_trace` itself. Switching to the Logstash format isn't a workaround: keep it. Observed on 2026-12-16
  with `datadog/ddot-collector:7.86.0` and `datadog.log.source=java`, with one line of each format.
- **Operator expressions:** when you add operators, in their `if` expressions, the optional index `?[...]` doesn't
  parse: write `attributes["a"] != nil and attributes["a"]["b"] != nil`, or the optional field `?.b`. A wrong
  expression stops the `file_log` receivers: the first `startReceiver` error of `receiver_creator/logs` says
  `failed to compile expression`, and no container log reaches Datadog.
- **Log rotation:** the `include` path reads only the active file, `<container_id>-json.log`. The `json-file` logging
  driver rotates it only when the service sets the `max-size` logging option: `max-size` is unlimited by default
  ([JSON File logging driver][docker-json-file]). The `file_log` receiver follows a rotation while it runs, but a
  rotated file that no longer matches `include` isn't discovered again after a restart
  ([File Log Receiver, Log Rotation][otel-filelog-rotation]). With rotation, the lines that Docker rotates into
  `<container_id>-json.log.1` while the DDOT Collector is stopped stay unread, and the Datadog Agent no longer collects
  them. Keep the DDOT Collector's downtime short, and keep `max-size` large enough for that downtime. To read the
  rotated files too, end the `include` path with `-json.log*`, and add `compression: auto` when the service sets
  `compress: "true"`. Then, at the first start, the DDOT Collector also reads the retained rotated files from the
  beginning, which the Datadog Agent already sent. This variant wasn't tested in the dry run.
- **Host network metrics:** the `network` scraper of `host_metrics` reads the network interfaces of the network
  namespace of the DDOT Collector's process, and mounting the host's `/proc` doesn't change it. In a bridge-networked
  Compose service, it would report the interfaces of the DDOT Collector container, so the example leaves it out. The
  Datadog Agent's network check, or `network_mode: host` on the `ddot-collector` service, gives the host's network
  metrics; with `network_mode: host`, the services reach the DDOT Collector through the host's address instead of
  its service name.
- **A Kubernetes cluster on the same Docker engine:** on a workstation where Kubernetes runs its containers on the
  Docker engine of the Compose application, such as Rancher Desktop with the `dockerd (moby)` runtime, the containers of
  the pods appear as `k8s_*` in `docker ps`. The cluster's own collection already covers them. Otherwise, their logs and
  metrics get the environment of the application. Observed on 2026-12-16. Leave them out in
  `ddot-collector/config.yaml`: add `!(name matches "^k8s_")` to the `rule` of each `receiver_creator/logs` receiver,
  and a `filter` processor first in the metrics pipeline, for the `docker_stats` metrics ([filter
  processor][otel-filter-processor]). Source: [`src/app/otel-collector-config.yml`][retail-store-compose-dry-run].

  ```yaml
  receivers:
    receiver_creator/logs:
      receivers:
        file_log/ust:
          rule: type == "container" && port == 0 && !(name matches "^k8s_") && labels["com.datadoghq.tags.service"] != ""
        file_log/other:
          rule: type == "container" && port == 0 && !(name matches "^k8s_") && labels["com.datadoghq.tags.service"] == ""
  processors:
    filter/k8s_containers:
      error_mode: ignore
      metrics:
        metric:
          - IsMatch(resource.attributes["container.name"], "^k8s_")
  service:
    pipelines:
      metrics:
        processors: [filter/k8s_containers, resource/global, cumulative_to_delta]
  ```

- **Service names of the container logs:** without the Docker labels of Unified Service Tagging, or `DD_SERVICE`,
  the Datadog Agent names the container logs after the image, and the `file_log/other` rule of the example does the
  same.

### Roll out and roll back in Docker Compose

Put the DDOT Collector service and the DDOT SDK variables of the migrated services in an override file, for example
`docker-compose.ddot.yml`, and start the application with `docker compose -f docker-compose.yml -f
docker-compose.ddot.yml up -d`. Compose merges the same service from both files ([Merge Compose
files][docker-compose-merge]): `environment` and `labels` merge key by key, `command`, `entrypoint`, and `image` are
replaced, `ports` and `depends_on` add to those of the base file, and `volumes` merge by mount path in the container.
Put in the override file only what changes. To roll back, start the application without the override file: the DDOT
SDK is a configuration of the Datadog SDK, which then sends its telemetry to the Datadog Agent again
([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

When the repository already has a Compose file for the observability services, for example an overlay that its CI
applies, edit that file instead, so that the observability configuration stays in one file, and roll back by reverting
the commit. When an existing OpenTelemetry Collector service publishes the OTLP ports on the host, for example
`4318:4318`, the DDOT Collector can't publish the same ports while it runs: `docker compose up` fails with
`Bind for 0.0.0.0:4318 failed: port is already allocated`. Keep the old OpenTelemetry Collector until the last service
is switched, start the DDOT Collector without published ports, point the services at it by its service name, and
publish its ports once the old OpenTelemetry Collector is removed. Observed with the AWS retail store sample
application (2026-12-16). Because `ports` add to those of the base file, removing them needs the `!reset` tag of
Compose ([Merge Compose files][docker-compose-merge]), in a temporary file passed last:

```yaml
# Temporary: the old OpenTelemetry Collector still publishes the OTLP ports
services:
  ddot-collector:
    ports: !reset []
```

Restart one service at a time, and expect its callers to fail while it restarts: a caller that doesn't handle the error
can crash, and stays down without a `restart` policy. After each service, check that all the services still run, with
`docker compose ps`, and that a request through the front service succeeds, before you go on.

Once the last service is switched, remove the old OpenTelemetry Collector service from the Compose files, and start
the DDOT Collector without the temporary file, for example with
`docker compose -f docker-compose.yml -f docker-compose.ddot.yml up -d --remove-orphans ddot-collector`.

### Verify in Docker Compose

Check the effective environment of a container with the command below, which hides the API key, and the startup
configuration line of the SDK in `docker compose logs <service>`. A distroless image has no `env` command: replace the
first command with `docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' <container>`, and keep the two
filters.

```sh
docker compose exec <service> env | grep -E '^(DD|OTEL)_' \
  | sed -E 's/((KEY|TOKEN|SECRET|PASSWORD|HEADERS)[^=]*)=.*/\1=<redacted>/'
```

Then follow [Verify and report](#verify-and-report). The Kubernetes items of that section don't apply.

When the DDOT Collector collects the container logs, its logger samples repeated messages, so it prints only the first
`starting receiver` lines, about ten: count the open log files of its process instead, with
`docker exec <ddot-collector container> sh -c 'ls -l /proc/[0-9]*/fd' | grep -c json.log`. Every log that the DDOT
Collector reads has the `otel.scope.name` of the `file_log` receiver, which ends with `receiver/filelogreceiver`, the
Go package of `file_log`, so a check of the OTLP log copies ([S-10](#s-10-send-each-log-line-to-datadog-once)) on
`@otel.scope.name:*` must leave this scope out, for example with `-@otel.scope.name:*filelogreceiver`.

## Target architecture

![Deployment architecture: the OpenTelemetry Kube Stack Helm chart deploys the DDOT SDKs, the OpenTelemetry Collectors, and the DDOT Full-Host Profiler, next to a Datadog Agent acting as an enabler of the DDOT SDKs][architecture]

After the changes in this guide:

- **OpenTelemetry Collectors** collect the Kubernetes and application telemetry and export it to Datadog. A
  `daemon` OpenTelemetry Collector (DaemonSet) receives the applications' OTLP traces, metrics, and logs, and collects node-scope
  telemetry, including the telemetry of the middleware running on its node. A `cluster` OpenTelemetry Collector (single-replica Deployment) collects cluster-scope telemetry.
- **The OpenTelemetry Operator** injects the DDOT SDKs into annotated workloads through an `Instrumentation` custom
  resource, and points them at the `daemon` OpenTelemetry Collector.
- **The DDOT SDKs** export OTLP to the `daemon` OpenTelemetry Collector.
- **The Datadog Agent** only acts as an **enabler of the DDOT SDKs**: it enables their Datadog-specific features, such
  as Live Debugger, Dynamic Instrumentation, Remote Configuration of head sampling, or Feature Flag Management. It
  doesn't collect the Kubernetes telemetry or instrument the applications, so its overlapping features are disabled.

With the upstream OpenTelemetry Collector Contrib and upstream OpenTelemetry SDKs, the reference configuration is
`upstream/values.yaml`:

- **OpenTelemetry Collectors** run the upstream OpenTelemetry Collector Contrib image, with the same `daemon` and
  `cluster` roles. They export to Datadog's OTLP intake
  ([C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter)), and compute the APM RED metrics with
  the `span_metrics` connector
  ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)).
- **The OpenTelemetry Operator** injects the upstream OpenTelemetry SDKs with its own images
  ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)), and points them at the
  `daemon` OpenTelemetry Collector.
- **No Datadog Agent** runs in the reference configuration. When the user keeps one, apply the
  [Datadog Agent rules](#datadog-agent-and-datadog-operator-rules) so that it doesn't collect the same telemetry.

For mixed choices, start from the reference configuration of the OpenTelemetry Collector choice: `values.yaml` for
the DDOT Collector, and `upstream/values.yaml` for an upstream OpenTelemetry Collector. The workloads whose SDK choice
differs from that reference configuration get a second `Instrumentation`: with the upstream OpenTelemetry images
([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)) next to `values.yaml`, or
with the DDOT SDK images and the DDOT SDK variables
([O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource),
[S-01](#s-01-enable-the-ddot-sdks)) next to `upstream/values.yaml`. Point each workload's annotation at its
`Instrumentation` (`<namespace>/<name>`). The export follows the OpenTelemetry Collector, whatever the SDKs
([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).

## OpenTelemetry Collector rules

These rules apply to the OpenTelemetry Collector configuration, whatever the way it's deployed. The paths refer to the
`opentelemetry-kube-stack` chart, where `defaultCRConfig` is merged into every OpenTelemetry Collector and `collectors.<name>`
configures one OpenTelemetry Collector.

### Chart version

The rules and [`values.yaml`][values] use the OpenTelemetry Kube Stack Helm chart 0.29.0 or later, the version that
the [`install`][install-script] script installs. Earlier versions need workarounds that the later versions make
unnecessary:

| Since chart version | Change | Workaround that the upgrade removes |
|---|---|---|
| 0.27.4 | The `kubernetesAttributes` preset extracts `container.id`. | `container.id` added to `k8s_attributes.extract.metadata` ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). |
| 0.28.0 | The `kubernetesAttributes` preset extracts `container.image.tags` instead of the deprecated `container.image.tag`. | A `k8s_attributes.extract.metadata` list that replaces the preset's list ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). |
| 0.29.0 | `resourceAttributesAction` sets the action of the `resource/global` processor. | A separate `resource` processor with `action: insert` for the default `deployment.environment.name`, with the entry removed from `resourceAttributes` ([C-11](#c-11-set-the-deployment-environment)). |

When the installed chart is older, the `CHART` column of `helm list` shows its version. Propose to upgrade it to the
version of the `install` script as a decision for the user. Read the chart's [upgrade notes][kube-stack-upgrading]
for the versions in between, then remove the workarounds of the table, and set `resourceAttributesAction: insert`.
Until the user approves the upgrade, keep the workarounds, and report the upgrade as `blocked`.

Expect these behaviors of Helm and of the `install` script. Observed in the Kubernetes dry runs of the `dd-apm` skills
(2026-12): the five runs on the AWS retail store sample application of
[datadog-labs/agent-skills#249][dd-apm-skills-249], and the Storedog runs of
[datadog-labs/agent-skills#257][dd-apm-skills-257], whose findings A-11 and A-17 cover the `[DEPRECATION]` notes and the
rollout of the OpenTelemetry Collector pods. Check these behaviors again when the chart or the `install` script changes.

- An installation made with an earlier release of the `install` script runs older values than [`values.yaml`][values],
  for example in the `env` of each language section of `instrumentation`: compare
  `helm get values <release> --namespace <namespace>` with `values.yaml` before adapting it.
- Running the `install` script again reverts the changes made to the components it deployed, such as a patch of the
  `DatadogAgent` for [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors): keep the
  adapted values and manifests in the repository, and apply them from there.
- `helm upgrade` can print `[DEPRECATION]` notes of the chart, such as
  `component "resourcedetection/env" has been renamed to "resource_detection/env"`, also when the values already use
  the new name. These notes are expected.
- `helm template` renders nothing for a value that the installed chart version doesn't support, with no error: check
  the rendered resources.
- `helm upgrade` of the chart can restart the OpenTelemetry Collector pods, also when only the `Instrumentation`
  changed.

### C-01: Export to Datadog with the Datadog exporter

- **Target:** the DDOT Collector. An upstream OpenTelemetry Collector exports with [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) instead, except on the
  `app.ddog-gov.com` and `us2.ddog-gov.com` sites, which have no OTLP intake.
- **Requirement:** a `datadog` exporter, with the API key and site read from a Kubernetes Secret.
- **Fix:**

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.env snippet-path=.env mode=subset sha=4265b637f893 -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.exporters["datadog/exporter"] snippet-path=.config.exporters["datadog/exporter"] mode=subset sha=34f7be239670 -->
  ```yaml
  env:
    - name: DD_API_KEY
      valueFrom:
        secretKeyRef: { name: datadog-secret, key: api-key }
    - name: DD_SITE
      valueFrom:
        secretKeyRef: { name: datadog-secret, key: dd-site, optional: true }
  config:
    exporters:
      datadog/exporter:
        api:
          key: ${env:DD_API_KEY}
          site: ${env:DD_SITE:-datadoghq.com}
  ```

- **Verify:** a `403` in the logs of the `datadog` exporter means that the API key is wrong, or belongs to another
  Datadog site than `DD_SITE`. With a wrong key, the OpenTelemetry Collectors only log the rejections.
  `GET https://api.<DD_SITE>/api/v1/validate`, with the key in the `DD-API-KEY` header, returns `200` for a valid key
  of that site, and `403` otherwise ([Validate API key][dd-api-validate]).
- **Conflicts:** keep the user's other exporters next to it, for example to export to another observability backend
  too. Write the exporter type of an OTLP/HTTP exporter, such as one to Jaeger, as `otlp_http`: `otlphttp` is
  its deprecated alias ([OTLP/HTTP exporter][otel-otlphttp-exporter]).

### C-02: Compute APM RED metrics with the Datadog connector, before any sampling

- **Target:** the DDOT Collector, with the Datadog exporter of C-01. An upstream OpenTelemetry Collector computes the
  APM RED metrics with [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) instead, except on the `ddog-gov.com` sites.
- **Requirement:** the traces received from the applications go through the `datadog` connector, which computes the APM
  RED metrics, then to a second traces pipeline that exports them. The connector also feeds the `metrics` pipeline.
- **Why:** the connector must see 100% of the traces for the APM metrics (requests, errors, latency) to be accurate.
- **Fix:**

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.collectors.daemon.config.connectors snippet-path=.connectors mode=subset sha=4d1d2d7b4ca1 -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.collectors.daemon.config.service.pipelines mode=adapted sha=49a13dd416a5 -->
  ```yaml
  connectors:
    datadog/connector: {}
  service:
    pipelines:
      traces:
        receivers: [otlp]
        exporters: [datadog/connector]
      traces/sampling:              # add sampling processors here, after the connector
        receivers: [datadog/connector]
        exporters: [datadog/exporter]
      metrics:
        receivers: [datadog/connector, otlp]
        exporters: [datadog/exporter]
  ```

- **Conflicts:** move any existing `tail_sampling` or `probabilistic_sampler` processor from the `traces` pipeline to
  `traces/sampling`. Exporters to other observability backends can stay in the `traces` pipeline.
- **Conflicts:** when the SDKs sample the traces, the connector only sees the sampled ones. It scales the APM RED
  metrics back up with the sampling probability in the W3C `tracestate` from Datadog Agent 7.82.0, for the DDOT
  Collector and the bundled DDOT Collector. The Datadog SDKs that export traces over OTLP don't get the sampling rates
  of the Datadog Agent, which come in its responses to the traces sent to port 8126, and can keep all the traces
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)): add the sampling processors here when the ingested volume
  must stay limited. Whether the connector scales the RED metrics for a sampling decision made by a Datadog SDK at the
  root of the trace isn't verified ([known gaps](#known-gaps)).
- **Conflicts:** remove `traces.span_name_as_resource_name: true` from an existing `datadog` connector configuration.
  With it, the connector names the RED metrics of the spans that have no `operation.name` attribute after their span
  name, while Datadog shows these spans with Datadog APM operation names such as `http.server.request`. The RED metrics and the
  spans then don't match, and the number of RED metric names grows with the URL paths and the database queries. For
  example, through the DDOT Collector bundled in Datadog Agent 7.86.0: `trace.GET_v1_shipping_modes.hits` for a Go
  HTTP server, `trace.GET_coupons.hits` for Django, and
  `trace.SELECT_MigrationId_ProductVersion_FROM_EFMigrationsHistory_ORDER_BY_MigrationId.hits` for a .NET database
  query. Without it, the RED metrics have the Datadog APM operation names, such as `trace.http.server.request.hits`. The DDOT
  SDK Java agent sets `operation.name`, so the setting only affects the other DDOT SDKs and the upstream OpenTelemetry
  SDKs.
- **Pair each connector with its exporter.** Every metrics pipeline that receives from the `datadog` connector must
  export to Datadog with the `datadog` exporter. The upstream `span_metrics` connector (formerly `spanmetrics`) only
  produces APM RED metrics when its metrics go to Datadog's OTLP intake through the OTLP HTTP exporter. This applies
  to the upstream OpenTelemetry Collector and to the DDOT Collector alike:

  | Connector | Exporter to Datadog | Result |
  |---|---|---|
  | `datadog` connector | `datadog` exporter | APM RED metrics (`trace.*`), included in APM. With the DDOT Collector (C-01, this rule) |
  | `span_metrics` connector | OTLP HTTP exporter, to `https://otlp.<DD_SITE>` | APM RED metrics (`trace.*`), included in APM. With an upstream OpenTelemetry Collector (C-15, C-16) |
  | `span_metrics` connector | `datadog` exporter | **Never:** the span metrics (`traces.span.metrics.*`) are charged as custom metrics, and no APM RED metrics are produced |
  | `datadog` connector | OTLP HTTP exporter | **Never:** no APM RED metrics, because only the `datadog` exporter handles the connector's output |

- **Conflicts:** when the existing configuration has a `span_metrics` connector, check where its metrics go:
  - **To Datadog through the `datadog` exporter:** remove that path, because it bills custom metrics and doesn't feed
    APM. With the DDOT Collector, the `datadog` connector of this rule replaces it. With an upstream OpenTelemetry
    Collector, export the connector's metrics with the OTLP HTTP exporter instead ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). Before the change, list
    the dashboards and monitors that query `traces.span.metrics.*` and tell the user: they move to the `trace.*`
    metrics.
  - **To Datadog through the OTLP HTTP exporter:** it already produces the APM RED metrics. With an upstream
    OpenTelemetry Collector, keep it, and apply [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) instead of this rule. With the DDOT Collector, replace it with
    the `datadog` connector of this rule and the `datadog` exporter, in the same change (step 4 of the fix of
    [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)). Never run both connectors on the same spans, because the RED metrics would be counted twice. Tell the
    user which option you chose.
  - **To another observability backend only**, for example through a Prometheus exporter: keep it.
- **Conflicts:** remove the `compute_stats=true` header from an OTLP HTTP exporter that sends the traces to Datadog
  once the `datadog` connector computes the RED metrics, or they're counted twice.
- **Conflicts:** when a DDOT SDK computes the APM RED metrics itself, it writes the `_dd.stats_computed=true`
  resource attribute on its OTLP traces, so that the `datadog` connector doesn't count the same requests again. The
  connector honors it from the DDOT Collector and the bundled DDOT Collector 7.84.0, and from the upstream OpenTelemetry
  Collector Contrib v0.165.0 ([datadog-agent#54280](https://github.com/DataDog/datadog-agent/pull/54280)). With an older
  `datadog` connector, or with the span metrics connector, which ignores the attribute, each request is counted twice.
  Keep `OTEL_TRACES_SPAN_METRICS_ENABLED=false` ([S-01](#s-01-enable-the-ddot-sdks)): it matters most for .NET and for
  `dd-trace-go` v2.11.x and v2.12.x, which compute these metrics by default with the variables that activate the DDOT
  SDKs.

### C-03: Enrich the telemetry with the resource attributes Datadog needs

- **Requirement:** the traces, metrics, and logs of a workload carry the same values of the following resource
  attributes: Datadog correlates the telemetry on them, and can't link the signals of a workload when they differ.
  `service.namespace` and `deployment.environment.name` are strongly recommended rather than required.

  | Resource attribute                                                                                                                                                                                                                   | Datadog use                                                                                           | Set by, in the reference configuration                                                                                                                                   |
  |--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
  | `service.name`                                                                                                                                                                                                                       | `service` tag, needed for any correlation                                                             | OpenTelemetry Operator and `k8s_attributes`, following the [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes]: annotations, labels, workload names      |
  | `service.namespace`                                                                                                                                                                                                                  | Groups the services of an application. Strongly recommended, not required                             | OpenTelemetry Operator and `k8s_attributes`, following the [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes]: annotations, Kubernetes namespace        |
  | `deployment.environment.name`                                                                                                                                                                                                        | `env` tag                                                                                             | OpenTelemetry Operator and `resourceAttributes` of the OpenTelemetry Kube Stack Helm chart ([C-11](#c-11-set-the-deployment-environment)): annotations, OpenTelemetry Collector pipeline             |
  | `service.version`                                                                                                                                                                                                                    | `version` tag                                                                                         | OpenTelemetry Operator and `k8s_attributes`, following the [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes]: annotations, labels, container image tag |
  | `container.id`                                                                                                                                                                                                                       | Links spans to the container metrics: without it, APM doesn't show the container metrics of a service | `k8s_attributes`: the `kubernetesAttributes` preset of the OpenTelemetry Kube Stack Helm chart extracts it since version 0.27.4 ([Chart version](#chart-version)). The SDK's container resource detector also sets it |
  | `host.name`                                                                                                                                                                                                                          | Links to the host metrics                                                                             | `resource/hostname`, from `k8s.node.name`                                                                                                                                |
  | `host.id`, `cloud.provider`, `cloud.account.id`                                                                                                                                                                                      | Datadog hostname of cloud hosts, cloud context                                                        | `resource_detection` with the cloud provider's detector                                                                                                                  |
  | `datadog.host.name`                                                                                                                                                                                                                  | Datadog hostname, when `host.id` can't be reliably discovered                                         | Not set in the reference as `k8s.cluster.name` is set when it can't be discovered                                                                                        |
  | `k8s.pod.name`                                                                                                                                                                                                                       | Links the pod and container views                                                                     | OpenTelemetry Operator and OpenTelemetry Operator, `k8s_attributes`                                                                                                      |
  | `k8s.container.name`                                                                                                                                                                                                                 | Container name displayed in Datadog                                                                   | OpenTelemetry Operator (`OTEL_RESOURCE_ATTRIBUTES`), `k8s_attributes` for the other workloads                                                                            |
  | `k8s.cluster.name`                                                                                                                                                                                                                   | Kubernetes Explorer, Kubernetes dashboards                                                            | `resource_detection` (EKS, GKE, AKS) or `resourceAttributes` ([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere))                                             |
  | `datadog.log.source`                                                                                                                                                                                                                 | `source` log tag, which selects the Datadog log integration pipeline                                  | `resource.opentelemetry.io/datadog.log.source` annotation, through `k8s_attributes`                                                                                      |
  | `k8s.namespace.name`, `k8s.node.name`, `k8s.pod.uid`, `k8s.deployment.name`, `k8s.replicaset.name`, `k8s.daemonset.name`, `k8s.statefulset.name`, `k8s.job.name`, `k8s.cronjob.name`, `container.image.name`, `container.image.tags` | Kubernetes context of the telemetry                                                                   | `k8s_attributes`                                                                                                                                                         |

- **Fix:** enrich the telemetry in the OpenTelemetry Collector with the `k8s_attributes` processor, in every pipeline that receives
  telemetry from the workloads, rather than setting these attributes by hand in each application:
  - with the OpenTelemetry Kube Stack Helm chart, `presets.kubernetesAttributes.enabled: true`. It extracts the
    attributes above, except `k8s.cluster.name`, and sets `otel_annotations: true`. Older chart versions don't
    extract `container.id` or `container.image.tags` ([Chart version](#chart-version));
  - otherwise, the `k8s_attributes` processor with its RBAC (`get`, `list`, and `watch` on pods, namespaces, and
    replica sets, and on nodes when you extract node metadata, such as `k8s.node.uid` or node labels), and the
    `metadata` to extract:

    <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.processors.k8s_attributes.extract.metadata snippet-path=.processors.k8s_attributes.extract.metadata mode=subset sha=4221395d5d6f -->
    <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.processors.k8s_attributes mode=adapted sha=179ff668cf20 -->
    ```yaml
    processors:
      k8s_attributes:
        passthrough: false
        filter:
          node_from_env_var: K8S_NODE_NAME   # on a DaemonSet: only watch the pods of its node
        extract:
          otel_annotations: true             # strongly recommended: resource.opentelemetry.io/<attribute> annotations
          metadata:
            - k8s.namespace.name
            - k8s.pod.name
            - k8s.pod.uid
            - k8s.node.name
            - k8s.deployment.name
            - k8s.replicaset.name
            - k8s.daemonset.name
            - k8s.statefulset.name
            - k8s.job.name
            - k8s.cronjob.name
            - k8s.container.name
            - container.id
            - container.image.name
            - container.image.tags
            - service.name
            - service.namespace
            - service.version
            - service.instance.id
        pod_association:
          - sources: [{ from: resource_attribute, name: k8s.pod.uid }]
          - sources: [{ from: resource_attribute, name: k8s.pod.ip }]
          - sources: [{ from: connection }]
    ```

- **Recommendations for the resource attributes on Kubernetes:**
  - **All attributes:** follow the OpenTelemetry [Specify resource attributes using Kubernetes
    annotations][otel-semconv-k8s-attributes] conventions, which `k8s_attributes` and the OpenTelemetry Operator
    implement.
  - **`k8s_attributes`:** strongly recommended, set `extract.otel_annotations: true`, so that the processor adds the
    `resource.opentelemetry.io/<attribute>` pod annotations to all the telemetry of the pod, including the container
    metrics and logs that the OpenTelemetry Collectors collect.
  - **`service.name` and `service.namespace`:** set them with the `resource.opentelemetry.io/service.name` and
    `resource.opentelemetry.io/service.namespace` annotations of the pod template:

    ```yaml
    spec:
      template:
        metadata:
          annotations:
            resource.opentelemetry.io/service.name: my-service
            resource.opentelemetry.io/service.namespace: my-application
    ```

  - **`service.version`:** rely on the [OpenTelemetry conventions][otel-semconv-k8s-attributes], which derive it from
    the container image tag: tag the images with the application version. The `app.kubernetes.io/version` pod label
    and the `resource.opentelemetry.io/service.version` pod annotation also work, but require a more sophisticated
    software delivery pipeline, which updates them on every release. With the annotation, a new image tag, such as
    `<release>-ddot`, doesn't change `service.version`: the tag becomes the version only when nothing else sets it.
  - **Middleware deployed by the charts of the application:** charts often give the middleware pods, such as a
    database, the `app.kubernetes.io/name` label of the application. `k8s_attributes` then gives them the
    application's `service.name`, and their logs show under the application. Set the
    `resource.opentelemetry.io/service.name` and `resource.opentelemetry.io/datadog.log.source` annotations on the
    middleware pods: keep an
    existing `tags.datadoghq.com/service` value, or name it `<workload>-<middleware>`, such as `catalog-mysql`, and
    take the source from the Datadog log pipeline of the middleware, such as `mysql`, or the language of the
    application when the middleware has none. With level 1 for APM only of
    [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes), no OpenTelemetry Collector reads these
    annotations. Adding them changes the pod template and restarts the middleware: a middleware with `emptyDir` or
    in-memory storage loses its data, and the applications that create their schema or queues only at startup fail
    until they restart. Roll out the middleware first. Observed in the Kubernetes dry runs of the `dd-apm` skills
    (2026-12): [cyrille-leclerc/retail-store-sample-app#2][retail-store-k8s-dry-run-2], and finding A-7 of
    [datadog-labs/agent-skills#257][dd-apm-skills-257].
  - **`deployment.environment.name`:** always set it in the pipelines of the `daemon` OpenTelemetry Collector, as a
    default, and also on the workloads, with the same value, whenever the deployment tooling can provide one value
    per environment: always for a new installation, and in a migration that already sets environment-specific values
    on the workloads ([C-11](#c-11-set-the-deployment-environment)).
  - **`k8s.node.name`:** set it with the `k8s_attributes` processor, from the pod the telemetry comes from.
  - **`datadog.log.source`:** set it with the `resource.opentelemetry.io/datadog.log.source` annotation of the pod
    template. Datadog maps this attribute to the `source` log tag, which activates the matching Datadog
    [log integration pipeline][dd-log-integration-pipelines], for example `java`, `go`, `python`, `nodejs`, `csharp`,
    `postgresql`, or `kafka`. Use the source of the integration pipeline that parses the logs of the container: the
    language of an application, or the middleware, such as a database or a message broker. When the pod template has
    Datadog `ad.datadoghq.com/<container name>.logs` annotations with a `source`, such as
    `'[{"source": "java"}]'`, and every container of the pod has one with the same `source`, add this annotation with
    the same value: it's the OpenTelemetry equivalent. A container without this annotation, such as a sidecar, gets
    another source from the Datadog Agent, for example the name of its image, so it counts as a different source.
    `k8s_attributes` with `extract.otel_annotations: true` adds the attribute to the logs that the SDKs export over
    OTLP and to the pod logs that the `daemon` OpenTelemetry Collector tails:

    ```yaml
    spec:
      template:
        metadata:
          annotations:
            resource.opentelemetry.io/datadog.log.source: java
    ```

    The OpenTelemetry Operator copies every `resource.opentelemetry.io/*` annotation of the workloads it instruments
    into `OTEL_RESOURCE_ATTRIBUTES`, including this one: the traces and metrics of the SDK then carry
    `datadog.log.source` too, which is harmless.

    **Conflicts:** in a pod whose containers have different log sources, such as a Java application and an nginx
    sidecar, don't add the annotation. `k8s_attributes` extracts the `resource.opentelemetry.io/*` annotations at pod
    scope ([`k8s_attributes` processor][otel-k8sattributes-annotations]), so every container of the pod would get the
    same source, and the logs of the others would get the wrong integration pipeline. Instead:
    - keep the Datadog Agent collecting the logs of these pods, with their `ad.datadoghq.com/<container name>.logs`
      annotations;
    - or set `datadog.log.source` per container in the `daemon` OpenTelemetry Collector, with a `transform` processor
      in its logs pipeline, after `k8s_attributes`, conditioned on `k8s.container.name` (not tested in this repository):

      ```yaml
      processors:
        transform/log_source:
          log_statements:
            - context: resource
              statements:
                - set(attributes["datadog.log.source"], "nginx") where attributes["k8s.namespace.name"] == "<namespace>" and attributes["k8s.container.name"] == "<container name>"
      ```

    For the logs that an SDK exports over OTLP, `datadog.log.source=<source>` in the `OTEL_RESOURCE_ATTRIBUTES` of the
    container also sets it per container: `k8s_attributes` doesn't overwrite an attribute that the telemetry already
    has.

  - **`host.id`, `cloud.provider`, and `cloud.account.id`:** set them whenever the OpenTelemetry Collector can discover them,
    typically with the `resource_detection` processor and the cloud provider's detector (`eks`, `aks`, `gke`...), so
    that Datadog attaches the telemetry to the right host
    ([hostname mapping][dd-hostname-mapping]). Check that the detector enables these attributes in its
    `resource_attributes`, and only set `host.id` on the telemetry of the OpenTelemetry Collector's own node, that is, in the
    `daemon` OpenTelemetry Collector behind a node-local Service ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)): not
    on the cluster-scope telemetry of the `cluster` OpenTelemetry Collector, which describes other nodes.
  - **On EKS:** enable these resource attributes of the `eks` detector, because several of them are disabled by default.
    The OpenTelemetry Kube Stack Helm chart's preset (`presets.resourceDetection.eks.enabled: true`) only enables the
    detector, so the [`install`][install] script also sets these attributes with `--set` flags on `defaultCRConfig` when
    the cluster is EKS:

    ```yaml
    processors:
      resource_detection/env:
        eks:
          node_from_env_var: K8S_NODE_NAME   # the node to read the EC2 instance attributes from
          resource_attributes:
            host.id:
              enabled: true
            cloud.region:
              enabled: true
            cloud.availability_zone:
              enabled: true
            cloud.account.id:
              enabled: true
            host.image.id:
              enabled: true
            host.type:
              enabled: true
    ```
  - **`datadog.host.name`:** don't set it where `k8s.cluster.name`, `k8s.node.name`, `host.id`, and the `cloud.*`
    attributes can be reliably discovered, such as on EKS, AKS, and GKE: Datadog then derives the hostname from them.
    Only set `datadog.host.name` when those can't be reliably discovered, for example on non-cloud Kubernetes clusters, set
    `datadog.host.name` to `<node name>-<cluster name>` in the `daemon` OpenTelemetry Collector, the same value as the Datadog
    Agent's hostname ([A-06](#a-06-use-the-same-kubernetes-cluster-name-as-the-opentelemetry-collectors)), so that the
    Datadog Agent and the OpenTelemetry Collectors report the same host:

    ```yaml
    env:
      - name: K8S_NODE_NAME
        valueFrom:
          fieldRef: { fieldPath: spec.nodeName }
      - name: K8S_CLUSTER_NAME
        value: "<CLUSTER_NAME>"
    config:
      processors:
        resource/datadog_hostname:
          attributes:
            # only set datadog.host.name when k8s.*, host.id, and cloud.* can't be reliably discovered
            - action: upsert
              key: datadog.host.name
              value: ${env:K8S_NODE_NAME}-${env:K8S_CLUSTER_NAME}
    ```

- **`k8s.container.name`:** extract it with the `k8s_attributes` processor, in its `extract.metadata`, as the
  OpenTelemetry Kube Stack Helm chart's preset does. The OpenTelemetry Operator injects it in `OTEL_RESOURCE_ATTRIBUTES`
  only for the workloads it instruments: `k8s_attributes` sets it for the other ones, such as applications instrumented
  without the OpenTelemetry Operator. For those applications, also set it in the container's `OTEL_RESOURCE_ATTRIBUTES`
  ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)). In pods with several containers,
  the processor can only tell which container sent the telemetry from its `container.id` resource attribute, and doesn't
  set `k8s.container.name` without it.
- **`container.id`:** check that the application traces carry it. The `kubernetesAttributes` preset of the
  OpenTelemetry Kube Stack Helm chart extracts it since version 0.27.4. Without the chart, add `container.id` to the
  `k8s_attributes` processor's `extract.metadata`, as above. The processor then looks up the container ID from the
  pod's status, using the `k8s.container.name` that the OpenTelemetry Operator injects in `OTEL_RESOURCE_ATTRIBUTES`.
- **`container.image.tags`:** extract it with the `k8s_attributes` processor. Only extract the deprecated
  `container.image.tag` for the OpenTelemetry Collectors and the consumers of the telemetry that don't support
  `container.image.tags` yet:
  - **History:** [semantic conventions v1.22.0][otel-semconv-v1-22-0] (October 2023) replaced the
    `container.image.tag` string attribute with the `container.image.tags` string array. The `k8s_attributes` processor
    added `container.image.tags` in OpenTelemetry Collector v0.146.0, with two feature gates that [switch the processor
    to the stable Kubernetes conventions][otel-k8sattributes-semconv]: `processor.k8sattributes.EmitV1K8sConventions`
    emits the stable attribute names, and `processor.k8sattributes.DontEmitV0K8sConventions` stops emitting the legacy
    names. The same gates also rename the label and annotation attributes, for example `k8s.pod.labels.<key>` to
    `k8s.pod.label.<key>`.
  - **Since OpenTelemetry Collector v0.161.0:** both feature gates are enabled by default. `k8s_attributes` emits
    `container.image.tags`, and ignores `container.image.tag` in `extract.metadata` with a startup warning:
    `container.image.tag is configured but will NOT be emitted`. Since version 0.28.0, the `kubernetesAttributes`
    preset of the OpenTelemetry Kube Stack Helm chart extracts `container.image.tags`
    ([opentelemetry-helm-charts#2538][otel-helm-charts-2538]). With OpenTelemetry Collectors older than v0.152.0, this
    preset fails to start: replace its list in `extract.metadata`, as the chart's [upgrade notes][kube-stack-upgrading]
    describe.
  - **Datadog:** since OpenTelemetry Collector v0.161.0, the Datadog exporter and connector map `container.image.tags`
    to the `image_tag` tag, using the first element of the array. Earlier versions only map `container.image.tag`. The
    DDOT Collector maps `container.image.tags` since Datadog Agent v7.85.0.
  - **When to extract `container.image.tag`:**
    - **OpenTelemetry Collector older than v0.146.0:** `container.image.tag` is the only image tag attribute that
      `k8s_attributes` supports.
    - **OpenTelemetry Collector v0.146.0 to v0.160.x:** keep `container.image.tag`. `k8s_attributes` only emits
      `container.image.tags` when `processor.k8sattributes.EmitV1K8sConventions` is enabled, and the Datadog exporter
      of these versions doesn't map it.
    - **OpenTelemetry Collector v0.161.0 or later, with consumers that still read `container.image.tag`,** such as
      dashboards, monitors, or other observability backends: emit both attributes during the migration. List both in
      `extract.metadata`, and disable the legacy gate with
      `--feature-gates=-processor.k8sattributes.DontEmitV0K8sConventions`.
- **Conflicts:** `k8s_attributes` doesn't overwrite attributes the telemetry already has. Remove the hand-set values
  that differ from the Kubernetes metadata, rather than keeping two sources of truth. For a `host.name` set to the
  container's hostname by the host detector of an upstream SDK, turn that detector off, in containerized and
  serverless workloads only ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)).
- **Docs:** [Correlate OpenTelemetry traces and metrics][dd-correlate-metrics-traces],
  [correlate traces with container metrics][dd-docker-metrics-correlate],
  [Monitor Kubernetes with OpenTelemetry][dd-k8s-otel], the [OpenTelemetry Collector's Kubernetes manifest
  reference][dd-collector-k8s-manifest], and [Unified Service Tagging][dd-unified-service-tagging].

FIXME verify that the `datadog` exporter and extension of the upstream OpenTelemetry Collector Contrib can discover
`datadog.host.name` passed as an environment variable, typically through
`OTEL_RESOURCE_ATTRIBUTES=datadog.host.name=<node name>-<cluster name>`.

<a id="c-04-dont-stamp-the-collectors-own-identity-on-incoming-telemetry"></a>

### C-04: Don't stamp the OpenTelemetry Collector's own identity on incoming telemetry

- **Requirement:** no `env` detector of the `resource_detection` processor on OpenTelemetry Collectors that receive application,
  middleware, or host telemetry, and `override: false` on the `resource_detection` processors.
- **Why:** the `env` detector adds the OpenTelemetry Collector pod's own `k8s.pod.name`, `k8s.namespace.name`, `node.name`, and
  `host.name` to the telemetry it receives, overwriting the application's identity.
- **Fix:** with the OpenTelemetry Kube Stack Helm chart,
  `collectors.daemon.presets.resourceDetection.env.enabled: false` (enabled by the chart's daemon defaults), and:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.processors["resource_detection/env"] snippet-path=.processors["resource_detection/env"] mode=subset sha=17ca21355cc7 -->
  ```yaml
  processors:
    resource_detection/env:
      override: false
  ```

- **Conflicts:** keep the cloud provider detectors (EKS, GKE, AKS) and `k8s_api`: they detect `k8s.cluster.name`.

### C-06: Convert cumulative metrics to delta

- **Requirement:** the `cumulative_to_delta` processor in the metrics pipelines receiving cumulative metrics (OTLP,
  Prometheus receivers), and `delta_to_rate` for the counters that Datadog displays as rates.
- **Reference:** `defaultCRConfig.config.processors` and `collectors.daemon.config.processors` in [`values.yaml`][values].
- **Conflicts:** applications should also export delta metrics, see [S-04](#s-04-export-delta-metrics).
- **Conflicts:** when the metrics also go to a destination that requires cumulative temporality, such as Prometheus
  (its OTLP receiver or remote write) or another observability backend, convert to delta only in the pipelines that
  export to the `datadog` exporter. Keep the output of the `datadog/connector` in the Datadog pipelines only. The design
  depends on the OpenTelemetry Collector distribution:
  - **DDOT Collector:** it includes neither the `forward` connector nor the `delta_to_cumulative` processor, and fails
    to start with `'connectors' unknown type: "forward"` or `'processors' unknown type: "delta_to_cumulative"`.
    Observed with `datadog/ddot-collector:7.86.0` (2026-12-14). Neither component is in the DDOT Collector's
    [component manifest][ddot-manifest] at 7.87.0. OTEL-3519 tracked adding both:
    [datadog-agent#63388](https://github.com/DataDog/datadog-agent/pull/63388) added them on `main` on 2026-12-19,
    with the 7.88.0 milestone, and no release includes them as of 2026-12-22. Once the DDOT Collector version in use
    has both in its component manifest, check that it starts with them, then remove this workaround: the upstream
    OpenTelemetry Collector Contrib design below also applies to the DDOT Collector.

    Instead, list the same receivers in two pipelines, one per destination. The OpenTelemetry Collector gives each
    pipeline its own copy of the data, so the processors of one pipeline don't change the data of the other. Repeat
    the shared processors (`k8s_attributes`, `resource_detection`) in both. With the OpenTelemetry Kube Stack Helm chart,
    the presets add their receivers (`host_metrics`, `kubelet_stats`, `k8s_cluster`) and the `k8s_attributes` processor
    to the pipeline named `metrics` only: list them explicitly in the other pipeline.

    ```yaml
    exporters:
      otlp_http/prometheus:
        # The exporter appends /v1/metrics: Prometheus serves OTLP on /api/v1/otlp/v1/metrics.
        endpoint: http://prometheus-server.prometheus.svc.cluster.local:80/api/v1/otlp
    service:
      pipelines:
        metrics:                       # Datadog requires delta temporality
          receivers: [otlp, host_metrics, kubelet_stats]
          processors: [k8s_attributes, resource_detection/env, cumulative_to_delta, delta_to_rate]
          exporters: [datadog/exporter]
        metrics/prometheus:            # same receivers, own copy of the data, no conversion
          receivers: [otlp, host_metrics, kubelet_stats]
          processors: [k8s_attributes, resource_detection/env]
          exporters: [otlp_http/prometheus]
    ```

    This design can't convert delta metrics to cumulative, so the cumulative pipeline only works with cumulative
    metrics: the receivers that scrape Prometheus endpoints, `host_metrics`, `kubelet_stats`, `k8s_cluster`, and SDKs
    that export cumulative metrics. For the SDKs, set `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative`
    ([S-04](#s-04-export-delta-metrics)). The `cluster` OpenTelemetry Collector of
    [`examples/export-to-datadog-jaeger-and-prometheus/values.yaml`](examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
    uses this design with the DDOT Collector, in `collectors.cluster.config.service.pipelines.metrics/prometheus`.
  - **Upstream OpenTelemetry Collector Contrib:** split the metrics with a `forward` connector into a fan-out with two
    ends. The Datadog end converts to delta with `cumulative_to_delta` and `delta_to_rate`. The cumulative end converts
    the delta metrics to cumulative with the [`delta_to_cumulative` processor][otel-deltatocumulative], so the SDKs keep
    the delta temporality preference of [S-04](#s-04-export-delta-metrics). Keep the shared processors in the upstream
    pipeline. The `daemon` OpenTelemetry Collector of
    [`examples/export-to-datadog-jaeger-and-prometheus/values.yaml`](examples/export-to-datadog-jaeger-and-prometheus/values.yaml)
    uses this design, with `collectors.daemon.image` set to `otel/opentelemetry-collector-contrib`:

    ```yaml
    connectors:
      forward/metrics: {}
    processors:
      delta_to_cumulative:
        max_stale: 5m
    service:
      pipelines:
        metrics:                       # shared: receive and enrich once
          receivers: [otlp, host_metrics, kubelet_stats]
          processors: [k8s_attributes, resource_detection/env]
          exporters: [forward/metrics]
        metrics/datadog:               # Datadog requires delta temporality
          receivers: [forward/metrics]
          processors: [cumulative_to_delta, delta_to_rate]
          exporters: [otlp_http]       # or [datadog/exporter] with the datadog exporter (C-01)
        metrics/prometheus:            # Prometheus requires cumulative temporality
          receivers: [forward/metrics]
          processors: [delta_to_cumulative]
          exporters: [otlp_http/prometheus]
    ```

    With the upstream OpenTelemetry Collector Contrib, the Datadog components are the upstream builds: there's no
    converter, so no `infraattributes` processor, and the `datadog` exporter applies its `hostname` setting, which the
    DDOT Collector ignores. See the **Hostname** and **Converter** items of
    [Configure the DDOT Collector service](#configure-the-ddot-collector-service).
  - In both designs, `cumulative_to_delta` and `delta_to_cumulative` keep a state per time series: every point of a time
    series must reach the same OpenTelemetry Collector instance, through the node-local Service
    ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)).

<a id="c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension"></a>

### C-07: Report the OpenTelemetry Collectors to Fleet Automation with the Datadog extension

- **Requirement:** the `datadog` extension, with `deployment_type: gateway` on Deployments and
  `deployment_type: daemonset` on DaemonSets, listed in `service.extensions`.
- **Why:** it lists the OpenTelemetry Collectors in Datadog [Fleet Automation][dd-fleet-automation], with their version and
  configuration.
- **Fix:**

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.extensions.datadog.api snippet-path=.extensions.datadog.api mode=exact sha=b70b5c98ceb1 -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.collectors.daemon.config.extensions.datadog.deployment_type snippet-path=.extensions.datadog.deployment_type mode=exact sha=470b1905b32d -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.service.extensions snippet-path=.service.extensions mode=subset sha=4f8fc8145918 -->
  ```yaml
  extensions:
    datadog:
      api:
        key: ${env:DD_API_KEY}
        site: ${env:DD_SITE:-datadoghq.com}
      deployment_type: daemonset
  service:
    extensions: [health_check, datadog]
  ```

<a id="c-08-export-the-collectors-internal-metrics-through-its-own-pipeline"></a>

### C-08: Export the OpenTelemetry Collector's internal metrics through its own pipeline

- **Requirement:** the OpenTelemetry Collector exports its internal metrics over OTLP to its own OTLP receiver, so that they get the
  same resource attributes and tags as the rest of the telemetry.
- **Why:** the internal metrics then go through the OpenTelemetry Collector's processors, including the `resource_detection`
  processor of the Kubernetes platform (EKS, AKS, GKE), and get enriched with resource attributes such as `host.id` and
  `k8s.cluster.name`. Exported directly to Datadog, they would miss these attributes, and the OpenTelemetry Collector's health
  metrics couldn't be correlated with its Kubernetes cluster and host.
- **Fix:**

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.config.service.telemetry snippet-path=.service.telemetry mode=subset sha=c765f168a501 -->
  ```yaml
  service:
    telemetry:
      metrics:
        readers:
          - periodic:
              exporter:
                otlp:
                  protocol: http/protobuf
                  endpoint: http://localhost:4318
  ```

- **Conflicts:** don't do the same for the OpenTelemetry Collector's own logs when the `daemon` OpenTelemetry Collector's `filelog` receiver already
  tails the container logs: it would duplicate them.
- **Shutdown:** when the OpenTelemetry Collector stops, its internal metrics reader can log
  `failed to upload metrics: Post "http://localhost:4318/v1/metrics": ... connection refused`: its own OTLP receiver
  has already stopped. This message is harmless. Observed with `datadog/ddot-collector:7.86.0` in Docker Compose
  (2026-12-16).

### C-09: Receive OTLP over both gRPC and HTTP

- **Requirement:** the `otlp` receiver listens on `0.0.0.0:4317` (gRPC) and `0.0.0.0:4318` (HTTP).

### C-10: Use the same Kubernetes cluster name everywhere

- **Requirement:** the `k8s.cluster.name` resource attribute of the OpenTelemetry Collectors equals the Datadog Agent's
  `clusterName` ([A-06](#a-06-use-the-same-kubernetes-cluster-name-as-the-opentelemetry-collectors)).
- **Fix:** on EKS, GKE, and AKS, enable the cloud provider's resource detection preset, which discovers it.
- **Fix:** on other platforms, set `k8s.cluster.name` both on the telemetry and on the OpenTelemetry Collector's own
  telemetry. The OpenTelemetry Collector's Datadog extension
  ([C-07](#c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension)) reports the
  OpenTelemetry Collector under the cluster name of its own telemetry in Fleet Automation. With the OpenTelemetry Kube
  Stack Helm chart, `resourceAttributes.k8s.cluster.name` in the values does both:

  ```yaml
  resourceAttributes:
    k8s.cluster.name: <CLUSTER_NAME>
  ```

  Don't use the chart's top-level `clusterName`. It sets `k8s.cluster.name` in the `OTEL_RESOURCE_ATTRIBUTES` of the
  OpenTelemetry Collectors, for their own telemetry, and doesn't add it to the pipelines or to the `Instrumentation`.
  The workloads' telemetry only gets it when the `resource_detection/env` processor of the OpenTelemetry Collector
  has the `env` detector, which reads that variable. The chart's default `daemon` configuration has it, and the
  reference values don't: they use the `system` and `k8s_api` detectors. Where the `env` detector runs, it comes before
  the `eks`, `aks`, or `gcp` detector of the resource detection presets, and the first detector that sets an attribute
  wins ([`resourcedetection` processor][otel-resourcedetection-precedence]). So the chart's default `clusterName`,
  `unknown_k8s_cluster`, would replace the cluster name that these presets discover. Without the `env` detector, the
  workloads' telemetry has no `k8s.cluster.name`. The `kube_cluster_name` tag can still show on that telemetry, from
  the Datadog Agent's host tags or the DDOT Collector's `infraattributes` processor, and hide the missing attribute.
  Keep `clusterName` empty, as the reference values do: `resourceAttributes.k8s.cluster.name` takes precedence over it.
  [opentelemetry-helm-charts#2605](https://github.com/open-telemetry/opentelemetry-helm-charts/issues/2605) proposes
  to deprecate `clusterName` and to make its default empty. Once a chart version does both, drop this paragraph. Source, in chart 0.29.0: `clusterName` is only read by
  the `resourceAttributesEnv` helpers of [`_helpers.tpl`](https://github.com/open-telemetry/opentelemetry-helm-charts/blob/opentelemetry-kube-stack-0.29.0/charts/opentelemetry-kube-stack/templates/_helpers.tpl), which build the
  `OTEL_RESOURCE_ATTRIBUTES` of the OpenTelemetry Collectors and of the OpAMP Bridge, and the comment of
  `resourceAttributes` in the chart's [`values.yaml`](https://github.com/open-telemetry/opentelemetry-helm-charts/blob/opentelemetry-kube-stack-0.29.0/charts/opentelemetry-kube-stack/values.yaml) documents the precedence. Check these files again
  when you upgrade the chart.

  Otherwise, add a `resource` processor that inserts `k8s.cluster.name` to the pipelines, and set `k8s.cluster.name`
  under `service.telemetry.resource`, as the [Datadog extension documentation][dd-otel-extension-resource] describes.
- **Fix:** also set `k8s.cluster.name` on the workloads, with the same value, as
  [C-11](#c-11-set-the-deployment-environment) describes for the environment-specific attributes. The chart's
  `resourceAttributes` also sets it in the `Instrumentation` resource of the OpenTelemetry Operator. Without the
  OpenTelemetry Operator, the pod can't read the cluster name: set the `resource.opentelemetry.io/k8s.cluster.name`
  annotation of [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) from the deployment
  tooling.
- **Constraints:** dot-separated tokens of lowercase letters, digits, and `-`, starting with a letter and ending with a
  letter or a digit, at most 80 characters. See [Kubernetes cluster name constraints][cluster-name].

### C-11: Set the deployment environment

- **Recommendation:** strongly recommended, set `deployment.environment.name` on all the telemetry. Datadog maps it to
  the `env` tag of [Unified Service Tagging][dd-unified-service-tagging].
- **Fix: always set it in the pipelines of the `daemon` OpenTelemetry Collector, as a default.** The pipelines
  enrich all the telemetry that goes through the OpenTelemetry Collector: the telemetry of the SDKs, and the telemetry
  that the OpenTelemetry Collector collects itself, such as pod logs and metrics, and its own internal telemetry
  ([C-08](#c-08-export-the-opentelemetry-collectors-internal-metrics-through-its-own-pipeline)). Insert the value,
  never overwrite it: a workload that sets its own value keeps it.

  With the OpenTelemetry Kube Stack Helm chart, set `resourceAttributes` in the values:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.resourceAttributes snippet-path=.resourceAttributes mode=exact sha=fe16d989fd8b -->
  ```yaml
  resourceAttributes:
    deployment.environment.name: <ENVIRONMENT>
  ```

  The chart adds a `resource/global` processor to every pipeline of the OpenTelemetry Collectors, with the action of
  `resourceAttributesAction`. The chart's default action, `upsert`, overwrites the `deployment.environment.name` that
  workloads set themselves, for example with `production` on the workloads of a staging cluster
  ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). Set
  `resourceAttributesAction: insert`, available since chart version 0.29.0, to make the value a default that keeps the
  workloads' value. The installer's [`values.yaml`][values] sets `resourceAttributesAction` to `insert` and
  `deployment.environment.name` to `production`, and the `install` script sets `deployment.environment.name` to its
  `DEPLOYMENT_ENVIRONMENT_NAME` variable, `production` by default. Before reusing these values, set the environment of
  each cluster. Without the chart, add a `resource` processor to every pipeline that receives telemetry from the
  workloads, including the pod logs and metrics pipelines. A `transform` processor with
  `set(resource.attributes["deployment.environment.name"], "<ENVIRONMENT>")` and the condition
  `where resource.attributes["deployment.environment.name"] == nil` also works.

  ```yaml
  processors:
    resource/environment:
      attributes:
        - key: deployment.environment.name
          value: <ENVIRONMENT>
          action: insert   # a default: keeps the value set by the workload
  ```

- **Fix: also set it on the workloads, with the same value.** The telemetry of the SDKs then has it before it
  reaches any pipeline, including the data that doesn't go through the OpenTelemetry Collector, such as the profiles
  of the DDOT SDK add-ons. This applies to `deployment.environment.name`, to `k8s.cluster.name`
  ([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere)), and to any custom resource attribute that has one
  value per environment or Kubernetes cluster:
  - **With the OpenTelemetry Operator,** the OpenTelemetry Kube Stack Helm chart shows the principle: its
    `resourceAttributes` sets the attributes in the OpenTelemetry Collectors' pipelines and in the `Instrumentation`
    resource, which the OpenTelemetry Operator injects in the workloads it instruments. One value, set once, reaches
    both.
  - **Without the OpenTelemetry Operator,** set the S-08 variables and `resource.opentelemetry.io/*` annotations, such
    as `OTEL_RESOURCE_ATTRIBUTES_DEPLOYMENT_ENVIRONMENT_NAME` and
    `resource.opentelemetry.io/deployment.environment.name`
    ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)). This is harder: when the same
    manifests deploy to several environments, the values must come from the tooling that renders them for each
    environment, such as Helm values, Kustomize overlays, or `envsubst`. The annotations also let the
    `k8s_attributes` processor set the attributes on the telemetry that the OpenTelemetry Collector collects about
    the pod.

    The `install` script sets the `k8s.cluster.name` and `deployment.environment.name` entries of `resourceAttributes`
    with Helm's `--set-string`. When the values go through `envsubst` instead, name the variables, such as
    `envsubst '$CLUSTER_NAME $ENV'`: a bare `envsubst` replaces every other `$VARIABLE` or `${VARIABLE}` of the
    values, such as one in a shell command, with an empty string when the variable is unset. GNU `envsubst` keeps
    the OpenTelemetry Collector's `${env:DD_API_KEY}` references, which aren't of these forms (`envsubst --help`;
    tested with GNU gettext 1.0, 2026-12-17).

  Where to start:
  - **New installation:** set the attributes in both places, following the OpenTelemetry Kube Stack Helm chart's
    principle.
  - **Migration, the workloads already get environment-specific values from their manifests,** such as `DD_ENV`, the
    `tags.datadoghq.com/env` label, or an `env:` entry of `DD_TAGS`: use the same mechanism to set the
    environment-specific attributes in the `resource.opentelemetry.io/*` annotations, and, without the OpenTelemetry
    Operator, in the S-08 variables that read them
    ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)).
  - **Migration, the values are split:** some are set on the workloads, and others only in the Datadog Agent or the
    pipelines, for example `DD_ENV` on the workloads but the cluster name only in the Datadog Agent's
    `spec.global.clusterName` or `datadog.clusterName`
    ([A-06](#a-06-use-the-same-kubernetes-cluster-name-as-the-opentelemetry-collectors)). Recommend setting all of
    them on the workloads too, with the mechanism that already sets the others, and keep them in the pipelines. Ask
    the user, and report the choice as a decision.
  - **Migration, no environment-specific value on the workloads:** the pipelines are enough. Also set the attributes
    on the workloads, as for a new installation, when the deployment tooling can provide one value per environment.

  When one OpenTelemetry Collector receives the telemetry of several environments, its pipelines can't set the
  environment: set it on the workloads only.
- **Conflicts:** when the workloads rely on the default `env` of the Datadog Agent, its `apm_config.env` or `env`
  settings, or an `env:` entry of its `tags`, keep the same value after the switch
  ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)):
  - **With a standalone OpenTelemetry Collector,** at level 1 of
    [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes), the traces don't go through the
    Datadog Agent and don't get its default: without `deployment.environment.name`, they get `env:none`. Set the same
    value in the OpenTelemetry Collector, as this rule describes.
  - **With the bundled DDOT Collector or OTLP ingest,** at levels 2 and 3, the Datadog Agent's trace processing
    still applies its default `env` to the traces that arrive without one. Setting the same value in the bundled DDOT
    Collector is optional.
- **Conflicts:** when both the SDKs and the OpenTelemetry Collector set it, use the same value. With `action: upsert`,
  the default of the OpenTelemetry Kube Stack Helm chart, the OpenTelemetry Collector's value overwrites a different
  value set in the SDK. To use the OpenTelemetry Collector's value as a default that workloads can override, set
  `resourceAttributesAction: insert` in the chart's values. Without the chart, use a `resource` processor with
  `action: insert`. A
  `transform` processor gets the same result with `where resource.attributes["deployment.environment.name"] == nil`.
  Place that processor after `k8s_attributes` in each pipeline, so that a value from the
  `resource.opentelemetry.io/deployment.environment.name` annotation is already set when the default applies.
- **Verify:** in Datadog, check the `env` tag of the service in APM and of the pod's logs and container metrics. Every
  signal of the workload must have the same value.

<a id="c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node"></a>

### C-12: Collect middleware telemetry from the `daemon` OpenTelemetry Collector on the same node

- **Requirement:** collect the telemetry of the middleware running in the Kubernetes cluster, such as database
  servers, message brokers, or caches, with the `daemon` OpenTelemetry Collector running on the same Kubernetes node as the observed
  pod. Not with the `cluster` OpenTelemetry Collector, a standalone OpenTelemetry Collector Deployment, or a `daemon` OpenTelemetry Collector on another node.
- **Why:** the OpenTelemetry Collector enriches the telemetry it collects with the resource attributes of the observed pod, such as
  its `k8s.node.name`. Collected from another node, or through a Kubernetes Service that load balances across pods,
  the telemetry gets the wrong resource attributes, for example the OpenTelemetry Collector's node or another replica's
  `k8s.pod.name`, and is attached to the wrong host in Datadog.
- **Fix: configure each middleware as its Datadog OpenTelemetry integration page says, with a receiver created on
  the pod's node.** The [Datadog-supported OpenTelemetry integrations][dd-otel-integrations] give, for each
  middleware, the configuration whose metrics fill the integration's dashboards and stay standard metrics, such as
  [PostgreSQL][dd-otel-postgresql], [MySQL][dd-otel-mysql], [SQL Server][dd-otel-sqlserver],
  [MongoDB][dd-otel-mongodb], [Redis][dd-otel-redis], [RabbitMQ][dd-otel-rabbitmq], [Kafka][dd-otel-kafka],
  [NGINX][dd-otel-nginx], [Apache][dd-otel-apache], and [HAProxy][dd-otel-haproxy]. Each page configures more than
  the receiver. Apply each part on Kubernetes as follows:
  - The settings of the receiver, such as `collection_interval` and the `metrics` to turn on: put them in the
    configuration of the receiver that `receiver_creator` creates, in the pod's hints or in the receiver template
    below.
  - The metrics of the page's `deltatorate` processor: add them to the `metrics` list of the `delta_to_rate`
    processor of the pipeline that receives the middleware metrics. In `upstream/values.yaml` and `ddot/values.yaml`,
    `collectors.daemon.config.processors.delta_to_rate.metrics` only lists `k8s.pod.network.io` and
    `k8s.pod.network.errors`. The `metrics` pipeline already has the `cumulative_to_delta` processor.
  - The page's `resource` processor that sets `datadog.host.name`: leave it out. It targets a database server outside
    Kubernetes. On Kubernetes, the `daemon` OpenTelemetry Collector of the pod's node sets the host.
  - The page's `filelog` receiver: leave it out. The `daemon` OpenTelemetry Collector already tails the logs of every
    pod, and a second `file_log` receiver would send each log line twice
    ([S-10](#s-10-send-each-log-line-to-datadog-once)). Set the source of the logs with the
    `resource.opentelemetry.io/datadog.log.source` pod annotation instead, for example `postgresql`, which selects the
    Datadog log pipeline ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)).

  The integration pages configure a receiver for a fixed host only, and don't cover Kubernetes discovery yet
  (OTEL-3546). Create the receivers with `receiver_creator` and the `k8s_observer` extension, restricted to the node
  of each `daemon` OpenTelemetry Collector with `node: ${env:K8S_NODE_NAME}`. `receiver_creator` adds the discovered
  pod's `k8s.pod.uid`, `k8s.pod.name`, and `k8s.namespace.name` to the telemetry. Two methods exist:
  - **Pod annotations, recommended.** Turn on the `annotationDiscovery` metrics preset of the OpenTelemetry Kube Stack
    Helm chart, `collectors.daemon.presets.annotationDiscovery.metrics.enabled: true` in the overlay values file, and
    keep its logs preset off (S-10). The preset adds the `k8s_observer` extension and a `receiver_creator/metrics`
    receiver with `discovery.enabled: true` to the `metrics` pipeline (`templates/_config.tpl` of the chart,
    0.29.0). Then annotate the pod template of each middleware workload with its [hints][otel-receiver-creator-hints]:
    `io.opentelemetry.discovery.metrics/enabled: "true"`, `io.opentelemetry.discovery.metrics/scraper` with the name
    of the receiver, such as `postgresql`, and `io.opentelemetry.discovery.metrics/config` with the receiver settings
    of the integration page. Also set `resource.opentelemetry.io/service.name`, keeping an existing
    `tags.datadoghq.com/service` value or naming it `<workload>-<middleware>`, and
    `resource.opentelemetry.io/datadog.log.source`. The monitoring configuration then lives with the workload, as the
    `ad.datadoghq.com/<container>.checks` annotations of the Datadog Agent do: convert each of these annotations to
    hints.
  - **Receiver templates in the OpenTelemetry Collector configuration.** Use them when the password comes from a
    Kubernetes Secret, when the pod doesn't declare the monitored port, such as an nginx pod with
    `hostNetwork: true`, or when the user can't change the manifests of the middleware workloads. Each template has a
    `rule`, such as `type == "port" && port == 5432 && pod.labels["app.kubernetes.io/name"] == "postgresql"`, and the
    `config` of the receiver ([`receiver_creator`][otel-receiver-creator]). For a pod without a declared port, match
    `type == "pod"`, and put the port and the path in the endpoint, such as
    ``http://`endpoint`:<stub_status port>/<stub_status path>`` for the [`nginx`][otel-nginx-receiver] receiver: the
    backticks expand to the pod's IP address.

  The [`receiver_creator` hints][otel-receiver-creator-hints] have these limits, read from its README and its
  [`discovery.go`][otel-receiver-creator-discovery], v0.166.0, and from tests:
  - The hints only apply to the ports that the containers declare in `ports`. Each declared port gets a receiver,
    from the hints suffixed with its number, or else from the hints of the pod. On a pod with several ports, suffix
    the hints with the port to monitor, such as `io.opentelemetry.discovery.metrics.15672/enabled` for the management
    API of RabbitMQ, whose pods also declare 5672 and 15692.
  - A configured `endpoint` must target the pod's own `<pod IP>:<port>`, written `` `endpoint` ``, with a scheme and a
    path when the receiver needs them, such as ``http://`endpoint` `` for RabbitMQ or
    ``http://`endpoint`/nginx_status``. The OpenTelemetry Collector rejects another host or port, such as
    ``http://`endpoint`:15672`` on the hints of a pod with several ports: the backticks already hold the port.
  - The hints are plain text in the pod spec, and the OpenTelemetry Collector reads them at run time, without
    expanding `${env:...}` references. Use a monitoring user with read-only privileges. When the password must come
    from a Kubernetes Secret, use a receiver template.
  - When a pod has hints, `receiver_creator` ignores its receiver templates. Use one method for each pod.
  - The hints only check the `endpoint` setting. A receiver without one gets its target from its own settings: the
    `kafkametrics` receiver connects to `localhost:9092` by default, so set its `brokers` to ``["`endpoint`"]``.
  - The `rabbitmq` receiver only reports metrics per queue: a broker without queues sends none.

  Tested on 2026-12-22 with upstream OpenTelemetry Collector Contrib 0.166.0, chart 0.29.0, and `datadoghq.eu`: with
  hints, `postgresql.backends`, `redis.clients.connected`, `kafka.brokers`, and `rabbitmq.message.current` reached
  Datadog with the pod's `k8s.pod.name`, and `kafka.brokers` with the `service` of the `service.name` annotation. A
  Storedog dry run on 2026-12-21 replaced the `postgres`, `redisdb`, and `nginx` checks of the Datadog Agent with
  receiver templates, without a Datadog Agent, and got `postgresql.backends`, `redis.clients.connected`, and
  `nginx.connections_current` with the pod's `k8s.pod.name`. These tests didn't apply the full configuration of the
  integration pages. Turn off the traces of the `stub_status` location in the nginx OpenTelemetry module, or each
  scrape becomes a span
  ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)).

  To move a middleware from a receiver template to hints, delete the template from the values file. Don't set it to
  `null` in a later values file: the OpenTelemetry Kube Stack Helm chart merges the collector configuration itself,
  and keeps the template without its settings. The OpenTelemetry Collector then fails to start with
  `subreceiver "redis" rule is invalid: rule cannot be empty`, observed on 2026-12-22 with chart 0.29.0.

  The DDOT Collector has `receiver_creator` and `k8s_observer`, and since 7.87.0 the `postgresql`, `mysql`,
  `kafkametrics`, and `nginx` receivers, with other infrastructure receivers
  ([datadog-agent#60230](https://github.com/DataDog/datadog-agent/pull/60230)). It has neither the `redis` nor the
  `rabbitmq` receiver in its [component manifest][ddot-manifest] at 7.87.0. Check each receiver in the manifest of the
  DDOT Collector version in use before you annotate a pod, as for any other component
  ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)). Until the receiver is there, keep the
  Datadog Agent check of that middleware, and report the receiver as `blocked`.

  For Prometheus scrapes of middleware exporters, use `kubernetes_sd_configs` with `role: pod`, restricted to the node
  with a `spec.nodeName=${env:K8S_NODE_NAME}` field selector, instead of `static_configs` targeting a Service, and
  delete the `service.name` and `service.instance.id` resource attributes the Prometheus receiver sets, as for
  `prometheus/cadvisor` in [`values.yaml`][values].
- **Existing Prometheus metrics of the workloads:** the reference configuration doesn't scrape the pods that have
  `prometheus.io/scrape` annotations, for example the metrics of Micrometer in a Spring Boot application. When a
  Prometheus server or another component scrapes them today, keep it, or collect them in the `daemon` OpenTelemetry
  Collector with a `prometheus` receiver, `kubernetes_sd_configs` with `role: pod`, and the same field selector on the
  node, before removing it. Otherwise, report these metrics as `skipped`, with the reason, or move the application to
  the OpenTelemetry Metrics API.
- **Conflicts:** move existing middleware receivers from the `cluster` OpenTelemetry Collector or a standalone OpenTelemetry Collector Deployment
  to the `daemon` OpenTelemetry Collector. Keep in the `cluster` OpenTelemetry Collector the cluster-scope telemetry (kube-state-metrics,
  Kubernetes objects) and the middleware running outside the Kubernetes cluster, such as managed cloud databases,
  which has no Kubernetes node: don't set `host.name` on its telemetry from the OpenTelemetry Collector's node.

<a id="c-13-keep-the-daemon-opentelemetry-collectors-service-node-local"></a>

### C-13: Keep the `daemon` OpenTelemetry Collector's Service node-local

- **Requirement:** the `daemon` OpenTelemetry Collector's Service, the one the SDKs export to
  ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)), has `internalTrafficPolicy: Local`, so that each pod's
  telemetry always reaches the `daemon` OpenTelemetry Collector running on its own Kubernetes node.
- **Why:** with `internalTrafficPolicy: Cluster`, the Service load balances each connection across the `daemon`
  OpenTelemetry Collectors of all the nodes:
  - the points of a time series can reach different OpenTelemetry Collector instances, which breaks the stateful `cumulative_to_delta`
    conversion ([S-04](#s-04-export-delta-metrics));
  - the telemetry crosses nodes, and availability zones, for nothing;
  - the load of a `daemon` OpenTelemetry Collector no longer depends on the workloads of its node, so its resource allocation no
    longer matches it.
- **Detect:**

  ```sh
  kubectl get service <helm-release-name>-daemon-collector --namespace <namespace> \
    -o jsonpath='{.spec.internalTrafficPolicy}'   # expected: Local
  ```

- **Fix:** the OpenTelemetry Operator already sets `internalTrafficPolicy: Local` on the Services of the OpenTelemetry Collectors in
  `daemonset` mode, and so does the `opentelemetry-collector` Helm chart in `daemonset` mode, unless
  `service.internalTrafficPolicy` is set: remove any explicit `internalTrafficPolicy: Cluster` override. For an OpenTelemetry Collector
  DaemonSet deployed with plain manifests, set it on its Service:

  ```yaml
  apiVersion: v1
  kind: Service
  spec:
    internalTrafficPolicy: Local
  ```

- **Conflicts:** with `Local`, there's no fallback to another node: the telemetry of a pod running on a node without a
  ready `daemon` OpenTelemetry Collector is dropped. Make the `daemon` OpenTelemetry Collector run on every node running instrumented workloads,
  with the `tolerations` and `nodeSelector` matching the nodes' taints and labels. Don't apply this rule to the
  `cluster` OpenTelemetry Collector, a Deployment.

### C-14: Choose where the OpenTelemetry Collector runs on Kubernetes

The same order of preference applies in Docker, Docker Compose, Amazon ECS, and the other container environments
outside Kubernetes: see
[Run the OpenTelemetry Collector outside Kubernetes](#run-the-opentelemetry-collector-outside-kubernetes).

- **Recommendation:** receive the telemetry of the workloads in an OpenTelemetry Collector that runs as a DaemonSet,
  on the node of each workload ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)). In
  decreasing order of preference:
  1. **The DDOT Collector, deployed as a DaemonSet with the OpenTelemetry community tools,** as this guide's reference
     configuration does. Deploy it preferably with the OpenTelemetry Kube Stack Helm chart, otherwise with an
     `OpenTelemetryCollector` resource of the OpenTelemetry Operator, otherwise with the
     [OpenTelemetry Collector Helm chart][otel-collector-chart], otherwise with your own deployment mechanism. When
     the DDOT Collector can't be used, for example because the configuration uses a component that it doesn't
     include (see the component check of the **Fix**), an upstream OpenTelemetry Collector, deployed the same way, is the solution:
     OpenTelemetry Collector Contrib, or a build of the user's own with the
     [OpenTelemetry Collector Builder (OCB)][otel-ocb]. It exports with [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) instead of C-01 and C-02. With the OpenTelemetry Kube Stack Helm chart, this level deploys the OpenTelemetry Operator, with
     its custom resource definitions and its admission webhook, which needs [cert-manager][cert-manager] when it isn't
     installed already, and the DDOT Collectors from the chart's values. It also needs a `datadog-secret` Secret with
     the Datadog API key in their namespace ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter)). Tell the user
     about this footprint when they choose between the levels.
  2. **The DDOT Collector bundled in the Datadog Agent DaemonSet,** when an OpenTelemetry Collector DaemonSet deployed
     with the community tools isn't an option. It has the same support of the OpenTelemetry Collector components as
     the standalone DDOT Collector. Add the `k8s_attributes` processor to its ingestion pipelines, and if you can't,
     rely on the `infraattributes` processor, with its limits
     ([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)).
  3. **OTLP ingest in the Datadog Agent DaemonSet,** when the bundled DDOT Collector isn't an option. Its limits are
     at least those of the bundled DDOT Collector without `k8s_attributes`
     ([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)).
- **Why:**
  - the OpenTelemetry community tools keep the deployment of the OpenTelemetry Collector free from vendor lock-in,
    and interchangeable between the DDOT and the upstream OpenTelemetry Collector;
  - the `k8s_attributes` processor with `extract.otel_annotations: true` is the only component that applies the
    [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes] to all the telemetry of a workload, including
    the pod logs and metrics that the OpenTelemetry Collector collects itself
    ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). Levels 1 and 2 can use it, but
    level 3 can't.
- **Fix, to move existing OpenTelemetry Collectors to the DDOT Collector at level 1:** when the OpenTelemetry
  Collectors run an upstream OpenTelemetry Collector image, such as OpenTelemetry Collector Contrib or a custom build,
  keep their deployment and their configuration. A custom build can have components that the DDOT Collector doesn't
  include. First, check that the DDOT Collector includes every component of their configuration: receivers, processors,
  exporters, connectors, and extensions. The [DDOT Collector's included components][dd-ddot-collector-components]
  list them per DDOT Collector version, from the [manifest][ddot-manifest] of the version, which doesn't list the
  Datadog exporter and connector, and some have an "available since version" note. Compare them with the version of
  the DDOT Collector image in [`values.yaml`][values]. The configuration uses type names and the list uses module
  names: remove the underscores of the type name and add the component kind, for example `k8s_attributes` is the
  `k8sattributesprocessor` and `otlp_http` is the `otlphttpexporter`. Exceptions: `otlp_grpc` is the `otlpexporter`,
  and `file_storage` is the `storage/filestorage` extension. With the rendered configuration of each OpenTelemetry
  Collector converted to JSON, as in step 4 of the [instructions for coding agents](#instructions-for-coding-agents),
  this command lists the component types:

  ```sh
  jq -r '.spec.config as $c | ("receivers", "processors", "connectors", "exporters", "extensions") as $k
    | ($c[$k] // {} | keys[] | split("/")[0]) as $t | "\($k): \($t)"' collector.json | sort -u
  ```

  The DDOT Collector doesn't start when its configuration uses a component that it doesn't include, with
  `'<kind>' unknown type: "<name>"`: for example, the DDOT Collector 7.87.0 has neither the `forward` connector nor
  the `delta_to_cumulative` processor (OTEL-3519, and [C-06](#c-06-convert-cumulative-metrics-to-delta)). For an
  OpenTelemetry Collector whose configuration uses a missing component, keep the upstream OpenTelemetry Collector
  Contrib image, and report the missing components to the user, with the options: a configuration without them, or
  [custom components][dd-ddot-collector-custom-components]. Then change the following:
  1. **The image.** Take the DDOT Collector's repository and tag from [`values.yaml`][values]. With the OpenTelemetry
     Kube Stack Helm chart, set `opentelemetry-operator.manager.collectorImage`, which the OpenTelemetry Operator
     uses for every `OpenTelemetryCollector` that doesn't set its own image. With `OpenTelemetryCollector`
     custom resources, set `spec.image`. With the [OpenTelemetry Collector Helm chart][otel-collector-chart], set
     `image.repository` and `image.tag`.

     When an OpenTelemetry Collector keeps the upstream OpenTelemetry Collector Contrib image, because of the
     component check above or a reason that the user gives, pin its image before you change
     `opentelemetry-operator.manager.collectorImage`. Otherwise, the new default also moves it to the DDOT Collector,
     which doesn't start. For example, the `daemon` OpenTelemetry Collector of
     `upstream/examples/default/rendered/collector.yaml` sets no `spec.image` and uses the `forward` connector. Read
     the image that it runs now:

     ```sh
     kubectl get daemonset/<helm-release-name>-daemon-collector --namespace <namespace> \
       -o jsonpath='{.spec.template.spec.containers[0].image}'
     ```

     Then set this image in `collectors.<name>.image`, as `collectors.daemon.image` in
     `ddot/examples/export-to-datadog-jaeger-and-prometheus/values.yaml` does:

     ```yaml
     collectors:
       daemon:
         # Keeps the upstream OpenTelemetry Collector Contrib image: its configuration uses the forward connector,
         # which the DDOT Collector 7.87.0 doesn't include (OTEL-3519). Remove this image once OTEL-3519 is fixed.
         image:
           repository: otel/opentelemetry-collector-contrib
           tag: "<tag of the current image>"
     ```

     With `OpenTelemetryCollector` custom resources, set `spec.image` of this OpenTelemetryCollector to the current
     image instead. Render the chart and check that the pinned OpenTelemetry Collector has its `spec.image`, then,
     after the rollout of step 5, check the image of the pods of each OpenTelemetry Collector.
  2. **The components that the DDOT Collector adds by itself.** At startup, the DDOT Collector's converter
     ([converter README][ddot-converter]) adds components to the configuration. When the variable isn't set, it adds all of them,
     including a `prometheus` receiver that scrapes the OpenTelemetry Collector's internal metrics on port 8888,
     which fails with the OTLP loop of [C-08](#c-08-export-the-opentelemetry-collectors-internal-metrics-through-its-own-pipeline).
     Set `DD_OTELCOLLECTOR_CONVERTER_FEATURES` on each OpenTelemetry Collector to the components it needs, as
     [`values.yaml`][values] does:

     | OpenTelemetry Collector | `DD_OTELCOLLECTOR_CONVERTER_FEATURES` | Why |
     |---|---|---|
     | `daemon` | `infraattributes,pprof,zpages` | `infraattributes` adds the Datadog container and pod tags from the local tagger, which knows the pods of its node. `pprof` and `zpages` are the debug endpoints that the flare of the DDOT Collector collects |
     | `cluster` | `pprof,zpages` | No `infraattributes`: the local tagger only knows the pods of its own node, so the cluster-wide telemetry would be tagged inconsistently |

     The other components of the converter are left out because the configuration already declares them
     (`cumulative_to_delta`, `health_check`, the `datadog` extension), or because they don't apply (`ddflare`, which
     only the Datadog Agent's flare uses in connected mode).

     **Use the DDOT Collector 7.87.0 or later for `infraattributes`.** Its tagger reads the pods of the node from the
     Kubernetes API server ([datadog-agent#60629](https://github.com/DataDog/datadog-agent/pull/60629)). It needs the
     node name in `K8S_NODE_NAME` or `OTEL_K8S_NODE_NAME`, and the `get`, `list`, and `watch` permissions on `pods`,
     which the OpenTelemetry Kube Stack Helm chart sets. The DDOT Collector 7.86 reads them from the kubelet, and
     doesn't find it with this chart: it logs `Impossible to reach Kubelet through HTTPS`, and the telemetry loses tags
     such as `image_id`, `docker_image`, `short_image`, `kube_qos`, `pod_phase`, and `kube_ownerref_kind`. Observed on
     2026-12-23 with `datadog/ddot-collector:7.86.0` on k3s, and fixed there by 7.87.0 without another change. To stay
     on 7.86, set `use_kubelet_collector: false` in the `dogtel` extension of the `daemon` OpenTelemetry Collector.
     Don't set `DD_KUBERNETES_KUBELET_HOST`.
  3. **The `env` list of each OpenTelemetry Collector.** With the OpenTelemetry Kube Stack Helm chart,
     `collectors.<name>.env` replaces `defaultCRConfig.env` instead of merging with it. When you add
     `DD_OTELCOLLECTOR_CONVERTER_FEATURES` to `collectors.<name>.env`, repeat the `DD_API_KEY` and `DD_SITE` entries
     of `defaultCRConfig.env` ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter)) in the same list.
     Otherwise, the Datadog exporter of that OpenTelemetry Collector has no API key. Render the chart and check the
     `env` of each `OpenTelemetryCollector`.
  4. **The export to Datadog.** An upstream configuration that exports to Datadog's OTLP intake, with an `otlp_http`
     exporter to `https://otlp.<site>`, and computes the APM RED metrics with the `span_metrics` connector, moves to
     the Datadog exporter ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter)) and the Datadog connector
     ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)). Replace them, don't
     add the Datadog components next to them: otherwise, every signal and every APM RED metric reaches Datadog
     twice. Keep the exporters to other observability backends.
  5. **The rollout.** The OpenTelemetry Operator reconciles the `OpenTelemetryCollector` resources after
     `helm upgrade --wait` returns, so wait for the new OpenTelemetry Collector pods before checking the OTLP endpoint
     or switching the first workload:

     ```sh
     kubectl rollout status daemonset/<helm-release-name>-daemon-collector --namespace <namespace>
     kubectl rollout status deployment/<helm-release-name>-cluster-collector --namespace <namespace>
     ```

  The DDOT Collector is in Public Preview. Moving back to an upstream OpenTelemetry Collector reverts steps 1 and 2,
  and replaces the Datadog exporter and the Datadog connector with [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter) and [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling), in the same change. The
  Datadog exporter and the Datadog connector are also components of OpenTelemetry Collector Contrib, so they keep
  working there until the user approves that replacement (conflicts of C-15).
- **Conflicts:**
  - When the user already runs one of these setups, keep it, and report the level it corresponds to and its limits,
    instead of migrating it without the user's approval.
  - A request to move to DDOT, or to adapt the setup to DDOT as the prompt of the
    [instructions for coding agents](#instructions-for-coding-agents) asks, is that approval for the OpenTelemetry
    Collectors that run the upstream OpenTelemetry Collector Contrib image: move them to the DDOT Collector with the
    **Fix** above, and keep their deployment and their configuration. First, run the component check of the **Fix**:
    an OpenTelemetry Collector whose configuration uses a component that the DDOT Collector doesn't include keeps the
    upstream OpenTelemetry Collector Contrib image, whatever the request, because the DDOT Collector wouldn't start.
    Report its missing components. Otherwise, keep the upstream OpenTelemetry Collector Contrib image only for a reason
    that the user gives, such as a policy that allows only upstream OpenTelemetry components, and report that reason.
    Updating the version of the upstream OpenTelemetry Collector Contrib image doesn't move it to the DDOT Collector.
  - **Existing DaemonSet OpenTelemetry Collectors that forward to a gateway OpenTelemetry Collector,** a Deployment
    behind a Service: keep this pattern, and don't make the DaemonSet OpenTelemetry Collectors export to Datadog
    directly. The gateway can sample with `tail_sampling`, batch the export, or hold the credentials. Adapt each tier:
    - **DaemonSet:** apply the rules of the `daemon` OpenTelemetry Collector that need the node of each pod: the
      `k8s_attributes` and `resource_detection` processors and `k8s.node.name`
      ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs),
      [C-04](#c-04-dont-stamp-the-opentelemetry-collectors-own-identity-on-incoming-telemetry)), the collection of
      the container logs and the middleware telemetry
      ([C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node)), and the
      node-local Service ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)). Keep its OTLP
      exporter to the gateway, and add no Datadog exporter and no connector to it.
    - **Gateway:** export to Datadog from it: with the Datadog exporter and the Datadog connector on the DDOT
      Collector ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter),
      [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)), or with the OTLP HTTP
      exporter and the `span_metrics` connector on an upstream OpenTelemetry Collector
      ([C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter),
      [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). Compute the APM RED
      metrics in the gateway, before its sampling processors, as long as the DaemonSet OpenTelemetry Collectors
      forward every span (gateway conflict of C-16). Keep `override: false` and no `env` detector on its
      `resource_detection` processor, so that it doesn't stamp its own host on the telemetry (C-04), and set
      `deployment_type: gateway` on its `datadog` extension
      ([C-07](#c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension)).

    The reference configurations have no gateway: report the setup as adapted from them, with the rules applied to
    each tier.
  - **An existing OpenTelemetry Collector Deployment that receives the OTLP of the workloads directly,** for example a
    gateway behind a Service, with no DaemonSet OpenTelemetry Collector in front of it, matches none of the levels. Add the `daemon` OpenTelemetry Collector of level 1, point the SDKs
    at it ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)), and move the existing OpenTelemetry Collector's
    exporters to other observability backends to the `daemon` OpenTelemetry Collector's pipelines. Don't move a
    `debug` exporter: the `file_log` receiver of the `daemon` OpenTelemetry Collector tails its output and sends it to
    Datadog as logs. Then remove the existing OpenTelemetry Collector when nothing else sends to it. Otherwise, keep it, and keep its Datadog export off, so that the
    telemetry reaches Datadog once. Report the choice.
  - **An existing OpenTelemetry Operator, installed with its own Helm chart or another way:** deploy the OpenTelemetry
    Kube Stack Helm chart next to it, without a second OpenTelemetry Operator. In the chart's values:

    | Value | Set to | Why |
    |---|---|---|
    | `opentelemetry-operator.enabled` | `false` | The existing OpenTelemetry Operator reconciles the `OpenTelemetryCollector` resources |
    | `crds.installOtel` | `false` | The existing OpenTelemetry Operator's release owns the OpenTelemetry CRDs |
    | `instrumentation.enabled` | `false`, when the workloads already reference an existing `Instrumentation` | Adapt that `Instrumentation` instead of adding a second one ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)) |
    | The target of `collectors.cluster.config.receivers.prometheus/otel_operator` | The existing OpenTelemetry Operator's metrics Service and port, such as `opentelemetry-operator.<namespace>:8443` | The reference values scrape `opentelemetry-kube-stack-opentelemetry-operator:8443`, the OpenTelemetry Operator that the chart deploys |

    Set the OpenTelemetry Collector image in the existing OpenTelemetry Operator's configuration, such as
    `manager.collectorImage` of the [OpenTelemetry Operator Helm chart][otel-operator-chart], and upgrade it to a
    version that supports the chart's `OpenTelemetryCollector` resources.
  - When the user only runs a Datadog Agent, without an OpenTelemetry Collector, ask the user before adopting level 1.
    With level 1 and [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors), the OpenTelemetry
    Collectors collect the Kubernetes metrics and the pod logs instead of the Datadog Agent, with different tags, which
    can break existing infrastructure monitors and dashboards
    ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). Levels 2 and 3 keep the Datadog Agent's infrastructure
    collection unchanged.
  - **Level 1 for APM only:** when the user adopts level 1 to migrate the SDKs, but wants to keep the Datadog Agent as
    the source of the pod logs and of the Kubernetes and host metrics, at least during the migration, turn off the
    collection of the OpenTelemetry Collectors instead of applying
    [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors). Otherwise, both collect the same
    logs and metrics, and every log line and every one of these metrics reaches Datadog twice. In the values of the
    OpenTelemetry Kube Stack Helm chart:

    | Value                                              | Set to  | What it would duplicate                                                                  |
    |----------------------------------------------------|---------|------------------------------------------------------------------------------------------|
    | `collectors.daemon.presets.logsCollection.enabled` | `false` | The container logs, which the Datadog Agent tails                                        |
    | `collectors.daemon.presets.kubeletMetrics.enabled` | `false` | The kubelet, pod, and container metrics                                                  |
    | `collectors.daemon.presets.hostMetrics.enabled`    | `false` | The host metrics                                                                         |
    | `collectors.cluster.enabled`                       | `false` | The Kubernetes cluster metrics and objects of the `cluster` OpenTelemetry Collector     |
    | `kubeStateMetrics.enabled`                         | `false` | The kube-state-metrics deployment that the `cluster` OpenTelemetry Collector scrapes     |

    When starting from this repository's [`values.yaml`][values], also remove these entries from the local copy of
    that values file. If you layer another values file over the reference file, remove them from the reference copy
    too: a values file can't remove a key of another one.

    | Entry under `collectors.daemon.config` | Why remove it |
    |---|---|
    | `service.pipelines.metrics/cadvisor` | It collects the cAdvisor container metrics independently of the presets: keeping it duplicates them even when all the values in the table are `false` |
    | `receivers.prometheus/cadvisor` | Only `metrics/cadvisor` uses it |
    | `processors.transform/cadvisor_labels`, `processors.groupbyattrs`, `processors.delta_to_rate/cadvisor` | Only `metrics/cadvisor` uses them |
    | `processors.delta_to_rate`, and its entry in `service.pipelines.metrics` | Its list only has the `k8s.pod.network.io` and `k8s.pod.network.errors` metrics of `kubelet_stats`: with the `kubeletMetrics` preset off, it converts nothing. Keep it when you add other counters to its list ([C-06](#c-06-convert-cumulative-metrics-to-delta)) |
    | `receivers.file_log`, `receivers.host_metrics`, `receivers.kubelet_stats` | They customize the receivers of the `logsCollection`, `hostMetrics`, and `kubeletMetrics` presets. With the presets off, no pipeline uses them |

    The OpenTelemetry Collector doesn't start the components that no pipeline uses, so the entries of the last three
    rows collect nothing. Remove them anyway: they make the rendered configuration look like it still collects the pod
    logs and the host and kubelet metrics, which misleads the review of the change and the audit of
    [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors). Restore them, with their presets,
    when you move this collection to the OpenTelemetry Collectors.

    Render the chart before deploying, and check that every component the `daemon` OpenTelemetry Collector declares is
    used by a pipeline, and that every component its pipelines use is declared: when you remove an entry of the table
    above, remove both its definition and its entries in the pipelines. On the rendered `OpenTelemetryCollector`
    resource as JSON, such as the `daemon` document of `helm template` converted to JSON, or
    `kubectl get opentelemetrycollector <helm-release-name>-daemon -o json` after the rollout, this prints the
    components used but not declared, with their pipeline and kind, then the unused components, and nothing when
    there are none ([instructions for coding agents](#instructions-for-coding-agents), step 4):

    ```sh
    jq -r '.spec.config as $c
      | ($c.service.pipelines // {}) as $p
      | def decl($k): $c[$k] // {} | keys;
        def uses($f): [$p[] | .[$f][]?] | unique;
        ($p | to_entries[] | .key as $n | .value
          | (.receivers[]? | select(. as $x | decl("receivers") + decl("connectors") | index($x) | not)
              | "\($n): receiver \(.) used, not declared"),
            (.processors[]? | select(. as $x | decl("processors") | index($x) | not)
              | "\($n): processor \(.) used, not declared"),
            (.exporters[]? | select(. as $x | decl("exporters") + decl("connectors") | index($x) | not)
              | "\($n): exporter \(.) used, not declared")),
        (($c.service.extensions // [])[] | select(. as $x | decl("extensions") | index($x) | not)
          | "service.extensions: \(.) used, not declared"),
        (("receivers", "processors", "exporters") as $k | decl($k)[] | select(. as $x | uses($k) | index($x) | not)
          | "\($k): \(.) declared, not used"),
        (decl("connectors")[] | select(. as $x | (uses("exporters") | index($x)) and (uses("receivers") | index($x)) | not)
          | "connectors: \(.) not used as both an exporter and a receiver"),
        (decl("extensions")[] | select(. as $x | $c.service.extensions // [] | index($x) | not)
          | "extensions: \(.) declared, not used")' daemon-collector.json
    ```

    Also set `collectors.daemon.presets.logsCollection.storeCheckpoints: false`, which this repository's
    [`values.yaml`][values] sets to `true`. In chart 0.27.3 to 0.29.0 at least, `storeCheckpoints: true` adds the
    `varlibotelcol` volume mount to the `daemon` OpenTelemetry Collector even when `logsCollection.enabled` is `false`,
    but adds its volume only when `logsCollection.enabled` is `true`
    ([opentelemetry-helm-charts#2596][kube-stack-2596]). The OpenTelemetry Operator then rejects the
    `OpenTelemetryCollector` resource, and `helm upgrade` fails with
    `spec.volumes in body must be of type array: "null"`. Set `storeCheckpoints` back to `true` when you turn the log
    collection back on, and remove this setting once the deployed chart version includes the fix.

    The `daemon` OpenTelemetry Collector then receives the OTLP telemetry of the SDKs and reports its own health.
    Keep its `logs` pipeline with the `otlp` receiver, even when no SDK exports logs over OTLP yet: it receives the
    logs of the SDKs that do ([S-10](#s-10-send-each-log-line-to-datadog-once)), such as `dd-java-agent`.
    Move the logs or the infrastructure metrics later, as a separate step: restore their receiver and pipeline
    configuration, turn on the corresponding values, and apply A-01 together. The
    OpenTelemetry Collectors then also need a default `deployment.environment.name` for this telemetry, set with
    `action: insert` ([C-11](#c-11-set-the-deployment-environment)).

### C-15: Export to Datadog's OTLP intake with the OTLP HTTP exporter

- **Target:** an upstream OpenTelemetry Collector
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
  It replaces [C-01](#c-01-export-to-datadog-with-the-datadog-exporter). The DDOT Collector exports with the
  Datadog exporter of C-01. SDKs that export to the same intake without an OpenTelemetry Collector follow
  [S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog).
- **Recommendation:** with an upstream OpenTelemetry Collector, export to Datadog's OTLP intake with the
  `otlp_http` exporter. Datadog recommends it for the OpenTelemetry Collectors that you manage yourself
  ([Datadog OpenTelemetry Collector setup][dd-collector-setup]). On the `app.ddog-gov.com` and `us2.ddog-gov.com`
  sites, which have no OTLP intake, keep the Datadog exporter and the Datadog connector instead (C-01, C-02).
- **Requirement:** an `otlp_http` exporter to `https://otlp.<DD_SITE>`, with the API key in its `dd-api-key` header,
  read from a Kubernetes Secret, and the `dd-otel-metric-config` header. Every pipeline that exports to Datadog uses
  it.
- **Requirement: pair it with the `span_metrics` connector, never with the Datadog connector.** The `span_metrics`
  connector computes the APM RED metrics for this exporter
  ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). The Datadog
  connector only works with the Datadog exporter: through the OTLP HTTP exporter, its output produces no APM RED
  metrics (the connector and exporter table of [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)).
- **Fix:** from `defaultCRConfig.env` and `defaultCRConfig.config.exporters.otlp_http` in `upstream/values.yaml`:

  ```yaml
  env:
    - name: DD_API_KEY
      valueFrom:
        secretKeyRef: { name: datadog-secret, key: api-key }
    - name: DD_SITE
      valueFrom:
        secretKeyRef: { name: datadog-secret, key: dd-site, optional: true }
  config:
    exporters:
      otlp_http:
        endpoint: https://otlp.${env:DD_SITE:-datadoghq.com}
        headers:
          dd-api-key: ${env:DD_API_KEY}
          # Maps resource attributes and instrumentation scope metadata to Datadog metric tags.
          dd-otel-metric-config: >-
            { "resource_attributes_as_tags": true, "instrumentation_scope_metadata_as_tags": true }
        compression: zstd
        compression_params:
          level: 3
        sending_queue:
          batch:
            sizer: bytes
            min_size: 2097152
            max_size: 4194304
  ```

  The settings, from the [Datadog OpenTelemetry Collector setup][dd-collector-setup] and the
  [OTLP intake documentation][dd-otlp-intake]:
  - `compression_params.level: 3`: the default `zstd` level is the lowest.
  - The batches of 2 MiB to 4 MiB stay under the intake's limits for uncompressed payloads: 15 MiB for traces, and
    5.1 MiB for metrics and for logs. The intake answers HTTP 413 to a larger payload: reduce the sizes then.
  - The traces intake accepts OTLP over HTTP only, with Protobuf or JSON. Don't export to it with the gRPC `otlp`
    exporter.
  - The intake requires the `otlp_http` exporter of OpenTelemetry Collector Contrib v0.154.0 or later, or that
    version of the component in a custom build. Take the image of the reference configuration from
    `opentelemetry-operator.manager.collectorImage` in `upstream/values.yaml`.
- **Requirement:** the metrics reach the intake with delta temporality. The intake accepts cumulative monotonic sums
  and cumulative histograms, then drops them
  ([OTLP metrics intake][dd-otlp-intake-metrics]). Keep `cumulative_to_delta` in every metrics pipeline
  ([C-06](#c-06-convert-cumulative-metrics-to-delta)), and the delta temporality preference of the SDKs
  ([S-04](#s-04-export-delta-metrics)).
- **Requirement:** the telemetry carries its host and Kubernetes attributes before it leaves the OpenTelemetry
  Collector. Datadog documents no fallback hostname for the OTLP intake, unlike the Datadog exporter
  ([hostname mapping][dd-hostname-mapping]). Keep the `resource_detection` and `k8s_attributes` processors, and
  `k8s.node.name` ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs),
  [hostname tagging over OTLP][dd-otlp-hostname-tagging]).
- **Conflicts:** when an upstream OpenTelemetry Collector already exports to Datadog with the Datadog exporter and
  the Datadog connector, it produces the APM RED metrics: both are components of OpenTelemetry Collector Contrib,
  and Datadog doesn't require existing configurations to move
  ([Datadog exporter][dd-datadog-exporter]). Recommend this rule and C-16 to the user. Until the user approves, keep
  the pair, apply C-01 and C-02, and report it. With the user's approval, replace the exporter and its connector in
  the same change: with both pairs, every signal and every APM RED metric reaches Datadog twice, and with one
  component of each pair, no APM RED metrics are produced. While a Datadog Agent runs on the same nodes, set
  `host_metadata.enabled: false` on a kept `datadog` exporter of the `daemon` OpenTelemetry Collector: otherwise, it
  reports the node as a second host, next to the Datadog Agent's
  (`examples/export-to-datadog-jaeger-and-prometheus/values.yaml`).
- **Conflicts:** when the OpenTelemetry Collectors move to the DDOT Collector, replace this exporter and the
  `span_metrics` connector with the Datadog exporter and the Datadog connector (step 4 of the fix of
  [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)).
- **Conflicts:** keep the user's other exporters next to it, for example to export to another observability backend
  too.

### C-16: Compute APM RED metrics with the span metrics connector, before any sampling

- **Target:** an upstream OpenTelemetry Collector, with the OTLP HTTP exporter of
  [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter). It replaces
  [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling).
- **Requirement:** the traces received from the applications go to a `forward` connector and to the `span_metrics`
  connector. A second traces pipeline receives from `forward` and exports the traces. A `metrics/span_metrics`
  pipeline exports the metrics of the `span_metrics` connector to Datadog's OTLP intake, with the exporter of
  [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter).
- **Why:** Datadog doesn't compute RED metrics for the traces sent to the OTLP traces intake by default. Datadog
  recommends the `span_metrics` connector as their source, before any sampling processor, so that it counts every
  span ([trace metrics][dd-otel-trace-metrics]). These metrics feed the Software Catalog, the service page, and the
  resource page ([span metrics connector][dd-span-metrics-connector]).
- **Fix:** from `collectors.daemon.config.connectors` and `collectors.daemon.config.service.pipelines` in
  `upstream/values.yaml`. The dimensions are those of Datadog's
  [span metrics connector configuration][dd-span-metrics-connector]:

  ```yaml
  connectors:
    forward: {}
    span_metrics:
      # Spans without service.name are ignored
      aggregation_temporality: AGGREGATION_TEMPORALITY_DELTA
      add_resource_attributes: true
      histogram:
        exponential: {}
        unit: s
      dimensions:
        # Unified Service Tagging
        - name: deployment.environment.name
        - name: service.version
        - name: http.response.status_code
        # Container tags
        - name: container.id # Required for correct aggregation
        # Host name inference
        - name: aws.ecs.launchtype
        - name: aws.ecs.task.arn
        - name: cloud.provider
        - name: cloud.account.id
        - name: host.id
        - name: host.name
        - name: k8s.node.name
        - name: k8s.cluster.name
        - name: azure.resourcegroup.name
        # Peer service inference
        - name: aws.s3.bucket
        - name: db.namespace
        - name: messaging.destination.name
        - name: messaging.system
        - name: server.address
        # Operation name inference
        - name: operation.name
        - name: http.request.method
        - name: http.method
        - name: db.system
        - name: messaging.operation
        - name: rpc.system
        - name: rpc.service
        - name: faas.invoked_provider
        - name: faas.invoked_name
        - name: faas.trigger
        - name: graphql.operation.type
        - name: network.protocol.name
        # Resource name inference
        - name: resource.name
        - name: http.route
        - name: messaging.destination
        - name: rpc.method
        - name: graphql.operation.name
        - name: db.statement
        - name: db.query.text
  service:
    pipelines:
      traces:
        receivers: [otlp]
        processors: [resource_detection/env]
        exporters: [forward, span_metrics]
      traces/sampling:              # add sampling processors here, after the connectors
        receivers: [forward]
        exporters: [otlp_http]
      metrics/span_metrics:
        receivers: [span_metrics]
        exporters: [otlp_http]
  ```

  Keep all the dimensions: Datadog derives the host tags, the peer services, and the Datadog APM operation names and resources
  from them ([span metrics connector][dd-span-metrics-connector]). `add_resource_attributes` only copies resource
  attributes, so span attributes such as `operation.name`, `resource.name`, `http.route`, and
  `http.response.status_code` reach the metrics only as dimensions. Keep the dimensions that an existing
  `span_metrics` connector already declares, and add the missing ones. `db.statement` and `db.query.text` can hold raw
  SQL queries: when an SDK doesn't sanitize them, each distinct query adds series to the APM RED metrics and a Datadog
  APM resource. After the rollout, count the series of each service, for example with the `trace.*` metrics of its
  database spans in the Metrics Summary, and compare them with the number of distinct queries that the service runs.
  When the count grows with the query parameters, tell the user, and ask before removing these two dimensions. After
  a removal, check the Datadog APM resource names of the database spans: how Datadog names them without these
  dimensions isn't verified.

  TODO: decide whether the reference configuration keeps `db.statement` and `db.query.text` (OTEL-3542). Once
  decided, update this rule and `collectors.daemon.config.connectors.span_metrics` in `values.yaml.tmpl`, then remove
  this TODO.
- **Conflicts:** move any existing `tail_sampling` or `probabilistic_sampler` processor from the `traces` pipeline to
  `traces/sampling`. When the SDKs sample the traces, the connector only counts the sampled ones: keep the
  `parentbased_always_on` sampler of [O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector).
- **Conflicts:** compute the RED metrics from one source only. With the `span_metrics` connector, remove the
  `compute_stats` header from the exporters that send traces to Datadog, don't set `instrumentation_metrics_calc` in
  the `dd-otel-metric-config` header, and don't run the Datadog connector on the same spans. Otherwise, Datadog
  computes the RED metrics from both sources ([trace metrics][dd-otel-trace-metrics],
  [Datadog OpenTelemetry Collector setup][dd-collector-setup]).
- **Conflicts:** when a workload that keeps a Datadog SDK calls a migrated workload, the Datadog SDK makes the head
  sampling decision of the trace, and sends it in the `traceparent` header. By default, the Datadog SDKs keep the traces at
  the rates that the Datadog Agent sends them, which aim at about 10 traces per second in total for the Datadog
  Agent's node ([ingestion mechanisms][dd-ingestion-mechanisms]). The upstream
  SDK of the migrated workload follows that decision with `parentbased_always_on`
  ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)), and doesn't record the spans of the dropped
  traces. The `span_metrics` connector then counts only the kept requests, and the RED metrics of the migrated
  workload are too low. The Datadog Agent still counts all the requests of the workloads that keep a Datadog SDK.
  Observed on 2026-12-14, with an nginx `service-proxy` with the Datadog module at the root of the traces: the
  hits of the three migrated services dropped by half or more after the migration, while `trace.nginx.request.hits`
  stayed the same. Choose with the user, in this order of preference:
  1. **Migrate the root workload first,** when it has an upstream SDK
     ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)).
     Roll out from the workloads that receive the external traffic toward the ones they call.
  2. **Keep every trace in the root workloads that keep a Datadog SDK,** for the time of the migration: set
     `DD_TRACE_SAMPLING_RULES='[{"sample_rate":1}]'` in the workload's environment
     ([ingestion mechanisms][dd-ingestion-mechanisms]), or, with the nginx module, `datadog_sample_rate 1.0;` in the
     `http` block of the nginx configuration ([nginx-datadog configuration][nginx-datadog-sample-rate]). The rate
     limit of the Datadog SDKs, `DD_TRACE_RATE_LIMIT`, still applies: 100 traces per second per service instance by
     default. This raises the volume of ingested spans from these workloads: tell the user.
  3. **Accept the lower RED metrics** of the migrated workloads, and report them as undercounted.

  The recommended option is the first one that applies. Report the choice. Don't set `always_on` in the migrated
  workload to work around it: it would export the spans of the traces that the root drops, as traces without their
  root span.
- **Conflicts:** with a gateway OpenTelemetry Collector, run the connector in each OpenTelemetry Collector that
  receives the unsampled spans. A gateway that receives already sampled spans undercounts the RED metrics
  ([trace metrics][dd-otel-trace-metrics]).
- **Conflicts:** when the existing configuration has a `span_metrics` connector, check where its metrics go, as in the
  connector and exporter table of
  [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling):
  - **To Datadog through the `datadog` exporter:** this path produces custom metrics, and no APM RED metrics. Export
    the `metrics/span_metrics` pipeline with the OTLP HTTP exporter instead. Before the change, list the dashboards
    and monitors that query `traces.span.metrics.*`, and tell the user.
  - **To Datadog through the OTLP HTTP exporter:** keep it, with the dimensions above.
  - **To another observability backend only**, for example through a Prometheus exporter: keep it, and add a second
    connector for Datadog, such as `span_metrics/datadog`, with the dimensions above.
- **Verify:** after the first traces arrive, query the RED metrics of each migrated service, for example
  `sum:trace.http.server.request.hits{env:<env>} by {service}.as_count()`, and open its service page in Datadog APM.
  Datadog names these metrics after the Datadog APM operation names it derives from the OpenTelemetry semantic conventions, such
  as `trace.http.server.request.hits` for HTTP server spans. Observed on 2026-12-14 with upstream OpenTelemetry Collector Contrib 0.166.0,
  the upstream SDKs of Java, Node.js, Python, and Go, and `datadoghq.eu`, in two dry runs. The spans of kind
  `INTERNAL` got the Datadog APM operation name `Internal`. The Datadog documentation doesn't describe this mapping
  ([known gaps](#known-gaps)). Compare the hits with the RED metrics of the workload before the migration, over
  the same traffic: a lower count after the migration is the sign of the sampling conflict above.

### C-17: Write the OpenTelemetry Collector's logs in JSON

- **Target:** the logs of every OpenTelemetry Collector that you configure, on Kubernetes and in Docker Compose, and of
  the OpenTelemetry Operator. The setting depends on the component:

  | Component | Log format | `datadog.log.source` |
  |---|---|---|
  | DDOT Collector (`datadog/ddot-collector`) | Text format of the Datadog Agent. It ignores `encoding: json` | `agent` |
  | Upstream OpenTelemetry Collector | JSON, with `encoding: json` | `go` |
  | DDOT Full-Host Profiler (`datadog/ddot-ebpf`) | JSON, with `encoding: json` | `go` |
  | OpenTelemetry Operator | JSON, by default | `go` |

- **Requirement for the DDOT Collector:** the log source is `agent`. On Kubernetes, `defaultCRConfig.podAnnotations` in
  [`values.yaml`][values] sets it for the `daemon` and `cluster` DDOT Collectors:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.defaultCRConfig.podAnnotations snippet-path=.defaultCRConfig.podAnnotations mode=exact sha=945eff2b678b -->
  ```yaml
  defaultCRConfig:
    podAnnotations:
      resource.opentelemetry.io/datadog.log.source: agent
  ```

  In Docker Compose, set the same name and value as a label of the DDOT Collector service.
- **Requirement for the other OpenTelemetry Collectors:** `service.telemetry.logs.encoding` is `json`, and the log source
  is `go`. `defaultCRConfig` in `upstream/values.yaml` sets both for the `daemon` and `cluster` OpenTelemetry Collectors.
  An OpenTelemetry Collector that doesn't inherit `defaultCRConfig`, such as the DDOT Full-Host Profiler of
  `collectors.host-profiler` with `inheritDefaultCRConfig: false`, sets them in its own `config.service.telemetry` and
  `podAnnotations`:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/upstream/values.yaml path=.defaultCRConfig.config.service.telemetry.logs snippet-path=.service.telemetry.logs mode=exact sha=409c9626c7d0 -->
  ```yaml
  service:
    telemetry:
      logs:
        encoding: json
  ```

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/upstream/values.yaml path=.defaultCRConfig.podAnnotations snippet-path=.defaultCRConfig.podAnnotations mode=exact sha=105deba9a441 -->
  ```yaml
  defaultCRConfig:
    podAnnotations:
      resource.opentelemetry.io/datadog.log.source: go
  ```

- **Requirement for the OpenTelemetry Operator:** the log source is `go`, in
  `opentelemetry-operator.manager.podAnnotations`. It already writes JSON: it uses the production mode of
  controller-runtime's `zap` logger unless its `--zap-devel` flag is set.

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.["opentelemetry-operator"].manager.podAnnotations snippet-path=.["opentelemetry-operator"].manager.podAnnotations mode=exact sha=105deba9a441 -->
  ```yaml
  opentelemetry-operator:
    manager:
      podAnnotations:
        resource.opentelemetry.io/datadog.log.source: go
  ```

- **How the annotation works:** the `k8s_attributes` processor of the `daemon` OpenTelemetry Collector reads it
  (`otel_annotations: true`, set by the chart's `kubernetesAttributes` preset) and sets the `datadog.log.source` resource
  attribute, as for the application pods of
  [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs).
- **Why:** without a `datadog.log.source`, these logs get `source:otlp_log_ingestion`, and no pipeline sets their status:
  every line keeps the status `info`, including the errors.
  - **DDOT Collector:** its lines look like `2026-12-23 15:10:48 UTC | OTELCOL | WARN | (<file>:<line> in <function>) |
    <message>`. The Datadog Agent logs pipeline ([`agent.yaml` in integrations-core][dd-agent-logs-pipeline]) parses
    this format, and the Go logs pipeline doesn't. The DDOT Collector 7.87.0 writes the same lines with
    `encoding: json`, and with `DD_LOG_FORMAT_JSON=true` (tested on 2026-12-23). OTEL-3555 tracks it. Once it's fixed,
    set `encoding: json` on the DDOT Collector too, and check which source gives the right status.
  - **Upstream OpenTelemetry Collector:** the default encoding is `console`
    ([`otelconftelemetry/factory.go`](https://github.com/open-telemetry/opentelemetry-collector/blob/main/service/telemetry/otelconftelemetry/factory.go)),
    a text line that Datadog doesn't parse, and each line of a stack trace becomes its own log. In JSON, Datadog takes
    the message from the `msg` key, turns the other keys into attributes, and keeps a stack trace in its log record.
    With `datadog.log.source: go`, the Go logs pipeline maps `level` to the status (`warn`, `error`). Tested on
    2026-12-22 with upstream OpenTelemetry Collector Contrib 0.166.0
    ([cyrille-leclerc/retail-store-sample-app#8](https://github.com/cyrille-leclerc/retail-store-sample-app/pull/8)).
  - **`go` is a workaround:** no Datadog logs integration pipeline exists for the upstream OpenTelemetry Collector or the
    OpenTelemetry Operator. OTEL-3549 tracks it. Once it exists, replace `go` with its source in the `podAnnotations` keys
    above and in this rule.
- **Limits:** the Kubernetes client library of the OpenTelemetry Collectors, `client-go`, logs through `klog` in its own
  text format, such as `E1222 21:58:40.266755 1 retrywatcher.go:176] "Watch failed"`, whatever these settings. These
  lines keep the status `info`, with `go` and with `agent`. The Go logs pipeline doesn't map the `stacktrace` and `error`
  keys to `error.stack` and `error.message` either (OTEL-3549).
- **Moving an upstream OpenTelemetry Collector to the DDOT Collector:** the DDOT Collector 7.87.0 ignores these settings of
  `service.telemetry.logs`, without an error: `encoding`, `output_paths`, `initial_fields`, and `disable_caller`
  (OTEL-3555, tested on 2026-12-23). It applies `level` and `processors`. When the existing configuration has one of
  the ignored settings, tell the user: a tool that parses the JSON lines, or reads the file of `output_paths`, stops
  working. Change `datadog.log.source` from `go` to `agent` in the same change as the image.
- **Conflicts:** keep an existing `json` encoding, and an existing `level`. For an upstream OpenTelemetry Collector, change
  `console` to `json` unless a tool that reads its logs requires `console`: then keep it, and tell the user. Change `go`
  to `agent` on a DDOT Collector: earlier versions of [`values.yaml`][values] set `go`. Keep another existing
  `datadog.log.source` annotation when a Datadog pipeline parses its source and the format of these logs.

## OpenTelemetry Operator and `Instrumentation` rules

Apply this section only to workloads instrumented through OpenTelemetry Operator injection. For an SDK installed and
configured manually, follow [Install or reuse one SDK](#2-install-or-reuse-one-sdk) and put the resulting environment
variables in the workload container instead of an `Instrumentation` custom resource.

### O-01: Use the DDOT SDK images in the `Instrumentation` custom resource

- **Requirement:** the `Instrumentation` custom resource uses the DDOT SDK images instead of the upstream OpenTelemetry
  ones. Take the current tags from `instrumentation.<language>.image` in [`values.yaml`][values]:

  | Language | Upstream image                          | DDOT SDK image                                    |
  |----------|-----------------------------------------|---------------------------------------------------|
  | .NET     | `otel/autoinstrumentation-dotnet`       | `datadog/dd-otel-autoinstrumentation-dotnet`      |
  | Java     | `otel/autoinstrumentation-java`         | `datadog/dd-otel-autoinstrumentation-java`        |
  | Node.js  | `otel/autoinstrumentation-nodejs`       | `datadog/dd-otel-autoinstrumentation-js`          |
  | Python   | `otel/autoinstrumentation-python`       | `datadog/dd-otel-autoinstrumentation-python`      |

  The same upstream images are also published as
  `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-<language>`, which `instrumentation.<language>.image`
  in [`../upstream/values.yaml`](../upstream/values.yaml) uses; `otel/autoinstrumentation-<language>` is their copy on
  Docker Hub. Recognize both as upstream images.

- **Conflicts:** to migrate workloads one at a time, create a second `Instrumentation` custom resource with the DDOT
  SDK images instead of modifying the existing one, and point each migrated workload's annotation at it
  (`<namespace>/<name>`).
- **Detection:** a workload whose `instrumentation.opentelemetry.io/inject-<language>` annotation points to an
  `Instrumentation` resource with a DDOT SDK image already runs a DDOT SDK, a Datadog SDK that the `Instrumentation`
  resource's `env` activates ([S-01](#s-01-enable-the-ddot-sdks)). When a Datadog feature checks for an installed
  Datadog SDK, for example to set up App & API Protection ([S-06](#s-06-enable-optional-datadog-features-per-workload)),
  treat this workload as having one, and read the SDK version for the feature's minimum version from the image tag in
  the `Instrumentation` resource. Don't install a Datadog SDK in the image, and keep the
  `admission.datadoghq.com/enabled: "false"` label so that Single Step Instrumentation doesn't inject one
  ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)).

### O-02: Configure the .NET CLR profiler

- **Requirement:** the OpenTelemetry Operator sets `CORECLR_PROFILER` to the upstream OpenTelemetry profiler's CLSID,
  so the `dotnet` section must override it with the Datadog profiler's CLSID:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.dotnet.env snippet-path=.dotnet.env mode=exact sha=be75f1d6ddd0 -->
  ```yaml
  dotnet:
    env:
      - name: CORECLR_PROFILER
        value: "{846F5F1C-F9AE-4B07-969E-05C26BC060D8}"
      - name: CORECLR_PROFILER_PATH
        value: /otel-auto-instrumentation-dotnet/linux/Datadog.Trace.ClrProfiler.Native.so
      # On musl/Alpine application containers, use the linux-musl subdirectory instead:
      # value: /otel-auto-instrumentation-dotnet/linux-musl/Datadog.Trace.ClrProfiler.Native.so
      - name: DD_DOTNET_TRACER_HOME
        value: /otel-auto-instrumentation-dotnet
      # Logs are collected from the standard output (S-10)
      - name: DD_LOGS_OTEL_ENABLED
        value: "false"
  ```

### O-03: Size the Python auto-instrumentation volume

- **Requirement:** for Python injection by the OpenTelemetry Operator, use the DDOT SDK for Python image from
  [`values.yaml`][values], version `4.16.1-preview` or later. These images fit the OpenTelemetry Operator's default
  200 Mi auto-instrumentation volume. Upgrade older images before using that default volume.
- **Alpine/musl workloads:** add the pod-template annotation
  `instrumentation.opentelemetry.io/otel-python-platform: "musl"` (glibc is the default). See
  [Auto-instrumenting a Python musl based container](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/#annotations-python-musl).

<a id="o-04-point-the-sdks-at-the-daemon-opentelemetry-collector"></a>

### O-04: Point the SDKs at the `daemon` OpenTelemetry Collector

- **Requirement:** `spec.exporter.endpoint` is the `daemon` OpenTelemetry Collector Service's OTLP HTTP endpoint,
  `http://<helm-release-name>-daemon-collector.<namespace>.svc.cluster.local:4318`. This Service must be node-local
  ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)).
- **Requirement:** `spec.sampler.type: parentbased_always_on` and `spec.propagators: [tracecontext, baggage]`. Sample
  in the OpenTelemetry Collector instead ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)).
  During a migration from the Datadog SDKs, check that the workloads that still run Datadog SDKs propagate
  `tracecontext` ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).
- **Go:** `dd-trace-go` v2.12.0 doesn't map `baggage` from `OTEL_PROPAGATORS`, so `spec.propagators` drops the W3C
  baggage of Go workloads, with an `Invalid configuration: "baggage" is not supported` warning at startup. Set
  `DD_TRACE_PROPAGATION_STYLE=tracecontext,baggage` on the Go workloads, as the Go item of
  [S-13](#s-13-migrate-workloads-from-the-datadog-sdks) explains (reproduced again on 2026-12-18, OTEL-3536). Add it to
  the `env` of each Go workload's container, in its workload manifest. `instrumentation.env` in `values.yaml` applies
  to every language, and the container `env` takes precedence over the `Instrumentation`'s `spec.env`:

  ```yaml
  # Go workloads only. Workaround: dd-trace-go v2.12.0 doesn't map baggage from OTEL_PROPAGATORS (S-13, OTEL-3536).
  # Remove it once dd-trace-go maps baggage in propagationMapping.
  - name: DD_TRACE_PROPAGATION_STYLE
    value: tracecontext,baggage
  ```

  When the `Instrumentation`'s `spec.env` keeps the `datadog` style for the workloads that don't propagate
  `tracecontext`, with `DD_TRACE_PROPAGATION_STYLE=datadog,tracecontext,baggage`
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)), don't add this override: the Go workloads already get
  `baggage` from that value, and the override would drop the `datadog` style and disconnect their traces at these
  workloads. Add the override when you remove the `datadog` style from `spec.env`.
- **Conflicts:** if the user samples in the SDKs on purpose, keep their sampler and say so in the report: the APM RED
  metrics then only count the sampled traces.
- **Conflicts:** replace an `always_on` sampler with `parentbased_always_on`. Both keep every trace that starts in the
  workload, and `parentbased_always_on` also follows the sampling decision of the caller. With the `span_metrics`
  connector of an upstream OpenTelemetry Collector, when the caller keeps a Datadog SDK, that decision lowers the RED
  metrics: apply the sampling conflict of
  [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling). With the Datadog
  connector of the DDOT Collector, the effect of that decision on the RED metrics isn't verified ([known
  gaps](#known-gaps)).
- **Conflicts:** the notes that the OpenTelemetry Kube Stack Helm chart prints after an installation also list the
  OTLP endpoint of the `cluster` OpenTelemetry Collector for the SDKs configured manually. Use the `daemon`
  OpenTelemetry Collector endpoint for every workload, as this rule requires
  ([C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node),
  [C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)).

### O-05: Annotate workloads, and prevent double instrumentation

- **Requirement:** each workload's pod template has the injection annotation and the
  `admission.datadoghq.com/enabled: "false"` label:

  ```yaml
  spec:
    template:
      metadata:
        annotations:
          # <language>: dotnet, java, nodejs, python. Use inject-sdk for Go and for SDKs bundled in the image.
          instrumentation.opentelemetry.io/inject-<language>: <namespace>/<instrumentation-name>
        labels:
          admission.datadoghq.com/enabled: "false" # label values are strings: keep the quotes
  ```

- **Why:** the label stops the Datadog Cluster Agent's Admission Controller from also instrumenting the pod. It must be
  a label: the Datadog Cluster Agent's Admission Controller only reads pod labels, so a `podSelector` keyed on the
  OpenTelemetry annotations never matches.
- **Conflicts:** when the Helm charts of the workloads already set an injection annotation for another deployment, for
  example `inject-sdk` with the `Instrumentation` of another OpenTelemetry distribution, make the annotation a chart
  value, keep its current value as the default, and set the DDOT one, such as `inject-java`, in the values of the
  migrated environment. Changing the default switches the other deployment too. For example, `inject-java` with an
  `Instrumentation` that sets `OTEL_SDK_DISABLED=false` runs an OpenTelemetry Spring Boot starter of the image next to
  the injected DDOT SDK Java agent.
- **Rollout:** the OpenTelemetry Operator injects the SDK only into the pods created after the annotation or the
  `Instrumentation` changes. A change of the pod template restarts the pods when it's applied; a change of the
  `Instrumentation` alone needs `kubectl rollout restart`. While the old pods terminate, they keep sending with their
  previous SDK, and Datadog shows their data for minutes: count only the data of the new pods, after the rollout. A
  StatefulSet's new pod keeps the old name: tell the pods apart by `k8s.pod.uid`. `kubectl rollout status` returns at
  once for a workload without a readiness probe, and a rollout that times out leaves the old pod running next to the
  new one.
- **Verify:** a pod that the OpenTelemetry Operator instruments has the
  `opentelemetry-auto-instrumentation-<language>` init container. With the SDK in the image, there's none. Single
  Step APM Instrumentation adds a `datadog-lib-*` init container: both together mean two SDKs. No init container
  after a restart means that the annotation names no `Instrumentation`, or the wrong one, or that the webhook of the
  OpenTelemetry Operator isn't running. Observed in the Kubernetes dry runs of the `dd-apm` skills (2026-12), finding
  A-3 of [datadog-labs/agent-skills#257][dd-apm-skills-257].

### O-06: Instrument Go applications at compile time

- **Recommendation:** instrument Go applications at build time with [Orchestrion][orchestrion] for the DDOT SDK for
  Go. Compile-time instrumentation is recommended and optional: see the alternative below.
- **Requirement:** when the OpenTelemetry Operator configures Go applications, use the
  `instrumentation.opentelemetry.io/inject-sdk` annotation. It injects configuration without an SDK, because the
  application binary already contains the DDOT SDK for Go. It injects the OpenTelemetry configuration, such as the
  exporter endpoint, resource attributes, sampler, and propagators. It also injects every variable of the
  `Instrumentation`'s `spec.env`, including the `DD_*` variables of the Datadog-specific features of the DDOT SDKs
  ([S-01](#s-01-enable-the-ddot-sdks),
  [S-06](#s-06-enable-optional-datadog-features-per-workload)). It doesn't inject the language sections of the
  `Instrumentation`, such as `spec.java.env`.
- **Existing Go installations:** prefer DDOT SDK for Go `v2.12.0` or later, which supports the shared
  `OTEL_EXPORTER_OTLP_ENDPOINT` for traces ([dd-trace-go#5407][dd-trace-go-5407]). Earlier versions require
  `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=<collector endpoint>/v1/traces` for OTLP/HTTP. Keep that override until the SDK
  is upgraded and shared-endpoint trace delivery is verified.
- **Orchestrion integrations:** `orchestrion pin` imports `github.com/DataDog/dd-trace-go/orchestrion/all/v2` in
  `orchestrion.tool.go`, which instruments every supported library. With a web framework, both `net/http` and the
  framework then create a server span for each request, for example `net/http` and `gin-gonic/gin`, and the APM RED
  metrics count each request twice. Import only the integrations the application needs, next to
  `github.com/DataDog/dd-trace-go/v2/orchestrion` and `github.com/DataDog/dd-trace-go/v2/ddtrace/tracer`, such as
  `github.com/DataDog/dd-trace-go/contrib/gin-gonic/gin/v2` and `github.com/DataDog/dd-trace-go/contrib/database/sql/v2`.
  Without `all/v2`, also import `github.com/DataDog/dd-trace-go/contrib/log/slog/v2` for the trace IDs in the `log/slog`
  lines, and `github.com/DataDog/dd-trace-go/v2/profiler` for the Continuous Profiler, when the application uses them.
  Check `orchestrion.tool.go` again after each `orchestrion pin`, which imports `all/v2` again, also with
  `-validate`. Removing the `net/http` import alone doesn't help while `all/v2` stays. Observed again with a Gin
  service of the AWS retail store sample application in Docker Compose, with `dd-trace-go` v2.12.0 (2026-12-16). The
  `gorm` integration reports the GORM spans under a separate `gorm.db` service, and the `database/sql` integration
  under `mysql.db` for MySQL: the spans carry the `service.name` span attribute, and Datadog shows these services
  next to the service of the workload. `DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true` keeps the spans of
  the integrations under the service of the workload with the Datadog SDK; its effect on the OTLP spans of the DDOT
  SDK for Go isn't tested in this repository: check the service list in Datadog APM after setting it.
  `orchestrion pin` can also raise the `go`
  directive of `go.mod` and the versions of the OpenTelemetry modules: update the Go version of the image and of the
  tools that pin it, such as `.mise.toml`. With a new file in the `main` package, build the package (`go build .`), not
  `go build main.go`.
- **Build:** build the application with `orchestrion go build -o main .`, or with
  `go tool orchestrion go build -o main .` when `go.mod` pins Orchestrion as a Go tool.
- **One image for several deployments:** an image compiled with Orchestrion always starts the DDOT SDK for Go, also
  in the deployments that keep the upstream OpenTelemetry SDK for Go, such as Docker Compose. Select Orchestrion at
  build time, for example with a Docker build argument, and start the upstream SDK only in the builds without it, with
  `built.WithOrchestrion` of `github.com/DataDog/orchestrion/runtime/built`. Don't select the upstream SDK on the
  presence of an `OTEL_*` variable: the `inject-sdk` annotation sets `OTEL_SERVICE_NAME` and the OTLP endpoint, so both
  SDKs would run.

### Existing manually instrumented Go applications

For applications already using the Datadog Go SDK, keep the existing instrumentation and initialization
method. Upgrade only when required by the [DDOT compatibility requirements][dd-otlp-export], following the
SDK migration instructions when moving from v1 to v2. Existing manual instrumentation can be retained
when enabling DDOT.

- **Alternative:** when you don't use compile-time instrumentation with Orchestrion, configure the
  [OpenTelemetry SDK for Go][otel-go] from the standard
  [OpenTelemetry environment variables][otel-sdk-env-vars] instead of hard-coding the configuration in the
  application. The OpenTelemetry Operator's `inject-sdk` annotation, or an equivalent mechanism such as the container
  `env` of [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator),
  can then inject the configuration. For example:
  - build the resource with `resource.New` and the `resource.WithFromEnv()` option, which reads `OTEL_SERVICE_NAME`
    and `OTEL_RESOURCE_ATTRIBUTES`, or merge it with `resource.Default()`, which includes them;
  - create the exporters with the OTLP exporters' default options, which read the `OTEL_EXPORTER_OTLP_*` variables,
    or with the [`autoexport`][otel-go-autoexport] package, which also reads `OTEL_TRACES_EXPORTER`,
    `OTEL_METRICS_EXPORTER`, and `OTEL_LOGS_EXPORTER`;
  - set the propagators with the [`autoprop`][otel-go-autoprop] package, which reads `OTEL_PROPAGATORS`;
  - don't set an endpoint, protocol, or sampler in the code, because a value set in the code overrides the
    environment variable.

  The DDOT SDK features that the OpenTelemetry SDK for Go doesn't have, such as the `DD_*` features of
  [S-06](#s-06-enable-optional-datadog-features-per-workload), aren't available with this alternative.
- See also the [known gaps](#known-gaps) for Go.

### O-07: Use the upstream OpenTelemetry images in the `Instrumentation` custom resource

- **Target:** the workloads that run an upstream OpenTelemetry SDK injected by the OpenTelemetry Operator. It replaces
  [O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource) and
  [O-02](#o-02-configure-the-net-clr-profiler).
- **Requirement:** the `Instrumentation` custom resource uses the OpenTelemetry Operator's auto-instrumentation images.
  Take the current tags from `instrumentation.<language>.image` in `upstream/values.yaml`, and copy its
  `instrumentation.<language>.env` too, which turns off the host resource detectors
  ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)). At the time of writing:

  | Language | Image in `upstream/values.yaml` |
  |---|---|
  | .NET | `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-dotnet:1.20.0` |
  | Java | `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-java:2.34.0` |
  | Node.js | `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-nodejs:0.84.1` |
  | Python | `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-python:0.67b1` |

  Remove the DDOT settings from the `Instrumentation`: the `CORECLR_PROFILER`, `CORECLR_PROFILER_PATH`, and
  `DD_DOTNET_TRACER_HOME` overrides of O-02, and every `DD_*` variable
  ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)). The OpenTelemetry Operator sets the upstream CLR
  profiler for .NET by itself.
- **Requirement:** one SDK per process. The OpenTelemetry Operator doesn't detect an SDK that the image or the
  application code already starts, except for .NET. Check each language before annotating the workload. When both
  run, keep the injected SDK, which is the recommended option: its configuration stays in the `Instrumentation`, and
  the OpenTelemetry Operator updates it with its images. Before you turn off the application's SDK, list what its
  code configures and the injected SDK doesn't, such as an ID generator, a sampler, span processors, or extra
  exporters, and tell the user that these settings stop. For example, the injected Node.js SDK ignores an
  `AWSXRayIdGenerator` set in the application's `NodeSDK`. When the application needs these settings, keep its SDK
  instead, and change the workload's annotation to `inject-sdk`, which injects the configuration without an SDK.
  The sources are the OpenTelemetry Operator [v0.165.0](https://github.com/open-telemetry/opentelemetry-operator/tree/v0.165.0/internal/instrumentation)
  and the SDK versions of the images above:
  - **Java:** the OpenTelemetry Operator appends
    `-javaagent:/otel-auto-instrumentation-java-<container>/javaagent.jar` to `JAVA_TOOL_OPTIONS`, without checking
    for another `-javaagent`, and doesn't inject when `JAVA_TOOL_OPTIONS` uses `valueFrom`
    ([javaagent.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/javaagent.go)).
    Remove every other Java agent, such as `dd-java-agent` or a Java agent bundled in the image
    ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image) shows how to find one). The OpenTelemetry
    Spring Boot starter doesn't detect the upstream OpenTelemetry Java agent: it starts a second SDK, with a second exporter, unless
    `otel.sdk.disabled` is `true`
    ([OpenTelemetryAutoConfiguration.java](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.34.0/instrumentation/spring/spring-boot-autoconfigure/src/main/java/io/opentelemetry/instrumentation/spring/autoconfigure/OpenTelemetryAutoConfiguration.java)).
    The traces don't show it: in a dry run on 2026-12-14, with the upstream OpenTelemetry Java agent 2.34.0 and the starter 2.17.0, the
    starter logged `OpenTelemetry Spring Boot starter (2.17.0) has been started`, but every span had the upstream OpenTelemetry Java agent's
    resource, without duplicates. The upstream OpenTelemetry Java agent suppresses the starter's server spans, and the libraries that call
    `GlobalOpenTelemetry` get the upstream OpenTelemetry Java agent's instance. Find the starter in the application logs, and in the
    dependencies of the build.
    Remove the starter from the build, or set `otel.sdk.disabled: true` in the Spring configuration of the migrated
    deployment, or `otel.disabled: true` with the starter's declarative configuration
    ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image) shows both). Don't set `OTEL_SDK_DISABLED` in the environment for this: the upstream OpenTelemetry Java agent reads it too, and in Spring,
    environment variables take precedence over the configuration files. For the same reason, remove an
    `OTEL_SDK_DISABLED=false` from an `Instrumentation` that injects the upstream OpenTelemetry Java agent: it turns the starter back on
    ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)).
    **When the starter is the application's SDK, with the `inject-sdk` annotation,** keep it, and keep
    `OTEL_SDK_DISABLED` as it is: the starter reads the injected configuration through Spring's relaxed binding.
    Check these side effects:
    - The starter doesn't register its SDK as the global one
      ([OpenTelemetryAutoConfiguration.java at v2.17.0](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.17.0/instrumentation/spring/spring-boot-autoconfigure/src/main/java/io/opentelemetry/instrumentation/spring/autoconfigure/OpenTelemetryAutoConfiguration.java)).
      With `OTEL_JAVA_GLOBAL_AUTOCONFIGURE_ENABLED=true`, the libraries that call `GlobalOpenTelemetry`, such as
      `opentelemetry-aws-sdk-2.2-autoconfigure` or the Kiota HTTP client, start a second SDK in the same process, with
      its own resource and exporter. The spans aren't duplicated and the traces stay connected, so the duplicate check
      of [Verify and report](#verify-and-report) doesn't find it. To find it, group the spans of one
      `service.instance.id` by resource: the second SDK's resource has no `telemetry.distro.name` attribute. To fix
      it, register the starter's `OpenTelemetry` bean with `GlobalOpenTelemetry.set()` in the application code, then
      remove `OTEL_JAVA_GLOBAL_AUTOCONFIGURE_ENABLED`. This change needs the application team: report it as
      `blocked` until they make it.
    - Spring's relaxed binding also reads the `OTEL_RESOURCE_ATTRIBUTES_POD_NAME` and
      `OTEL_RESOURCE_ATTRIBUTES_NODE_NAME` variables that the OpenTelemetry Operator injects, and adds them as
      `pod.name` and `node.name` resource attributes, next to `k8s.pod.name` and `k8s.node.name`. They're harmless.
    - The starter exports the logs of Logback over OTLP by default, and not those of Log4j 2
      ([out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/)).

    Upstream OpenTelemetry instrumentation
    libraries that the application wires with `GlobalOpenTelemetry.get()`, such as `OkHttpTelemetry`, receive the
    upstream OpenTelemetry Java agent's instance, and the upstream OpenTelemetry Java agent suppresses most nested duplicate spans by default
    ([span suppression](https://opentelemetry.io/docs/zero-code/java/agent/disable/#instrumentation-span-suppression-behavior)).
    Check for duplicates anyway ([Verify and report](#verify-and-report)). A library wired with the starter's
    `OpenTelemetry` bean, such as `OkHttpTelemetry.builder(openTelemetry)` in a Spring `@Bean` method, gets a no-op
    instance once the starter is disabled. In a dry run on 2026-12-14, with the upstream OpenTelemetry Java agent 2.34.0, the OkHttp
    interceptors of that no-op instance kept the upstream OpenTelemetry Java agent's OkHttp instrumentation from running: the calls sent no
    `traceparent` header, and the traces of the called services were disconnected. With the upstream OpenTelemetry Java agent's instance,
    each call got two client spans. Skip the library instrumentation when the starter is disabled, for example
    when the bean is `OpenTelemetry.noop()`, and let the upstream OpenTelemetry Java agent instrument the library. This change is in the
    application code: when the application team owns it, report it as `blocked` for them (step 8 of
    [Instructions for coding agents](#instructions-for-coding-agents)), and tell the user that the traces stay
    disconnected until then. Application code that builds its own SDK
    must use the upstream OpenTelemetry Java agent's instance when `GlobalOpenTelemetry.isSet()` returns `true`
    ([GlobalOpenTelemetry](https://opentelemetry.io/docs/languages/java/api/#globalopentelemetry)).
  - **Node.js:** the OpenTelemetry Operator appends
    `--require /otel-auto-instrumentation-nodejs/autoinstrumentation.js` to `NODE_OPTIONS`, and doesn't inject when
    `NODE_OPTIONS` uses `valueFrom`
    ([nodejs.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/nodejs.go)).
    The script starts a `NodeSDK` with all the instrumentations of `@opentelemetry/auto-instrumentations-node`, which
    requires Node.js 22.15.0 or later in version 0.84.1
    ([package.json](https://github.com/open-telemetry/opentelemetry-js-contrib/blob/auto-instrumentations-node-v0.84.1/packages/auto-instrumentations-node/package.json)).
    Check the runtime with `node -v` in the container, and upgrade the image's Node.js when it's older, as part of
    the change. Node.js doesn't enforce this requirement: in a dry run on 2026-12-14, the injected SDK loaded
    without an error on Node.js 20.20.2, which it doesn't support. An `Instrumentation` without
    `spec.nodejs.image` uses the OpenTelemetry Operator's default image, whose version differs from
    `upstream/values.yaml`: version 0.83.1 with the OpenTelemetry Operator 0.165.0. Set the images of the table
    above explicitly.
    When the application also starts a `NodeSDK`, its global registration fails, and its exporters, ID generator,
    and other settings are ignored. The failure only shows with a diagnostic logger, such as
    `OTEL_LOG_LEVEL=debug`, as `Attempted duplicate registration of API: trace`. Its instrumentations are created
    too, and patch the same modules again. In the dry run, with the application's
    `@opentelemetry/auto-instrumentations-node` 0.80, this produced no duplicate spans. Gate the application's SDK
    and the creation of its instrumentations on the injected SDK anyway: skip them when
    `process.env.NODE_OPTIONS` contains `/otel-auto-instrumentation-nodejs/`. Remove a `--require` or `--import` of
    another SDK from `NODE_OPTIONS`.
  - **Python:** the OpenTelemetry Operator prepends its packages to `PYTHONPATH`, and sets
    `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` and the `otlp` exporter for traces, metrics, and logs when they're not
    set ([python.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/python.go)).
    Remove `opentelemetry-instrument` from the container command, and the application's calls that set a
    `TracerProvider`, `MeterProvider`, or `LoggerProvider`: the injected SDK sets them first, and the API ignores
    the second call with the warning `Overriding of current TracerProvider is not allowed`. Remove the application's
    explicit `*Instrumentor().instrument()` calls, or list these instrumentations in
    `OTEL_PYTHON_DISABLED_INSTRUMENTATIONS`. Binary packages of the image are built for one Python version: check
    that it matches the application's
    ([Python with the OpenTelemetry Operator](https://opentelemetry.io/docs/zero-code/python/operator/)).
  - **.NET:** the OpenTelemetry Operator sets `CORECLR_ENABLE_PROFILING`, `CORECLR_PROFILER`,
    `CORECLR_PROFILER_PATH`, `DOTNET_STARTUP_HOOKS`, `DOTNET_ADDITIONAL_DEPS`, `DOTNET_SHARED_STORE`, and
    `OTEL_DOTNET_AUTO_HOME`, and doesn't inject when the container already sets `OTEL_DOTNET_AUTO_HOME`
    ([dotnet.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/dotnet.go)).
    When the application also calls `AddOpenTelemetry()`, two providers listen to the same sources, and each span is
    exported twice. Choose one owner: remove `AddOpenTelemetry()`, or keep it and set
    `OTEL_DOTNET_AUTO_SETUP_SDK=false`. That setting doesn't cover the logs yet
    ([opentelemetry-dotnet-instrumentation#2086](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/issues/2086)),
    and it's documented as internal
    ([internal configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.20.0/docs/internal/config.md)):
    tell the user.
- **Requirement:** the OpenTelemetry Operator injects nothing into a pod in which a container already sets
  `OTEL_RESOURCE_ATTRIBUTES_NODE_NAME`, or that already has an instrumentation init container
  ([helper.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/helper.go)).
  The container `env` takes precedence over the `Instrumentation`: a container that sets its own
  `OTEL_EXPORTER_OTLP_ENDPOINT` keeps it ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)).
- **Conflicts:** to migrate workloads one at a time, create a second `Instrumentation` custom resource with these
  images instead of modifying the existing one, and point each migrated workload's annotation at it
  (`<namespace>/<name>`).
- **OTLP protocol:** `instrumentation.env` sets `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` for every language
  ([S-03](#s-03-use-a-compatible-otlp-transport)). An existing `instrumentation.nodejs.env` entry
  `OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf`, from earlier versions of `upstream/values.yaml`, is redundant:
  version 0.78.0 of the Node.js image exported traces over gRPC by default, and the `NodeSDK` of version 0.84.1 defaults
  to `http/protobuf` for every signal
  ([sdk-node utils.ts](https://github.com/open-telemetry/opentelemetry-js/blob/experimental/v0.302.0/experimental/packages/opentelemetry-sdk-node/src/utils.ts)).
  Remove it.

### O-08: Instrument Go applications with the OpenTelemetry SDK for Go

- **Target:** the Go workloads on the upstream OpenTelemetry SDK. It replaces
  [O-06](#o-06-instrument-go-applications-at-compile-time).
- **Requirement:** Go applications that already use the [OpenTelemetry SDK for Go][otel-go] keep it. Configure it from
  the standard environment variables, as in
  [Existing manually instrumented Go applications](#existing-manually-instrumented-go-applications), and annotate the
  workload with `instrumentation.opentelemetry.io/inject-sdk`, which injects this configuration without an SDK
  ([sdk-only.md](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/docs/auto-instrumentation/languages/sdk-only.md)).
- **Go applications without instrumentation:** choose with the user, following
  [Choosing Go auto-instrumentation](https://opentelemetry.io/docs/zero-code/go/choosing-auto-instrumentation/),
  which doesn't rank the options:
  - when you own the build, compile-time instrumentation with
    [`otelc`](https://github.com/open-telemetry/opentelemetry-go-compile-instrumentation), stable since v1.0.0
    ([compile-time instrumentation](https://opentelemetry.io/docs/zero-code/go/compile-time/));
  - without access to the build, eBPF instrumentation with
    [OBI](https://github.com/open-telemetry/opentelemetry-ebpf-instrumentation).
- **Requirement: with `otelc`, set `host.name` in containerized workloads.** `otelc` v1.3.0 always detects the host, so
  `host.name` is the name of the pod or container, and no setting turns this off
  ([`newResource`](https://github.com/open-telemetry/opentelemetry-go-compile-contrib/blob/03c228f/pkg/runtime/setup.go#L134-L143)).
  `OTEL_RESOURCE_ATTRIBUTES` takes precedence over the detected value. Set `host.name` there to the name that Datadog
  shows for the host:
  - **Kubernetes, through an OpenTelemetry Collector:** without the OpenTelemetry Operator, add
    `host.name=$(OTEL_RESOURCE_ATTRIBUTES_NODE_NAME)` to the `OTEL_RESOURCE_ATTRIBUTES` of
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator), which already defines this
    variable. The exported OpenTelemetry resource had this value (2026-12-31). The host that Datadog shows isn't checked.
  - **Kubernetes, through a Datadog Agent:** use the exact name that `agent hostname` prints in the Datadog Agent's
    pod. On a non-cloud cluster, it's `<node name>-<cluster name>` when the Datadog Agent has a cluster name:
    `host.name=$(OTEL_RESOURCE_ATTRIBUTES_NODE_NAME)-$(OTEL_RESOURCE_ATTRIBUTES_K8S_CLUSTER_NAME)`. Tested on
    2027-01-01 on k3s, with the Datadog Agent 7.85.5: this name gives one host, and the node name alone gives the spans
    and the metrics another host. Not tested on EKS, GKE, or AKS, where the Datadog Agent takes its name from the cloud
    provider.
  - **Docker, Docker Compose, or Amazon ECS:** use the name of the host that runs the containers, the same as the
    hostname of the Datadog Agent or the DDOT Collector when one runs there.

  On Kubernetes, in the manifest of the workload, under `spec.template.spec.containers[].env`. Keep the other variables
  and the other attributes of [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator), shown
  here as `<other attributes of S-08>`. Kubernetes only expands a variable that the list defines earlier:

  ```yaml
  - name: OTEL_RESOURCE_ATTRIBUTES_NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
  - name: OTEL_RESOURCE_ATTRIBUTES
    # Through an OpenTelemetry Collector. Through a Datadog Agent, set host.name to the output of `agent hostname`.
    value: <other attributes of S-08>,host.name=$(OTEL_RESOURCE_ATTRIBUTES_NODE_NAME)
  ```

  In Docker Compose, in `compose.yaml`, under `services.<service>.environment`:

  ```yaml
  services:
    pricing:
      environment:
        OTEL_SERVICE_NAME: pricing
        # DD_HOSTNAME: the same value as in the service of the Datadog Agent or the DDOT Collector
        OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=production,service.version=1.0.0,host.name=${DD_HOSTNAME}
  ```

  This is a workaround for
  [opentelemetry-go-compile-contrib#353](https://github.com/open-telemetry/opentelemetry-go-compile-contrib/issues/353)
  (OTEL-3575). Once `otelc` can turn the detector off, use that setting instead, as for the other languages in
  [S-14](#s-14-configure-the-upstream-opentelemetry-sdks).
- **Secrets in the command line:** `otelc` v1.3.0 also always sends the arguments of the process, in
  `process.command_args`. Don't pass secrets as command-line arguments to these applications
  ([opentelemetry-go-compile-contrib#353](https://github.com/open-telemetry/opentelemetry-go-compile-contrib/issues/353),
  OTEL-3575).
- **Export errors with `otelc`:** they're hidden by default, because its runtime logs are off unless `OTEL_LOG_LEVEL` is
  set ([configuration](https://github.com/open-telemetry/opentelemetry-go-compile-instrumentation/blob/main/docs/configuration.md)).
  An application whose exports all fail prints nothing. Set `OTEL_LOG_LEVEL=error` to check the export. Errors then
  appear as `OpenTelemetry SDK error` on the standard error. OTEL-3576 tracks documenting it upstream. For the other
  SDKs, see [S-17](#s-17-see-the-export-errors-of-the-sdks).

  On Kubernetes, in the manifest of the workload, under `spec.template.spec.containers[].env`:

  ```yaml
  - name: OTEL_LOG_LEVEL
    value: error
  ```

  In Docker Compose, in `compose.yaml`, under `services.<service>.environment`:

  ```yaml
  services:
    pricing:
      environment:
        OTEL_LOG_LEVEL: error
  ```
- **Logs with `otelc`:** it sets up the `LoggerProvider`, but its `log/slog` instrumentation only adds the trace and span
  IDs to the log lines, and doesn't export them
  ([otelcslog](https://github.com/open-telemetry/opentelemetry-go-compile-contrib/blob/03c228f/instrumentation/log/slog/otelcslog/README.md)).
  To export the `slog` logs over OTLP, add the handler of
  [`otelslog`](https://pkg.go.dev/go.opentelemetry.io/contrib/bridges/otelslog) in the application code, next to the
  existing handler when the application also needs its console output. Use the `otelslog` release that matches the
  OpenTelemetry modules of `otelc`, v0.21.0 for `otelc` v1.3.0: a later one can upgrade the OpenTelemetry API without the
  SDK. Send each log line once ([S-10](#s-10-send-each-log-line-to-datadog-once)).

  Add the module next to `go.mod`, before `go tool otelc pin`:

  ```sh
  go get go.opentelemetry.io/contrib/bridges/otelslog@v0.21.0
  ```

  Then set the handler at the start of `main`, in the file that holds it, such as `main.go`. It needs no
  `LoggerProvider` in the code: the handler uses the one that `otelc` registers. Replace the `slog.NewJSONHandler` of
  this example with the application's existing handler, and `pricing` with the service name:

  ```go
  package main

  import (
      "log/slog"
      "os"

      "go.opentelemetry.io/contrib/bridges/otelslog"
  )

  func main() {
      slog.SetDefault(slog.New(slog.NewMultiHandler(
          slog.NewJSONHandler(os.Stdout, nil), // the existing handler, for the console output
          otelslog.NewHandler("pricing"),      // exports the records over OTLP
      )))
      // The rest of main
  }
  ```

  [`slog.NewMultiHandler`](https://pkg.go.dev/log/slog#NewMultiHandler) needs Go 1.26, as `otelc` does. Without the
  console output, use `slog.New(otelslog.NewHandler("pricing"))`. When the application passes its own `*slog.Logger`
  around, build that logger with the same handlers. Tested on 2027-01-01 with `otelc` v1.3.0 and a local OTLP receiver:
  the records of `slog.Info` and `slog.InfoContext` arrived once on `/v1/logs`, with the trace ID inside a request, and
  the console output stayed.
- **Conflicts:** don't use the `instrumentation.opentelemetry.io/inject-go` annotation. Its project,
  [opentelemetry-go-instrumentation](https://github.com/open-telemetry/opentelemetry-go-instrumentation), is
  archived and merged into OBI. The annotation needs the `enable-go-instrumentation` feature gate of the
  OpenTelemetry Operator and a privileged sidecar, and its deprecation is proposed in
  [opentelemetry-operator#5488](https://github.com/open-telemetry/opentelemetry-operator/issues/5488). Remove this
  item when the OpenTelemetry Operator removes the annotation.
- **Conflicts:** compile a Go binary with one instrumentation tool. For a binary compiled with Orchestrion, or that
  uses `dd-trace-go`, apply
  [S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks).

## DDOT SDK environment rules

The [application workflow](#adapt-applications) owns DDOT SDK installation, activation, signal configuration,
destinations, compatibility, and verification. Put its resulting environment variables in the `Instrumentation`
custom resource's `spec.env` when the OpenTelemetry Operator configures the workload. Put them in the workload container's
environment when the SDK is installed and configured manually.

### S-01: Enable the DDOT SDKs

- **Requirement:** apply the activation settings of the DDOT SDKs from `instrumentation.env` in
  [`values.yaml`][values] to workloads adopting DDOT SDKs with OpenTelemetry semantic conventions and OTLP export.
  Verify the effective configuration at runtime; presence in `spec.env` is insufficient.

  Merge this fragment into the workload environment. The full shared environment configuration is under
  `instrumentation.env` in [`values.yaml`][values].

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.env mode=subset sha=4365e565794e -->
  ```yaml
  - name: OTEL_TRACES_EXPORTER
    value: otlp
  - name: DD_TRACE_OTEL_ENABLED
    value: "true"
  - name: DD_LOGS_OTEL_ENABLED
    value: "true"
  - name: DD_METRICS_OTEL_ENABLED
    value: "true"
  - name: DD_TRACE_OTEL_SEMANTICS_ENABLED
    value: "true"
  - name: DD_LOGS_INJECTION
    value: "true"
  - name: OTEL_TRACES_SPAN_METRICS_ENABLED
    value: "false"
  ```

  `DD_LOGS_OTEL_ENABLED=true` in this list applies to Java, Node.js, and Ruby, and to Go workloads annotated with
  `inject-sdk`. For Python and .NET, set `DD_LOGS_OTEL_ENABLED=false` when the logs are collected from the standard
  output: `true` would send every log line twice ([S-10](#s-10-send-each-log-line-to-datadog-once)). The `dotnet` and
  `python` sections of the `Instrumentation` set it to `false`, and their `env` takes precedence over this list.
  Workloads annotated with `inject-sdk` only get this list, not the language sections: for a Python or .NET SDK
  bundled in the image, set `DD_LOGS_OTEL_ENABLED=false` in the container `env`, which takes precedence over the
  `Instrumentation`. `DD_LOGS_OTEL_ENABLED=true` keeps log injection on from the SDK versions listed in
  [S-10](#s-10-send-each-log-line-to-datadog-once).

- **Why:** together, these settings enable OpenTelemetry semantics and OTLP export for the signals supported by the
  selected SDK. `DD_TRACE_OTEL_ENABLED=true` alone does not switch trace export from the Datadog protocol to OTLP.
  `OTEL_TRACES_SPAN_METRICS_ENABLED=false` stops the SDK from computing span stats, so the Datadog connector of the
  OpenTelemetry Collector computes the APM RED metrics of every service
  ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)).
- **Fix:** merge the variables from `instrumentation.env` in [`values.yaml`][values], preserving other list entries.
  Enable traces, metrics, and logs. Install the packages required by the selected SDK for those signals, from the
  [OpenTelemetry API support][dd-otel-api] page. For example, the DDOT SDK for Python needs the `opentelemetry-sdk`
  and `opentelemetry-exporter-otlp` packages for metrics and logs, which the `ddtrace` package doesn't install, but
  its `opentelemetry` extra does, for example `ddtrace[opentelemetry]==4.17.2`. For
  logs, also choose one log path per workload ([S-10](#s-10-send-each-log-line-to-datadog-once)).
- **Python: pin `opentelemetry-api` below 1.46 for OTLP logs.** The `opentelemetry` extra doesn't cap the
  OpenTelemetry packages, so a new install resolves `opentelemetry-api` 1.46 or later. `ddtrace` 4.17.x and 4.18.0
  import `opentelemetry._logs._internal`, which `opentelemetry-api` 1.46.0 removed: the SDK logs
  `OpenTelemetry Logs support is not available: No module named 'opentelemetry._logs._internal'.` at startup and
  exports no logs, while traces and metrics keep working (observed with `ddtrace` 4.17.3 and 4.18.0, and
  `opentelemetry-api` 1.46.2; 1.45.3 exports the logs). Pin `opentelemetry-api<1.46`, `opentelemetry-sdk<1.46`, and the
  `opentelemetry-exporter-otlp*` packages of the same release next to `ddtrace[opentelemetry]` in the image, for
  example in the application's `requirements.txt`:

  ```text
  ddtrace[opentelemetry]==4.17.3
  # Workaround for dd-trace-py#22793: remove these pins once the ddtrace release includes dd-trace-py#22498
  opentelemetry-api<1.46
  opentelemetry-sdk<1.46
  opentelemetry-exporter-otlp<1.46
  ```

  This is a workaround ([instructions for coding agents](#instructions-for-coding-agents), step 7): `main` fixes it with
  [dd-trace-py#22498](https://github.com/DataDog/dd-trace-py/pull/22498), which isn't on the 4.17 and 4.18 release
  branches ([dd-trace-py#22793](https://github.com/DataDog/dd-trace-py/issues/22793), OTEL-3532). Remove the pin once
  the selected `ddtrace` release includes the fix. The images of the OpenTelemetry Operator's Python injection bundle
  their own dependencies: check their startup log for the same warning.
- **Python:** with `ddtrace` 4.17.2 to 4.18.0, OpenTelemetry logs and metrics setup runs on the first import of
  `opentelemetry`. An application that never imports it, because it uses only Datadog APIs or no telemetry API, can
  therefore export traces while its OTLP logs and its runtime metrics stay inactive, with no warning. Add
  `import opentelemetry.metrics` to the entry module, before the application emits logs, then check that
  `cpython.gc.collections` arrives. Observed on 2027-01-01 with `ddtrace` 4.18.0, Flask, and the DDOT Collector: the
  same image sent the `cpython.*` and `process.*` runtime metrics with the import, and none without it. OTEL-3485
  tracks this limitation; remove the import once the selected SDK initializes the providers without it. At the top of the
  entry module, such as `app.py`:

  ```python
  # Starts the OpenTelemetry logs and metrics of ddtrace 4.17.2 to 4.18.0
  import opentelemetry.metrics
  ```

  When the module also has `import ddtrace.auto`, keep that line first.
- **Python: also turn off the client-side stats of `ddtrace` when a Datadog Agent is reachable.** With
  `OTEL_TRACES_SPAN_METRICS_ENABLED=false`, `ddtrace` 4.18.0 still sends its own APM RED metrics to the Datadog Agent,
  under the Datadog APM operation names of the Datadog SDK: `trace.flask.request.hits` and `trace.postgres.query.hits`
  kept arriving next to the `trace.http.server.request.hits` that the DDOT Collector computes. Observed on 2026-12-23
  with Storedog's `discounts` service, in Docker Compose and on Kubernetes ([Storedog dry run][storedog-dry-run-7]). The
  same requests are then counted under two names, and the monitors on the old names look healthy after the migration.
  Set this variable in the workload's container `env`; the old metrics stopped with it in both environments:

  ```yaml
  - name: DD_TRACE_STATS_COMPUTATION_ENABLED
    value: "false"
  ```

  This is a workaround: when you update the `ddtrace` version, remove the variable on one workload, and check that
  `trace.flask.request.hits`, or the metric of your framework, doesn't come back.
- **Node.js: register the `TracerProvider` of the DDOT SDK.** The DDOT SDK for Node.js registers the OpenTelemetry
  metrics and logs APIs by itself, with `DD_METRICS_OTEL_ENABLED` and `DD_LOGS_OTEL_ENABLED`, but not the tracing API.
  Until the application registers its `TracerProvider`, the spans that the application creates with the OpenTelemetry
  API, and the active span that it reads from it, are no-ops, for example the spans of `nestjs-otel`, or the trace ID
  of a logger ([OpenTelemetry API support][dd-otel-api]). Register it at the start of the application:
  `new tracer.TracerProvider().register()`, where `tracer` is `require('dd-trace')`. When the OpenTelemetry Operator
  injects the SDK, it's loaded before the application, as `global._ddtrace`, which the application can test to
  register the provider only then. Verify that `trace.getActiveSpan()` of the OpenTelemetry API returns a span inside a
  request. This is a workaround ([instructions for coding agents](#instructions-for-coding-agents), step 7):
  OTEL-3490 tracks registering the `TracerProvider` automatically in
  the SDK. Remove the registration once the SDK does it.
- **Conflicts:** preserve explicit disables, `TracerProvider`, `MeterProvider`, or `LoggerProvider` registrations in
  application code, and alternative exporters until the user approves the migration. Record a signal-specific exception
  when the selected SDK cannot export that signal. Use the [OpenTelemetry API support][dd-otel-api] and
  [OTLP export support matrix][dd-otlp-export] for the selected SDK rather than copying version-specific behavior into
  this guide.

### S-02: Point optional Datadog features at the Datadog Agent

- **Recommendation:** deploy a Datadog Agent alongside the OpenTelemetry setup to enable Datadog-specific
  capabilities. Set `DD_AGENT_HOST` to that reachable Datadog Agent. Allow SDK access to TCP `8126` for features such
  as Remote Configuration, Live Debugger, and Dynamic Instrumentation, and UDP `8125` when using DogStatsD runtime
  metrics ([Datadog Agent network configuration][dd-agent-network]).
- **Without a Datadog Agent:** the basic OTLP path from the SDK to an OpenTelemetry Collector remains available. Preserve an existing
  Datadog Agent destination while a feature still uses it, and avoid sending the same signal through both OpenTelemetry Collector and
  Datadog Agent paths.
- **Expected warnings without a Datadog Agent:** the DDOT SDKs still try to reach a Datadog Agent on `localhost:8126` for
  their own telemetry, diagnostics, Remote Configuration, and security data, and log the failures, for example
  `TelemetryRouter - Got FAILURE sending telemetry request to http://localhost:8126/...` (Java), `DATADOG TRACER
  DIAGNOSTIC - Agent not reachable at http://localhost:8126` (Python), and `DIAGNOSTICS Unable to reach agent intake:
  Post "http://localhost:8126/v0.4/traces"` and `OTEL_LOGS_EXPORTER is not supported` (Go), and `Error discovering
  available agent services System.Net.Http.HttpRequestException: Connection refused (127.0.0.1:8126)`, repeated with a
  backoff, and `Error sending telemetry data` (.NET). They don't affect the OTLP export, even the Go message that names
  the traces endpoint. Report them as expected warnings, and check the traces in Datadog (observed on 2026-12-18 with
  `dd-java-agent` 1.70.0, `ddtrace` 4.17.3, `dd-trace-go` v2.12.0, and the .NET tracer 3.60.0; OTEL-3537 tracks them).

### S-03: Use a compatible OTLP transport

- **Requirement:** point each enabled signal at the `daemon` OpenTelemetry Collector endpoint from
  [O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector), on its OTLP/HTTP port `4318`, and set
  `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` with it. `instrumentation.env` in [`values.yaml`][values] and in
  `upstream/values.yaml` sets both, so every workload that the OpenTelemetry Operator instruments, including with the
  `inject-sdk` annotation, gets the protocol that matches the endpoint. For a workload without the OpenTelemetry
  Operator, set both in the container `env` ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)).

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.env[name=OTEL_EXPORTER_OTLP_PROTOCOL] snippet-path=.[name=OTEL_EXPORTER_OTLP_PROTOCOL] mode=exact sha=6109b8569567 -->
  ```yaml
  - name: OTEL_EXPORTER_OTLP_PROTOCOL
    value: http/protobuf
  ```
- **Why:** the protocol defaults differ between SDKs, and an SDK that exports over `grpc` to the OTLP/HTTP port fails,
  sometimes without any error. Setting the protocol next to the endpoint removes the dependency on each default. These
  SDKs default to `grpc`, checked on 2026-12-22:
  - the upstream OpenTelemetry SDK for Java with autoconfiguration (`AutoConfiguredOpenTelemetrySdk` of
    `opentelemetry-sdk-extension-autoconfigure`), for every signal: a maintainer says that the default can only change
    in a major version ([opentelemetry-java#6796](https://github.com/open-telemetry/opentelemetry-java/issues/6796)).
    Without the override, every export to an HTTP endpoint fails with `Failed to export ... Server responded with gRPC
    status code 13` (observed with `opentelemetry-bom` 1.69.1 on 2026-12-18). The upstream OpenTelemetry Java agent
    2.x defaults to `http/protobuf`
    ([OpenTelemetry Java configuration, exporters](https://opentelemetry.io/docs/languages/java/configuration/#properties-exporters)).
  - the OpenTelemetry Spring Boot starter with `OTEL_JAVA_GLOBAL_AUTOCONFIGURE_ENABLED=true`. The starter's own SDK
    defaults to `http/protobuf`, but the starter doesn't register it as `GlobalOpenTelemetry`. The first library that
    calls `GlobalOpenTelemetry.get()`, such as Microsoft Kiota, then builds a second SDK with Java SDK
    autoconfiguration, which exports over `grpc`, and logs `OTLP exporter endpoint port is likely incorrect`
    ([opentelemetry-java-instrumentation#13024](https://github.com/open-telemetry/opentelemetry-java-instrumentation/issues/13024)).
    Observed with the starter 2.17.0 in a retail store dry run on 2026-12-22
    ([cyrille-leclerc/retail-store-sample-app#8](https://github.com/cyrille-leclerc/retail-store-sample-app/pull/8)).
    Keep the flag when the application sets it: removing it drops the spans of these libraries.
  - the upstream OpenTelemetry .NET SDK built in code, with `AddOtlpExporter()` or `UseOtlpExporter()`, on .NET Core
    and .NET 5 or later ([opentelemetry-dotnet#2959](https://github.com/open-telemetry/opentelemetry-dotnet/issues/2959)).
    The upstream OpenTelemetry .NET automatic instrumentation defaults to `http/protobuf`
    ([.NET automatic instrumentation configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.20.0/docs/config.md):
    the `OTEL_EXPORTER_OTLP_PROTOCOL` default, which "differs from the OpenTelemetry .NET SDK default value of `grpc`").
    The DDOT SDK for .NET defaults to `http/protobuf` for every signal since 3.58.0
    ([dd-trace-dotnet#9506](https://github.com/DataDog/dd-trace-dotnet/pull/9506)).
  - the upstream OpenTelemetry Python distro, `opentelemetry-distro` 0.67b2, which sets `grpc` when the variable isn't
    set ([distro `__init__.py`](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.67b2/opentelemetry-distro/src/opentelemetry/distro/__init__.py)).
    The OpenTelemetry Operator's Python injection sets `http/protobuf` when the workload doesn't
    ([python.go](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/internal/instrumentation/python.go)).
  - `ddtrace` before 4.18.0, the DDOT SDK for Python, for logs and metrics; it exports traces over `http/protobuf`. Their
    export to an HTTP endpoint fails without any error, as observed with 4.17.2. From 4.18.0, logs and metrics also
    default to `http/protobuf` ([dd-trace-py#21593](https://github.com/DataDog/dd-trace-py/pull/21593),
    [release notes](https://github.com/DataDog/dd-trace-py/releases/tag/v4.18.0)).

  The other SDKs, such as the `NodeSDK` and the Go `autoexport` package, default to `http/protobuf`: the setting
  changes nothing for them. When the defaults of all the SDKs above change to `http/protobuf`, the setting stays
  harmless: keep it.
- **Conflicts:** inspect signal-specific endpoint and protocol settings as well as the shared settings. Change a gRPC
  endpoint on port `4317` to HTTP on port `4318` only together with a compatible HTTP protocol. A container that sets
  its own `OTEL_EXPORTER_OTLP_ENDPOINT` on port `4317` without a protocol inherits `http/protobuf` from the
  `Instrumentation`, and its export fails: set the protocol in the container `env` next to that endpoint, or move it
  to port `4318`. Check the current
  [OTLP export support matrix][dd-otlp-export].

### S-04: Export delta metrics

- **Requirement:** keep the delta temporality preference from `instrumentation.env` in [`values.yaml`][values].

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.env[name=OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE] snippet-path=.[name=OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE] mode=exact sha=6331e98bde06 -->
  ```yaml
  - name: OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE
    value: delta
  ```

- **Why:** `delta` selects delta aggregation temporality for supported instruments, while others remain cumulative as
  required by the OpenTelemetry specification.
- **Conflicts:** when another destination requires cumulative temporality, the design of
  [C-06](#c-06-convert-cumulative-metrics-to-delta) depends on the OpenTelemetry Collector distribution. With the DDOT
  Collector, export cumulative metrics, and convert only the Datadog pipelines with the `cumulative_to_delta`
  processor. With the upstream OpenTelemetry Collector Contrib, keep delta, and convert only the cumulative pipeline
  with the `delta_to_cumulative` processor. Size the OpenTelemetry Collector for the processor's state, set an
  appropriate `max_staleness`, and ensure every point in a time series reaches the same OpenTelemetry Collector instance
  through the node-local Service ([C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local)).

### S-05: Use the stable semantic conventions

- **Requirement:** keep the stable semantic-convention opt-ins from `instrumentation.env` in
  [`values.yaml`][values].

  ```yaml
  - name: OTEL_SEMCONV_STABILITY_OPT_IN
    value: http,database,rpc,messaging
  ```

### S-06: Enable optional Datadog features per workload

These features of the DDOT SDKs are disabled by default. Enable them in the `Instrumentation` resource's `env` for
every workload, or in a workload's container `env` for that workload only. The commented-out entries of `instrumentation.env`
in [`values.yaml`][values] list them. Choose by the scope that the user asks for: the `Instrumentation` resource's `env`
applies to every workload that it injects, so a feature for one workload goes in that workload's container `env`, and
the shared `Instrumentation` resource changes only when the user wants the feature on all its workloads:

| Feature                                    | Variables                                                                              |
|--------------------------------------------|----------------------------------------------------------------------------------------|
| [Dynamic Instrumentation][dd-ddi]          | `DD_DYNAMIC_INSTRUMENTATION_ENABLED=true`, with the Datadog Agent configuration of [A-03](#a-03-enable-live-debugger-and-dynamic-instrumentation) |
| [Database Monitoring][dd-dbm]              | `DD_DBM_PROPAGATION_MODE=service` (other supported values: `full`, `disabled`), `DD_DBM_TRACE_PREPARED_STATEMENTS=true` |
| [Data Streams Monitoring][dd-dsm]          | `DD_DATA_STREAMS_ENABLED=true`, `DD_TRACE_REMOVE_INTEGRATION_SERVICE_NAMES_ENABLED=true` |
| [App & API Protection][dd-aap]             | `DD_APPSEC_ENABLED=true`                                                               |
| [Code Security IAST][dd-iast]              | `DD_IAST_ENABLED=true`                                                                 |
| [Code Security SCA][dd-sca]                | `DD_APPSEC_SCA_ENABLED=true`                                                           |
| [Continuous Profiler][dd-profiler]         | `DD_PROFILING_ENABLED=true`. The profiles go to the Datadog Agent ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), in the Datadog profile format |

- **Conflicts:** if the user's workloads already set any of these, keep their values.
- **Requirement:** these features need a DDOT SDK: a Datadog SDK that the settings of
  [S-01](#s-01-enable-the-ddot-sdks) activate, including OTLP export and OpenTelemetry semantics
  (`DD_TRACE_OTEL_SEMANTICS_ENABLED=true`). A workload that keeps an upstream OpenTelemetry SDK doesn't have them,
  and setting their variables has no effect: for example an upstream OpenTelemetry Operator image,
  `ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-*` or `otel/autoinstrumentation-*`
  ([O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource)), the OpenTelemetry SDK for Go of the
  alternative of [O-06](#o-06-instrument-go-applications-at-compile-time), or an upstream OpenTelemetry SDK that the
  application starts in its code. App & API Protection, for example, runs in the Datadog SDK
  ([App & API Protection][dd-aap]). To enable a feature on such a workload, move it to a DDOT SDK
  ([O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource)). Never add a Datadog SDK or Single
  Step Instrumentation next to the upstream OpenTelemetry SDK: two SDKs then instrument the same process
  ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)). When the workload stays on the upstream
  OpenTelemetry SDK, report the feature as `blocked`. App & API Protection with the DDOT SDK for Go is also `blocked`
  ([Known gaps](#known-gaps), OTEL-3411).
- **Continuous Profiler compatibility:** check the [profiler's operating-system and CPU-architecture
  requirements][dd-profiler] separately from tracing support when upgrading the SDK or changing platforms.
- **Continuous Profiler with the DDOT SDK for Go: also set `DD_SERVICE`, `DD_ENV`, and `DD_VERSION`.** The Go profiler
  reads only these variables, and takes the name of the binary as the service when `DD_SERVICE` isn't set
  ([`options.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/profiler/options.go)). With `OTEL_SERVICE_NAME`
  and `OTEL_RESOURCE_ATTRIBUTES` only, the profiles of a `shop-pricing` service arrived under `pricing`, apart from its
  traces (observed on 2027-01-01 with `dd-trace-go` v2.12.0). Set the three variables to the values of `service.name`,
  `deployment.environment.name`, and `service.version`, only on the Go workloads that enable the profiler. This is a
  workaround: remove them once the profiler reads the OpenTelemetry variables.

  On Kubernetes, in the manifest of the workload, under `spec.template.spec.containers[].env`. The values come from the
  same pod annotations as in [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator):

  ```yaml
  - name: DD_PROFILING_ENABLED
    value: "true"
  - name: DD_SERVICE # same as OTEL_SERVICE_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.annotations['resource.opentelemetry.io/service.name']
  - name: DD_ENV # same as deployment.environment.name
    valueFrom:
      fieldRef:
        fieldPath: metadata.annotations['resource.opentelemetry.io/deployment.environment.name']
  - name: DD_VERSION # same as service.version
    valueFrom:
      fieldRef:
        fieldPath: metadata.annotations['resource.opentelemetry.io/service.version']
  ```

  In Docker Compose, in `compose.yaml`, under `services.<service>.environment`:

  ```yaml
  services:
    pricing:
      environment:
        OTEL_SERVICE_NAME: pricing
        OTEL_RESOURCE_ATTRIBUTES: deployment.environment.name=production,service.version=1.0.0
        DD_PROFILING_ENABLED: "true"
        DD_SERVICE: pricing # same as OTEL_SERVICE_NAME
        DD_ENV: production # same as deployment.environment.name
        DD_VERSION: 1.0.0 # same as service.version
  ```
- **Continuous Profiler with the DDOT SDK for .NET: no profiles on Linux arm64.** The .NET tracer 3.61.1 turns the
  profiler off there, even with `DD_PROFILING_ENABLED=true`
  ([`ProfilerSettings.cs`](https://github.com/DataDog/dd-trace-dotnet/blob/v3.61.1/tracer/src/Datadog.Trace/ContinuousProfiler/ProfilerSettings.cs)),
  and only its own log file says so: `Profiler is disabled via Stable Configuration`. Report the feature as `blocked`
  on arm64 nodes.
- **Database Monitoring:** the DDOT SDKs do the application side, SQL query-level tracing, with no Datadog Agent:
  `DD_DBM_PROPAGATION_MODE` injects the Database Monitoring comments that link the queries of a workload to its
  traces. The upstream OpenTelemetry SDKs don't inject them, for example the OpenTelemetry SDK for Go of the
  alternative of [O-06](#o-06-instrument-go-applications-at-compile-time). Full Database Monitoring also monitors the
  database servers:
  - **With the Datadog Agent,** for every database server that Database Monitoring supports: the Datadog Agent monitors
    the database with its integration, with Database Monitoring enabled and a monitoring user, for example the
    [PostgreSQL][dd-dbm-postgres] or [MySQL][dd-dbm-mysql] integration. On Kubernetes, configure it with Autodiscovery
    annotations on the database pods, or as a cluster check.
  - **With an OpenTelemetry Collector, in Preview,** for PostgreSQL only: the DDOT Collector or the upstream
    OpenTelemetry Collector monitors PostgreSQL with the `postgresql` receiver of recent versions, and full Database
    Monitoring works with OpenTelemetry components only, with no Datadog Agent. The other database servers, such as
    MySQL, still need the Datadog Agent for full Database Monitoring.
  - **Password of the monitoring user,** with the Datadog Agent: keep it in a Kubernetes Secret, and let the check read
    it with the secrets backend of the Datadog Agent, with
    `"password": "ENC[k8s_secret@<namespace>/<Secret name>/<key>]"`, instead of writing it in the Autodiscovery
    annotation. Set up the secrets backend as the [secrets management documentation][dd-secrets-k8s-namespaces]
    describes for a Secret in another namespace than the Datadog Agent's. The reference [`datadog-agent.yaml`][dd-agent-yaml] doesn't set the secrets backend command. **Conflicts:**
    when `spec.global.secretBackend.roles` lists the namespace of the Secret, the Datadog Operator must also watch that
    namespace. The Datadog Operator that the [`install` script][install] deploys doesn't: it logs `unable to get:
    <namespace>/<namespace>-datadog-secret-backend because of unknown namespace for the cache`, and stops reconciling
    the whole `DatadogAgent`. Add the namespace to the namespaces that the Datadog Operator watches, or create the Role
    and the RoleBinding of the documentation yourself, for example in the Helm chart of the database.

  Without the monitoring of the database servers, report full Database Monitoring as `blocked`, and the SQL
  query-level tracing of the DDOT SDKs as `applied`.
- **Data Streams Monitoring:** the DDOT SDKs instrument the applications that produce and consume the messages, and
  send their pathway statistics to the Datadog Agent, separately from the OTLP export of the traces: use the DDOT
  SDKs alongside a reachable Datadog Agent ([Data Streams Monitoring][dd-dsm]), through `DD_AGENT_HOST`
  ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)). Without a reachable Datadog Agent, the traces
  keep arriving over OTLP, but the Data Streams Monitoring data doesn't: report Data Streams Monitoring as `blocked`.
  OTEL-3492 tracks exporting the pathway statistics over OTLP
  instead, for the DDOT SDK for Go.
  Full Data Streams Monitoring also monitors the message brokers themselves, which adds their health and their
  metrics. Full Data Streams Monitoring requires the integration of the broker: keep an existing one, or add it
  ([Kafka][dd-dsm-kafka], [RabbitMQ][dd-dsm-rabbitmq], [Data Streams Monitoring setup][dd-dsm-setup]). The DDOT SDKs
  only cover the application side, and the brokers are monitored the same way whatever the SDK. Each integration
  collects the metrics of the broker in one of two ways, depending on the integration, whoever runs the broker:
  - **A Datadog Agent check:** for example the Kafka Broker and Kafka Consumer checks of a self-hosted Kafka, the
    RabbitMQ check, or the `amazon_msk` check, which scrapes the Prometheus exporters of Amazon MSK
    ([Amazon MSK (Datadog Agent)][dd-amazon-msk-agent]).
  - **An integration without a Datadog Agent**, which collects the metrics from the service or the cloud provider: for
    example the Confluent Cloud integration, with an API key ([Confluent Cloud][dd-confluent-cloud]), or the Amazon
    MSK metrics of the AWS integration, from CloudWatch.

  Some brokers support both, such as Amazon MSK. The [Kafka][dd-dsm-kafka] page lists the integrations of each Kafka
  deployment model. Keep the integration that the user already has: don't replace a working Datadog Agent check with
  an integration without the Datadog Agent, or the other way around, without the user's approval.

  Without the integration, report the application side of Data Streams Monitoring as `applied`, and the monitoring of
  the message brokers as `blocked`, as for full Database Monitoring.
- **Conflicts:** at level 1 of [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes), keep the
  Datadog Agent's checks of the databases and the message brokers, including managed brokers such as Amazon MSK,
  when you disable its other features
  ([A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)).
- **Requirement:** when migrating a workload from the Datadog SDKs
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)), record the Datadog features enabled for it today, and set
  the ones of the table above explicitly in its `env`
  ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)). Look in three places:
  - the manifests and the chart values of the workload;
  - the `-Ddd.*` system properties of Java workloads
    ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)), such as `-Ddd.appsec.enabled`;
  - a running pod of the workload, before the switch, which also shows the variables that the Datadog Cluster Agent's
    Admission Controller injects, for example from the `ddTraceConfigs` of a Single Step Instrumentation target or
    from a feature of the Datadog Operator:
    `kubectl get pod <pod> --namespace <namespace> -o yaml | grep -E 'DD_(APPSEC|IAST|PROFILING|DATA_STREAMS|DBM)'`.

  The `admission.datadoghq.com/enabled: "false"` label of S-08 stops these injections: without explicit variables, the
  migrated workload silently loses these features, including the Continuous Profiler
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).
- **Precedence:** before changing a variable, find every definition for the workload. The effective order, from highest
  to lowest precedence, is:
  1. the options that the application sets in its code, which override the variables, such as
     `tracer.init({ env: ... })` in Node.js, the options of `tracer.Start()` in Go, or a `Datadog.configure` block in
     Ruby: search the code for the initialization of the SDK;
  2. the container's `env` in the pod manifest;
  3. the language section of the `Instrumentation` resource, such as `spec.java.env`, for `inject-<language>`;
  4. the `Instrumentation` resource's `spec.env`;
  5. the container's `envFrom` ConfigMaps and Secrets;
  6. the image's `Dockerfile` `ENV` instructions.

  The OpenTelemetry Operator appends the options that load its SDK to `JAVA_TOOL_OPTIONS`, `NODE_OPTIONS`, and `PYTHONPATH`, and
  merges resource attributes into `OTEL_RESOURCE_ATTRIBUTES`. It skips a language SDK injection when the container sets
  that language's loader variable with `valueFrom`. See the OpenTelemetry Operator's [SDK injection
  implementation][otel-operator-sdk-go].

  After changing an `Instrumentation` resource, restart its workloads and inspect the running process environment:

  ```sh
  kubectl exec <pod> --namespace <namespace> -- env | grep -E '^(DD|OTEL)_' \
    | sed -E 's/((KEY|TOKEN|SECRET|PASSWORD|HEADERS)[^=]*)=.*/\1=<redacted>/'
  ```

  The pod spec does not show values inherited from the image or `envFrom`. Treat runtime output as sensitive because
  exporter headers can contain credentials. Record only names and non-secret effective values in the validation report.

### S-07: Enable runtime metrics where supported

- **Recommendation:** enable runtime metrics for supported workloads to help troubleshoot memory usage, garbage
  collection, and thread activity. Configure this per workload; shared instrumentation defaults remain unchanged.
- **Fix:** set `DD_RUNTIME_METRICS_ENABLED=true` in the workload's container `env`; Java and Go don't need it (see
  below). For OTLP export, keep `DD_METRICS_OTEL_ENABLED=true` and `OTEL_METRICS_EXPORTER=otlp` effective for that
  workload. `OTEL_METRICS_EXPORTER` defaults to `otlp`: only check that it isn't set to `none`. Check the installed
  SDK's runtime support, required packages or imports, and export transport before applying the change.
- **Java:** from `dd-java-agent` 1.63.0, the JVM runtime metrics go over OTLP when `DD_METRICS_OTEL_ENABLED=true`
  and `OTEL_METRICS_EXPORTER` is `otlp`:
  - they have the OpenTelemetry names, such as `jvm.memory.used`, `jvm.gc.duration`, and `jvm.thread.count`, and the
    `datadog.jvm.runtime` instrumentation scope, in the same OTLP export as the application metrics;
  - JMXFetch stops collecting them, so they don't reach Datadog twice;
  - `DD_RUNTIME_METRICS_ENABLED` defaults to `true` in Java: you don't need to set it.

  Before 1.63.0, the JVM runtime metrics go through DogStatsD. The JMXFetch integrations, such as the Tomcat or
  Kafka JMX metrics, and custom JMXFetch configurations, always go through DogStatsD: keep UDP `8125` of the Datadog
  Agent reachable for them, or report them as `blocked`. Datadog maps the OpenTelemetry names for the service page and
  the default runtime dashboards ([OpenTelemetry runtime metrics][dd-otel-runtime-metrics]).
- **Python:** from `ddtrace` 4.18.0, the runtime metrics go over OTLP with `DD_RUNTIME_METRICS_ENABLED=true` and
  `DD_METRICS_OTEL_ENABLED=true`, under OpenTelemetry names such as `cpython.gc.*` and `process.cpu.time`. An
  application that doesn't import `opentelemetry` also needs the import of
  [S-01](#s-01-enable-the-ddot-sdks) ([dd-trace-py#21928](https://github.com/DataDog/dd-trace-py/pull/21928),
  [release notes](https://github.com/DataDog/dd-trace-py/releases/tag/v4.18.0)). Before 4.18.0, they go through
  DogStatsD, also with the DDOT SDK: keep the DogStatsD path to the Datadog Agent, UDP `8125` or its socket, until you
  upgrade.
- **.NET, Node.js, and Go:** the runtime metrics go over OTLP with `DD_RUNTIME_METRICS_ENABLED=true`, from the .NET
  tracer 3.44.0 (.NET 6 and later), `dd-trace` 5.107.0 for Node.js, and `dd-trace-go` v2.10.0
  ([OpenTelemetry runtime metrics][dd-otel-runtime-metrics]). These versions are later than the minimums for OTLP
  trace export in [Install or reuse one SDK](#2-install-or-reuse-one-sdk): between the two, the runtime metrics go
  through DogStatsD. Check the version of the SDK, and keep the DogStatsD path to the Datadog Agent until you upgrade
  it. Go doesn't need `DD_RUNTIME_METRICS_ENABLED`: the OTLP export accepts either runtime metrics flag
  (`computeOtelRuntimeMetricsShouldBeEnabled` in [`option.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/tracer/option.go)), and
  `DD_RUNTIME_METRICS_V2_ENABLED` defaults to `true` since
  [dd-trace-go#3745](https://github.com/DataDog/dd-trace-go/pull/3745). On the DogStatsD path,
  `DD_RUNTIME_METRICS_ENABLED=true` only adds the original Go metric set, such as `runtime.go.num_goroutine`
  ([runtime metrics, Go](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/?tab=go)).
- **.NET: verified over OTLP, with a misleading warning.** The .NET tracer 3.60.0 on .NET 10, with
  `DD_RUNTIME_METRICS_ENABLED=true` and `DD_METRICS_OTEL_ENABLED=true`, sent the runtime metrics over OTLP with
  OpenTelemetry names, such as `dotnet.gc.collections`, `dotnet.gc.pause.time`, `dotnet.thread_pool.thread.count`,
  and `dotnet.jit.compiled_methods`, also straight to Datadog's OTLP intake with no Datadog Agent (observed on
  2026-12-18). At startup, it logs `Both Datadog configuration DD_RUNTIME_METRICS_ENABLED and OpenTelemetry
  configuration OTEL_METRICS_EXPORTER are set. The Datadog configuration will be used.`: the runtime metrics still go
  over OTLP, so report this warning as expected (OTEL-3537). It also exported about 40 `msquic.*` metrics, such as
  `msquic.connection.created`, all zero for an HTTP/1.1 application: expect these series, and check that they fit the
  custom metrics budget before you roll out to many workloads (OTEL-3533). The upstream OpenTelemetry .NET automatic
  instrumentation v1.20.0 exports none, and only logs one `Measurements from Instrument 'msquic.…' will be ignored`
  warning per instrument at startup (observed on 2026-12-18), so these series are new when a workload moves from the
  upstream SDK to the DDOT SDK for .NET.
- **Go: the OTLP runtime metrics need an import.** `dd-trace-go` only sends the runtime metrics over OTLP when the
  application links `github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry/metric`. The `init()` of that package
  ([`meter_provider.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/opentelemetry/metric/meter_provider.go)) installs the hook that
  `computeOtelRuntimeMetricsShouldBeEnabled` checks ([`option.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/tracer/option.go)). Without it, for
  example with Orchestrion, the tracer sends the runtime metrics through DogStatsD, with no warning, even with
  `DD_METRICS_OTEL_ENABLED=true`. Observed with `dd-trace-go` v2.12.0 compiled
  with Orchestrion v1.15.0 and the `inject-sdk` configuration (2026-12-10), and again in Docker Compose with the AWS
  retail store sample application (2026-12-16): the `runtime.go.*` metrics went through DogStatsD, and Datadog had
  no `go.goroutine.count`. Keep the DogStatsD path to the Datadog Agent for Go, unless the application imports the
  package:

  ```go
  import _ "github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry/metric"
  ```

  This import is a workaround ([instructions for coding agents](#instructions-for-coding-agents), step 7). It's
  verified end to end: with the import, `dd-trace-go` v2.12.0 compiled with Orchestrion v1.15.0 sent `go.goroutine.count`,
  `go.memory.used`, `go.memory.gc.goal`, and the other `go.*` runtime metrics over OTLP, with
  `DD_METRICS_OTEL_ENABLED=true` and without `DD_RUNTIME_METRICS_ENABLED`, and without a Datadog Agent; without it, the
  same build sent none (2026-12-18). Check that `go.goroutine.count` arrives after the change.
  [dd-trace-go#6132](https://github.com/DataDog/dd-trace-go/issues/6132) tracks exporting the runtime metrics over OTLP
  without it. Once it's fixed, remove the import and this item, and keep the version rule of
  the previous item. With no Datadog Agent to receive DogStatsD, the import is the only delivery path: propose it, and report the runtime
  metrics as `blocked` if the user declines (Compatibility below).
- **Go compiled with Orchestrion: extra spans for the exports.** With the `net/http` integration, the SDK also traces
  its own OTLP exports of metrics and logs, over HTTP: one client span `POST` to `/v1/metrics` or `/v1/logs` for each
  export. Its trace exports create none. Observed on 2027-01-01 with `dd-trace-go` v2.12.0 and Orchestrion v1.15.0.
  Tell the user to expect them. Remove this item once
  [orchestrion#998](https://github.com/DataDog/orchestrion/issues/998) is fixed in the version that you use.
- **Go: tell the transport by the metric name.** Over OTLP, the Go runtime metrics have the OpenTelemetry semantic
  convention names, such as `go.goroutine.count` and `go.memory.used`
  ([`runtime_metrics.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/opentelemetry/metric/runtime_metrics.go)). Through DogStatsD, they have the
  Datadog names `runtime.go.metrics.*`, such as `runtime.go.metrics.sched_goroutines.goroutines`
  ([`runtime_metrics.go`](https://github.com/DataDog/go-runtime-metrics-internal/blob/b0f4edc38a6d5fdb3964f5a1b83341efeb127404/pkg/runtimemetrics/runtime_metrics.go)
  of the version that `dd-trace-go` v2.12.0 requires), plus the original set, such as `runtime.go.num_goroutine`,
  with `DD_RUNTIME_METRICS_ENABLED=true`
  ([`metrics.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/tracer/metrics.go)). Query them with the
  default native telemetry: the combined telemetry source adds the equivalent series of the other transport
  ([Telemetry Source](https://docs.datadoghq.com/dashboards/functions/telemetry_source/)). The OTLP-to-Datadog mapping of the `datadog` exporter, the DDOT
  Collector, and the Datadog Agent's OTLP ingest only renames the legacy `process.runtime.go.*` names to the Datadog
  ones, and keeps the `go.*` names
  ([`runtime_metric_mappings.go`](https://github.com/DataDog/datadog-agent/blob/7.87.0/pkg/opentelemetry-mapping-go/otlp/metrics/runtime_metric_mappings.go)). The
  Kubernetes tags can't tell the transport, in any configuration:
  - `k8s.pod.name` is also on the DogStatsD metrics: `dd-trace-go` copies `OTEL_RESOURCE_ATTRIBUTES`, where the
    OpenTelemetry Operator sets `k8s.pod.name`, into the tags of its DogStatsD metrics (`mapDDTags` in
    [`otelenvconfigsource.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/internal/config/provider/otelenvconfigsource.go), then `statsTags()` in
    [`option.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/tracer/option.go)).
  - `pod_name` is also on the OTLP metrics that go through the bundled DDOT Collector or the Datadog Agent's OTLP
    ingest: their `infraattributes` processor adds it
    ([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)).
- **Compatibility:** follow the [runtime metrics documentation][dd-runtime-metrics]. If the SDK sends runtime metrics
  only through DogStatsD, keep the existing reachable Datadog Agent path. For a setup without a Datadog Agent, report
  runtime-metrics delivery as `blocked` until a supported delivery path is configured.
- **Verify:** confirm that runtime metrics arrive in Datadog with the expected service and environment tags through the
  intended transport. An enabled flag or successful trace export is insufficient.
- **Conflicts:** preserve explicit runtime-metrics disables and existing runtime instrumentation. Ask before enabling disabled
  runtime-metrics collection or adding instrumentation that could duplicate the same measurements.

**Internal follow-up:** APMAPI-2870 tracks the audit of remaining
SDK DogStatsD metric paths in Java, Python, Node.js, Go, and .NET and the creation of follow-up issues.
APMAPI-2862 tracks native runtime metrics over OTLP.
Update this section as affected versions and supported delivery paths are verified. Until then, preserve the
DogStatsD paths required by the workload.

Observed names of the other runtime metrics: the DDOT SDK for Node.js exports `v8js.memory.heap.used` over OTLP,
observed with `dd-trace` 6.27.0 in Docker Compose (2026-12-16), and `nodejs.eventloop.delay.p50`. `ddtrace` sends
`runtime.python.*`, such as `runtime.python.mem.rss`, through DogStatsD, where the series can have no pod tag
(`pod_name:N/A`), before and after the switch, observed with `ddtrace` 4.17.2. Datadog maps the `k8s.pod.name`
resource attribute of the OTLP metrics to the `pod_name` tag: query `by {pod_name}`, since `by {k8s.pod.name}`
returns N/A.

FIXME check in the source code of the DDOT SDKs for .NET and Node.js the names of their OTLP runtime metrics, such as
`dotnet.process.memory.working_set` for .NET,
and verify their delivery in Datadog, as for Java. The sampling
behavior of the five DDOT SDKs is in [S-13](#s-13-migrate-workloads-from-the-datadog-sdks). Still to check: whether
the `datadog` connector of the upstream OpenTelemetry Collector Contrib scales the RED metrics with the `th` value.
APMAPI-2883 tracks the remaining .NET sampling verification.

### S-08: Configure the SDKs of workloads without the OpenTelemetry Operator

- **Outside Kubernetes,** in Docker, Docker Compose, or Amazon ECS, there are no pod annotations or downward API. Set
  the variables of the groups below in the container's environment, with literal values, and set the service identity
  with `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`, from the same values as `DD_SERVICE`, `DD_VERSION`, and
  `DD_ENV` ([Service identity and endpoints](#service-identity-and-endpoints)).
  Leave out the Kubernetes resource attributes, such as `k8s.pod.name`, and the
  `admission.datadoghq.com/enabled` label.
- **Requirement:** when the OpenTelemetry Operator doesn't inject the OpenTelemetry configuration into a workload,
  add these variables to the `env` of the application container, replacing the `<...>` placeholders. This is
  typically the case when the OpenTelemetry SDKs are managed manually: the SDK is included in the container image of
  the service, and its OpenTelemetry configuration is managed in the Kubernetes deployment. To include the SDK in the
  image, see [S-18](#s-18-install-the-java-sdks-without-the-opentelemetry-operator) to
  [S-22](#s-22-install-the-go-sdks-without-the-opentelemetry-operator). The variables form the
  following groups:
  - **OpenTelemetry SDK configuration**, for all OpenTelemetry SDKs: the `daemon` OpenTelemetry Collector endpoint
    ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)), the delta temporality
    ([S-04](#s-04-export-delta-metrics)), and the stable semantic conventions
    ([S-05](#s-05-use-the-stable-semantic-conventions)), and the OTLP protocol that matches the endpoint
    ([S-03](#s-03-use-a-compatible-otlp-transport)).
  - **Resource attributes**, for all OpenTelemetry SDKs, following the
    [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes].
  - **DDOT SDK configuration**, only for the DDOT SDKs: their activation settings
    ([S-01](#s-01-enable-the-ddot-sdks)), the Datadog Agent host
    ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), and `OTEL_TRACES_SPAN_METRICS_ENABLED=false`, which
    leaves the computation of the APM RED metrics to the Datadog connector of the OpenTelemetry Collector
    ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)). To also enable optional Datadog features, such as
    Dynamic Instrumentation, Database Monitoring, Data Streams Monitoring, App & API Protection, and Code Security,
    add their variables to this group ([S-06](#s-06-enable-optional-datadog-features-per-workload)).

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.env mode=adapted sha=4365e565794e -->
  ```yaml
  spec:
    containers:
      - env:
          ## OpenTelemetry SDK configuration
          - name: OTEL_EXPORTER_OTLP_ENDPOINT
            value: http://<helm-release-name>-daemon-collector.<namespace>.svc.cluster.local:4318
          - name: OTEL_EXPORTER_OTLP_PROTOCOL
            value: http/protobuf
          - name: OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE
            value: delta
          - name: OTEL_SEMCONV_STABILITY_OPT_IN
            value: http,database,rpc,messaging

          ## Resource attributes to implement https://opentelemetry.io/docs/specs/semconv/non-normative/k8s-attributes/
          # The service identity comes from the resource.opentelemetry.io/* annotations of the pod (see below), so
          # that each value is set once.
          - name: OTEL_SERVICE_NAME
            valueFrom:
              fieldRef:
                fieldPath: metadata.annotations['resource.opentelemetry.io/service.name']
          # Environment-specific values: the same as in the OpenTelemetry Collector's pipelines, from the deployment
          # tooling of each environment (C-10, C-11). With a Datadog env, tags.datadoghq.com/env or DD_ENV, use its
          # value (S-11). When the deployment tooling can't provide them, remove these variables, their entries in
          # OTEL_RESOURCE_ATTRIBUTES below, and their annotations: the OpenTelemetry Collector still sets them.
          - name: OTEL_RESOURCE_ATTRIBUTES_DEPLOYMENT_ENVIRONMENT_NAME
            valueFrom:
              fieldRef:
                fieldPath: metadata.annotations['resource.opentelemetry.io/deployment.environment.name']
          - name: OTEL_RESOURCE_ATTRIBUTES_K8S_CLUSTER_NAME
            valueFrom:
              fieldRef:
                fieldPath: metadata.annotations['resource.opentelemetry.io/k8s.cluster.name']
          - name: OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION
            valueFrom:
              fieldRef:
                fieldPath: metadata.annotations['resource.opentelemetry.io/service.version']
          # Without a service namespace, remove this variable, its entry in OTEL_RESOURCE_ATTRIBUTES below, and its
          # annotation: a missing annotation gives an empty value, without an error
          - name: OTEL_RESOURCE_ATTRIBUTES_SERVICE_NAMESPACE
            valueFrom:
              fieldRef:
                fieldPath: metadata.annotations['resource.opentelemetry.io/service.namespace']
          # Must equal this container's name in the pod spec: the downward API can't read it.
          - name: OTEL_RESOURCE_ATTRIBUTES_CONTAINER_NAME
            value: <name of this container>
          - name: OTEL_RESOURCE_ATTRIBUTES_POD_NAME
            valueFrom:
              fieldRef:
                apiVersion: v1
                fieldPath: metadata.name
          - name: OTEL_RESOURCE_ATTRIBUTES_POD_UID
            valueFrom:
              fieldRef:
                apiVersion: v1
                fieldPath: metadata.uid
          - name: OTEL_RESOURCE_ATTRIBUTES_NODE_NAME
            valueFrom:
              fieldRef:
                apiVersion: v1
                fieldPath: spec.nodeName
          - name: OTEL_RESOURCE_ATTRIBUTES_POD_NAMESPACE
            valueFrom:
              fieldRef:
                apiVersion: v1
                fieldPath: metadata.namespace
          - name: OTEL_RESOURCE_ATTRIBUTES
            value: deployment.environment.name=$(OTEL_RESOURCE_ATTRIBUTES_DEPLOYMENT_ENVIRONMENT_NAME),k8s.cluster.name=$(OTEL_RESOURCE_ATTRIBUTES_K8S_CLUSTER_NAME),k8s.namespace.name=$(OTEL_RESOURCE_ATTRIBUTES_POD_NAMESPACE),k8s.node.name=$(OTEL_RESOURCE_ATTRIBUTES_NODE_NAME),k8s.pod.name=$(OTEL_RESOURCE_ATTRIBUTES_POD_NAME),k8s.pod.uid=$(OTEL_RESOURCE_ATTRIBUTES_POD_UID),k8s.container.name=$(OTEL_RESOURCE_ATTRIBUTES_CONTAINER_NAME),service.instance.id=$(OTEL_RESOURCE_ATTRIBUTES_POD_NAMESPACE).$(OTEL_RESOURCE_ATTRIBUTES_POD_NAME).$(OTEL_RESOURCE_ATTRIBUTES_CONTAINER_NAME),service.namespace=$(OTEL_RESOURCE_ATTRIBUTES_SERVICE_NAMESPACE),service.version=$(OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION)

          ## DDOT SDK configuration, only for the DDOT SDKs
          - name: OTEL_TRACES_EXPORTER
            value: otlp
          - name: DD_TRACE_OTEL_ENABLED
            value: "true"
          # true for Java, Go, Node.js, and Ruby. false for Python and .NET when their logs are collected from the
          # standard output (S-01)
          - name: DD_LOGS_OTEL_ENABLED
            value: "true"
          - name: DD_METRICS_OTEL_ENABLED
            value: "true"
          - name: DD_TRACE_OTEL_SEMANTICS_ENABLED
            value: "true"
          # Add the trace and span IDs to the logs written to the standard output, for trace-log correlation
          - name: DD_LOGS_INJECTION
            value: "true"
          # The local Service of the Datadog Agent, for example datadog-agent.datadog.svc.cluster.local
          - name: DD_AGENT_HOST
            value: <DatadogAgent name>-agent.<Datadog Agent namespace>.svc.cluster.local
          # Let the Collector compute the span stats, so every service gets trace.* metrics
          - name: OTEL_TRACES_SPAN_METRICS_ENABLED
            value: "false"
  ```

- **Requirement:** when no workload of the cluster uses the injection of the OpenTelemetry Operator, for example when
  the SDKs are in the images, set `instrumentation.enabled: false` in the values of the OpenTelemetry Kube Stack Helm
  chart: the chart then doesn't create the `Instrumentation` resource, which no workload needs. The OpenTelemetry
  Operator still deploys the OpenTelemetry Collectors.
- **Requirement:** add the `admission.datadoghq.com/enabled: "false"` label to the pod template of the workload, as for
  the workloads that the OpenTelemetry Operator instruments
  ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)):

  ```yaml
  spec:
    template:
      metadata:
        labels:
          admission.datadoghq.com/enabled: "false" # label values are strings: keep the quotes
  ```

  The label turns off all the mutations of the Datadog Cluster Agent's Admission Controller for the pods of the
  workload. When the Admission Controller doesn't mutate these pods today, for example with `mutateUnlabelled: false`,
  the default, and without the `admission.datadoghq.com/enabled: "true"` label, the label changes nothing, and there's
  nothing to replace: check a running pod for injected variables first
  ([S-06](#s-06-enable-optional-datadog-features-per-workload)). Otherwise, it no longer injects:
  - a Datadog SDK with Single Step Instrumentation;
  - the `DD_SERVICE`, `DD_VERSION`, and `DD_ENV` variables, which can take precedence over the OpenTelemetry service
    identity ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity));
  - the path to the Datadog Agent: `DD_AGENT_HOST`, in its `hostip` and `service` modes, or the `DD_TRACE_AGENT_URL`
    and `DD_DOGSTATSD_URL` variables and the volumes of the Datadog Agent's sockets, in its `socket` and `csi` modes.
    The `DD_AGENT_HOST` of the variables above replaces them with the local Service of the Datadog Agent: this is
    tested with the default configuration of the Datadog Operator, where the pods used the sockets before, for Live
    Debugger, Feature Flag Management, Data Streams Monitoring, and App & API Protection. The label doesn't remove
    what the manifest itself sets, such as a `hostPath` volume of the Datadog Agent's socket directory,
    `/var/run/datadog`, or `DD_TRACE_AGENT_URL`. With the volume, the SDK can keep using the sockets, for example for
    DogStatsD. Check the path that the SDK uses in its startup configuration, such as `agent_url`, keep the volume
    while a remaining feature uses the sockets, and remove the `DD_TRACE_AGENT_URL` that conflicts with
    `DD_AGENT_HOST`. Alternatively, when the manifest itself sets a complete path, for example
    `DD_TRACE_AGENT_URL=unix:///var/run/datadog/apm.socket` with the `hostPath` volume of the socket directory in
    every workload, keep it and leave `DD_AGENT_HOST` out: `DD_TRACE_AGENT_URL` takes precedence over `DD_AGENT_HOST`,
    and the Datadog-specific features of the DDOT SDK keep using the socket. The OTLP export only follows
    `OTEL_EXPORTER_OTLP_ENDPOINT` (not tested in this repository). When the manifest mounts the socket directory and
    sets no path, the SDK finds the socket by itself, and also keeps using it without `DD_AGENT_HOST`. But it doesn't
    fail loudly when the Datadog Agent doesn't accept connections on that socket, such as after a node restart:
    `dd-java-agent` picks the socket at startup when the file exists
    ([`SocketUtils.java`](https://github.com/DataDog/dd-trace-java/blob/v1.69.1/communication/src/main/java/datadog/communication/http/SocketUtils.java)),
    and, for an auto-detected socket, each connection that can't open it falls back to `localhost:8126`, where nothing
    listens in the pod
    ([`UnixDomainSocketFactory.java`](https://github.com/DataDog/dd-trace-java/blob/v1.69.1/utils/socket-utils/src/main/java/datadog/common/socket/UnixDomainSocketFactory.java)).
    Observed with `dd-java-agent` 1.69.1 in field tests on Storedog: it logged `Detected /var/run/datadog/apm.socket`,
    then failed to send every trace to `localhost:8126`. Prefer `DD_AGENT_HOST`, which doesn't depend on the state of
    the socket, or keep the socket and confirm in Datadog that the workload's traces arrive: a `Detected` startup line
    only shows that the socket file existed. The startup configuration line shows `localhost:8126` and
    `"agent_error":true` whether the socket works or not: the proof is the workload's data in Datadog, with no `Failed
    to connect to localhost` error. The fallback also drops the profiles and the DogStatsD metrics. This fallback is
    the designed behavior of `dd-java-agent`, so no issue tracks it: keep this advice while the SDKs fall back to the
    port for an auto-detected socket, and check these two files again when you raise the minimum `dd-java-agent`
    version;
  - the `DD_ENTITY_ID`, `DD_EXTERNAL_ENV`, and `DD_INTERNAL_POD_UID` variables, which the Datadog Agent uses for the
    origin detection of what the SDK sends to it. The telemetry that the SDK exports over OTLP gets its Kubernetes
    attributes from the variables above. When a migrated workload still sends DogStatsD metrics to the Datadog Agent,
    for example the JMXFetch integrations of [S-07](#s-07-enable-runtime-metrics-where-supported), add them with the
    downward API, as the Admission Controller does: `DD_ENTITY_ID` from `metadata.uid`, and `DD_EXTERNAL_ENV` with
    the value `it-false,cn-<name of this container>,pu-$(OTEL_RESOURCE_ATTRIBUTES_POD_UID)`, after
    `OTEL_RESOURCE_ATTRIBUTES_POD_UID`.
- **Requirement:** annotate the pod template with the `resource.opentelemetry.io/*` annotations, such as
  `resource.opentelemetry.io/service.name` and `resource.opentelemetry.io/service.version`
  ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). The annotations are the source of
  the service identity: the variables above read them with the downward API, so each value is set once. The
  OpenTelemetry Collector produces telemetry about the same pod, such as its logs and metrics, and can't read the SDK's
  environment variables. With the `k8s_attributes` processor and `extract.otel_annotations: true`, the OpenTelemetry
  Collector reads the annotations and enriches this telemetry with the same resource attributes, following the
  [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes]. Add the annotations to the pod template of the
  workload, for example of a Deployment:

  ```yaml
  spec:
    template:
      metadata:
        annotations:
          resource.opentelemetry.io/service.name: <service name>
          # Only when the service belongs to a service namespace, such as the name of the application
          resource.opentelemetry.io/service.namespace: <service namespace>
          resource.opentelemetry.io/service.version: <service version>
          # Environment-specific: the same values as in the OpenTelemetry Collector's pipelines, from the deployment
          # tooling of each environment (C-10, C-11). With a Datadog env, use its value (S-11)
          resource.opentelemetry.io/deployment.environment.name: <deployment environment name>
          resource.opentelemetry.io/k8s.cluster.name: <Kubernetes cluster name>
          # Only when every container of the pod has a Datadog ad.datadoghq.com/<container name>.logs annotation with
          # the same "source": that value (C-03)
          resource.opentelemetry.io/datadog.log.source: <log source, such as java>
  ```

  Update `resource.opentelemetry.io/service.version` on every release: `OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION`
  follows it. Don't set the `resource.opentelemetry.io/service.instance.id` annotation: the environment variables already
  compute `service.instance.id` with the conventions' default, `<namespace>.<pod>.<container>`. With the annotation,
  the OpenTelemetry Collector would use its value instead, which can differ from the SDK's.
- **Why:** on Kubernetes, the OpenTelemetry Operator sets the resource attributes of the SDKs it configures, following
  the [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes]. Without the OpenTelemetry Operator, the resource
  attribute variables above and the pod annotations follow the same conventions. These resource attributes serve the
  following goals:
  - **Correlation with the rest of the telemetry:** the SDKs' telemetry must carry the same resource attributes as the
    telemetry that other components collect about the same workload. These components include the OpenTelemetry
    Collector, for pod logs and metrics, the OpenTelemetry eBPF profiler, and OpenTelemetry eBPF
    instrumentation. The attributes that link them include `service.name`, `service.namespace`,
    `service.instance.id`, `k8s.pod.name`, `k8s.pod.uid`, `k8s.deployment.name`, `k8s.cluster.name`, and
    `k8s.node.name`. With `k8s.pod.uid`, the `k8s_attributes` processor associates the telemetry with its pod, and with
    `k8s.container.name`, it finds the container in pods that have several containers.
  - **`service.instance.id` in the environment variables:** keep it in `OTEL_RESOURCE_ATTRIBUTES`, even though the
    `k8s_attributes` processor can compute the same `<namespace>.<pod>.<container>` value. Some SDKs generate a random
    `service.instance.id` when none is set, for example the upstream OpenTelemetry Java agent, and the processor
    doesn't overwrite an attribute that the telemetry already has. The SDK's telemetry would then keep a random ID
    that changes on every restart and doesn't match the telemetry the OpenTelemetry Collector produces about the pod.
    The processor also can't compute the value without `k8s.container.name` or `container.id`, for example in pods
    that have several containers.
  - **Organization of the telemetry:** `service.name`, `service.namespace`, `deployment.environment.name`, and the
    custom resource attributes that classify services let you group and filter the telemetry, for example by
    application and environment.
  - **APM troubleshooting:** some APM capabilities depend on specific attributes. For example, `service.version`
    enables [Deployment Tracking][dd-deployment-tracking], which compares the behavior of a service across its
    versions.
- **`deployment.environment.name` and `k8s.cluster.name`:** the OpenTelemetry Collector's pipelines always set them,
  as defaults ([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere),
  [C-11](#c-11-set-the-deployment-environment)). Set them on the workload too, with the same values, from the tooling
  that deploys each environment. When a workload already gets environment-specific values from its manifest, such as
  `DD_ENV` ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)), use the same
  mechanism. When the tooling can't provide them, remove their variables, their entries in
  `OTEL_RESOURCE_ATTRIBUTES`, and their annotations.
- **Fix:** keep `OTEL_RESOURCE_ATTRIBUTES` after the variables it references. Kubernetes only expands a `$(VAR)`
  reference to a variable defined earlier in the same container's `env`, and leaves the other references as literal
  text ([dependent environment variables][k8s-dependent-env-vars]). For Go workloads that use a DDOT SDK for Go
  version earlier than `v2.12.0`, also set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`
  ([O-06](#o-06-instrument-go-applications-at-compile-time)). With the upstream OpenTelemetry SDKs, leave out the
  DDOT SDK configuration group.
- **With a shared Helm chart:** when the services are deployed with a shared, internal Helm chart, add the variables
  and the annotations above to the pod template of the chart, once for all the services. A new version of the chart
  then rolls the configuration out to all of them, through the existing deployment or GitOps pipeline.
  - Take the per-service values from the values that the chart already has, and compute each one once, for example
    in a named template such as `{{ include "<chart>.serviceName" . }}`, so that the labels, the variables, and the
    annotations always match:
    - when the chart already sets the Datadog Unified Service Tagging values, the `tags.datadoghq.com/*` labels or
      the `DD_SERVICE`, `DD_VERSION`, and `DD_ENV` variables, use these values for the service name, the service
      version, and the deployment environment
      ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity));
    - otherwise, for the services that already report to Datadog APM, the service name and the environment in effect
      today, read from a running pod
      ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)), added to the
      values of each service;
    - otherwise, for the services that don't report to Datadog APM yet, the service name from the chart's service or
      release name;
    - the service version from the image tag that the chart deploys, when the chart has no Datadog version value. The
      service version then changes on every release without other updates;
    - the container name from the value that the template uses for `containers[].name`, so that it can't drift from
      the pod spec.
  - When the chart has no Datadog environment value, follow [C-11](#c-11-set-the-deployment-environment), which also
    covers `k8s.cluster.name` and the other attributes with one value per environment or cluster:
    - **New installation:** add a value per environment, for example in a values file per environment, and set it in
      the S-08 variables and the `resource.opentelemetry.io/*` annotations, with the same value as the pipelines of
      the `daemon` OpenTelemetry Collector.
    - **Migration, when the deployment tooling can provide one value per environment:** do the same.
    - **Migration, when it can't:** leave these attributes out of the chart, so that the same values serve all the
      environments. The pipelines set them.
  - Make the `daemon` OpenTelemetry Collector endpoint and `DD_AGENT_HOST` chart values with defaults, and let
    services enable the optional Datadog features ([S-06](#s-06-enable-optional-datadog-features-per-workload)) and
    choose their log path ([S-10](#s-10-send-each-log-line-to-datadog-once)) with values.
  - **Switch each service separately,** to migrate the services one at a time
    ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)), with two boolean values that each service sets in its own
    values, off by default during the migration:
    - `openTelemetry.apmSdk.enabled` adds the environment variables above, and the
      `admission.datadoghq.com/enabled: "false"` label. The services that aren't migrated yet keep the Datadog SDKs, and
      the variables that the Datadog Cluster Agent's Admission Controller injects.
    - `openTelemetry.podLogs.enabled` adds the `ad.datadoghq.com/logs_exclude: "true"` annotation, when the `daemon`
      OpenTelemetry Collector tails the pod logs instead of the Datadog Agent
      ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) level 1). A service can then move
      its pod logs after its APM SDK, for example once its log pipelines are checked. At levels 2 and 3, the Datadog
      Agent keeps tailing the pod logs, and this switch isn't needed.

    Keep the `resource.opentelemetry.io/*` annotations on for all the services: they're harmless before the
    migration, and the OpenTelemetry Collector can use them for the pod logs and metrics of every service.

    **At the end of the migration,** some services can stay on the Datadog SDK on purpose, for example the ones in a
    language without a DDOT SDK ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)), or whose monitors aren't
    ready. Turning the switches on by default would move them silently. So, before changing the default:
    1. list the services that don't set the switches in their own values, and rely on the default;
    2. set an explicit value for each of them: `true` for the migrated ones, `false` for the ones that stay on the
       Datadog SDK;
    3. turn the switches on by default, so that new services start with the DDOT SDK.

    Remove the switches only when no service sets them to `false` anymore.

    `openTelemetry.apmSdk.enabled` switches the traces, metrics, and logs of the SDK, and the
    `admission.datadoghq.com/enabled: "false"` label, at once. Start with one canary service, in a non-production
    environment first: turn the switch on, check its traces, metrics, and logs in Datadog
    ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks) verify), then switch the other services in small groups.
    Check that the OTLP endpoint of the chart is reachable from the namespace of each service before turning its
    switch on, as step 2 of the [instructions for coding agents](#instructions-for-coding-agents) shows: without it,
    the service stops sending traces. With GitOps, for example Argo CD or Flux, set the switches in the values of each
    service in Git, and change them only there, also to roll back
    ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

  For example, with value names to map to the ones of your chart:

  ```yaml
  spec:
    template:
      metadata:
        annotations:
          resource.opentelemetry.io/service.name: {{ .Values.service.name | quote }}
          resource.opentelemetry.io/service.version: {{ .Values.image.tag | quote }}
          {{- if .Values.openTelemetry.podLogs.enabled }}
          ad.datadoghq.com/logs_exclude: "true"
          {{- end }}
        {{- if .Values.openTelemetry.apmSdk.enabled }}
        labels:
          admission.datadoghq.com/enabled: "false"
        {{- end }}
      spec:
        containers:
          - name: {{ .Values.service.name }}
            env:
              {{- if .Values.openTelemetry.apmSdk.enabled }}
              - name: OTEL_SERVICE_NAME
                value: {{ .Values.service.name | quote }}
              - name: OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION
                value: {{ .Values.image.tag | quote }}
              - name: OTEL_RESOURCE_ATTRIBUTES_CONTAINER_NAME
                value: {{ .Values.service.name | quote }}   # the value of containers[].name
              # ... the other variables of the snippet above
              {{- end }}
  ```

  If the chart already defines `labels` in the pod template, add the label there instead of in a second `labels` key.
  If it already sets `admission.datadoghq.com/enabled: "true"`, which the Datadog Cluster Agent's Admission Controller
  requires to mutate a pod when its `mutateUnlabelled` setting is `false`, the default of the Datadog Operator and the
  `datadog` Helm chart, set the value of that label from the switch instead of adding a second key, for example
  `admission.datadoghq.com/enabled: {{ ternary "false" "true" .Values.openTelemetry.apmSdk.enabled | quote }}`. With
  two keys in the same map, the rendering fails, or keeps only one of them, depending on the tool.

- **Conflicts:** if the container already sets `OTEL_RESOURCE_ATTRIBUTES`, merge its attributes into the new value
  and keep the user's values when they differ. For the other variables, follow the conflicts of the rules each group
  links to, such as [S-01](#s-01-enable-the-ddot-sdks) for explicitly disabled signals.
- **Conflicts:** the variables apply to every process that the container starts, not only to the application. For
  example, an entrypoint that runs the tests with the Datadog SDK, such as `pytest --ddtrace`, or database migrations,
  before starting the server, runs them with the DDOT SDK too. Check the entrypoint and the startup scripts.
- **Conflicts:** define each variable once in the container `env`, and check the variables that the chart or its
  values already set, for example through an `envDict` value of the `datadog` Helm chart. Helm 4 installs with
  server-side apply, which rejects a duplicate variable name, such as `duplicate entries for key
  [name="DD_OTELCOLLECTOR_ENABLED"]`. Helm 3 and `kubectl apply` only warn, and keep one of the definitions.

### S-09: Configure a Java agent bundled in the container image

- **Requirement:** when the container image already contains the Datadog `dd-trace-java` agent, `dd-java-agent`, for
  example in a base image that a platform team maintains, keep it as the DDOT SDK Java agent, and make sure that the
  JVM loads exactly one Java agent with `-javaagent`:
  - with the OpenTelemetry Operator, use the `instrumentation.opentelemetry.io/inject-sdk` annotation. It injects the
    configuration of the `Instrumentation`, including the `DD_*` variables, without injecting a Java agent
    ([O-06](#o-06-instrument-go-applications-at-compile-time)). Don't use `inject-java`: the OpenTelemetry Operator would add the
    DDOT SDK Java agent of its image to `JAVA_TOOL_OPTIONS`, and the JVM would load two Java agents;
  - without the OpenTelemetry Operator, set the variables in the container `env`
    ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)).
- **Requirement:** don't expand `JAVA_TOOL_OPTIONS` on the `java` command line in the startup scripts, for example in
  `exec java ${JAVA_OPTS} ${JAVA_TOOL_OPTIONS} ...`: the JVM already reads `JAVA_TOOL_OPTIONS` from the environment, so
  its options apply twice. A `-javaagent` that a mechanism adds to `JAVA_TOOL_OPTIONS`, such as the OpenTelemetry
  Operator's `inject-java` annotation or the Single Step Instrumentation of the Datadog Cluster Agent's Admission
  Controller, then loads twice. Remove the expansion, and keep the other options in a separate variable.
  Removing it can change which option wins. The JVM reads `JAVA_TOOL_OPTIONS` before the command line, and the last
  occurrence of an option wins. In `exec java ${JAVA_OPTS} ${JAVA_TOOL_OPTIONS} ...`, the `JAVA_TOOL_OPTIONS` options
  come last and win over the ones of `JAVA_OPTS`. Without the expansion, the options of `JAVA_OPTS` win, for example a
  different `-XX:MaxRAMPercentage` or `-Ddd.*` value. Before the change, compare the options that both variables set
  in each workload, and remove the duplicates, keeping the value that's effective today.
- **Requirement:** use `dd-java-agent` 1.68.0 or later, the first version that supports all the settings of
  [S-01](#s-01-enable-the-ddot-sdks). Otherwise, upgrade `dd-java-agent` in the image, and
  pin its version. The minimums per feature are:

  | Feature                                                                       | Minimum `dd-java-agent` version |
  |-------------------------------------------------------------------------------|---------------------------------|
  | OTLP trace export                                                             | 1.62.0                          |
  | OpenTelemetry Metrics API                                                     | 1.61.0                          |
  | OpenTelemetry Logs API, with `opentelemetry-api` 1.27.0 or later              | 1.62.0                          |
  | JVM runtime metrics over OTLP                                                 | 1.63.0                          |
  | Sampling probability in OTLP spans, for the RED metrics                     | 1.67.0                          |
  | OpenTelemetry semantic conventions of HTTP, `DD_TRACE_OTEL_SEMANTICS_ENABLED` | 1.68.0                          |
  | Metrics shutdown in short-lived processes                                     | 1.68.0                          |

  These versions come from the [OTLP export support matrix][dd-otlp-export] and the
  [OpenTelemetry API support][dd-otel-api] pages, which are authoritative when they change. The `datadog` connector
  uses the sampling probability of the OTLP spans from Datadog Agent 7.82.0
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).
- **Requirement:** find every `-Ddd.*` system property of the JVM, and remove or align the ones that configure the
  same settings as an environment variable of this guide, for example `-Ddd.logs.injection`
  ([S-10](#s-10-send-each-log-line-to-datadog-once)) or `-Ddd.trace.propagation.style`
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). In the Java tracer, a system property takes priority
  over the environment variable of the same setting, for example `-Ddd.trace.otel.enabled` over
  `DD_TRACE_OTEL_ENABLED` ([Java tracer configuration][dd-java-config]). A leftover system property can then silently
  cancel an environment variable. Look for them:
  - in `JAVA_TOOL_OPTIONS` and `JDK_JAVA_OPTIONS`;
  - in custom variables that a startup script expands into the `java` command, for example a `JAVA_OPTS` variable;
  - in the `ENTRYPOINT` and `CMD` of the image, and in its startup scripts;
  - in a properties file that `DD_TRACE_CONFIG` points to.

  To convert a system property to its environment variable, uppercase it and replace `.` and `-` with `_`, for
  example `dd.logs.injection` becomes `DD_LOGS_INJECTION`. Also consider moving the `-Ddd.*` properties that don't
  conflict, such as `-Ddd.logs.injection=true`, to their `DD_*` environment variables, so that the configuration of
  `dd-java-agent` is in one place, as the
  [application workflow](#3-move-compatible-configuration-to-environment-variables) recommends. When you move them:
  - put the variables in the container `env` of all the workloads that had the property, not only behind the switch
    of the DDOT SDK configuration ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)),
    so that the workloads still on the Datadog SDK keep the setting;
  - check that no other definition sets the same variable with another value, such as the chart, an `envFrom`, the
    image, or the Datadog Cluster Agent's Admission Controller: unlike the system property, the variable doesn't win
    over them ([S-06](#s-06-enable-optional-datadog-features-per-workload) precedence);
  - carry `-Ddd.profiling.enabled=true` and the other `-Ddd.profiling.*` properties over as `DD_PROFILING_*`
    variables: the DDOT SDK Java agent keeps profiling, and sends the profiles to the Datadog Agent
    ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

  Keep the JVM options
  that don't configure the telemetry, such as memory settings, and the `-Ddatadog.*` properties, which configure the
  tracer's own logging: this guide doesn't require changing them. With
  `-Ddatadog.slf4j.simpleLogger.logFile=System.out`, or with the default, the standard error, the tracer's logs reach
  Datadog with the application's logs that the OpenTelemetry Collector or the Datadog Agent tails
  ([S-10](#s-10-send-each-log-line-to-datadog-once)). At the default log level, they're few, such as the startup
  configuration and warnings, and they help troubleshooting. Only when they disturb the log parsing, send them to a
  file in a writable path, for example `-Ddatadog.slf4j.simpleLogger.logFile=/tmp/dd-java-agent.log`, and read it with
  `kubectl exec`. The variable that holds the option, for example in the workload's `env`, decides who makes the
  change.
- **Requirement:** don't set `OTEL_SDK_DISABLED=true`, the `otel.sdk.disabled=true` system property, or
  `otel.sdk.disabled=true` in the OpenTelemetry configuration file, for a JVM that runs `dd-java-agent`. The DDOT SDK
  Java agent reads these settings, and turns off its tracing, its OpenTelemetry metrics and logs, and its runtime
  metrics. `DD_TRACE_ENABLED=true` turns the tracing back on, but not the other signals. Applications that start
  the upstream OpenTelemetry SDK in their code, such as with the OpenTelemetry Spring Boot starter, often use this
  variable to disable it: disable it in the application's own configuration instead, such as `otel.sdk.disabled:
  true` in the `application.yml` of a Spring Boot application, which the DDOT SDK Java agent doesn't read. Remove
  the variable from the container `env`, the Compose file, and the startup scripts. For example, in
  `src/main/resources/application.yml`:

  ```yaml
  # Disables the OpenTelemetry Spring Boot starter. The DDOT SDK Java agent doesn't read this file.
  otel:
    sdk:
      disabled: true
  ```

  Spring Boot also binds the `OTEL_SDK_DISABLED` environment variable to `otel.sdk.disabled`: a variable left in the
  environment still takes precedence over this file.

  With the declarative configuration of the starter, the property is `otel.disabled` instead
  ([OpenTelemetry Spring Boot starter SDK configuration][otel-spring-starter-sdk-config]):

  ```yaml
  # Disables the OpenTelemetry Spring Boot starter, with its declarative configuration.
  otel:
    file_format: '1.0'
    disabled: true
  ```

  Source: `OtelEnvironmentConfigSource` in `dd-trace-java`
  ([`OtelEnvironmentConfigSource.java`][dd-java-otel-env-config], version 1.69.1), which reads the system property,
  the environment variable, and the OpenTelemetry configuration file. Observed with `dd-java-agent` 1.69.1 in Docker
  Compose (2026-12-14): with `OTEL_SDK_DISABLED=true`, the Java services sent no traces and no OTLP metrics. When you
  update the `dd-java-agent` version, check that class.
- **Upstream OpenTelemetry instrumentation libraries:** disabling the upstream OpenTelemetry SDK of the application
  doesn't disable the upstream OpenTelemetry instrumentation libraries that it wires itself
  ([1. Inspect the existing setup](#1-inspect-the-existing-setup)). They duplicate the spans of the DDOT SDK Java
  agent's own instrumentation of the same library. In Java:
  - an `-autoconfigure` artifact registers itself through the Java service loader: for example,
    `opentelemetry-aws-sdk-2.2-autoconfigure` "registers itself with every client"
    ([`aws-sdk-2.2/library-autoconfigure` README][otel-aws-sdk-autoconfigure]). Replace it with its library artifact
    in the compile scope, and register the library in the code only when the upstream OpenTelemetry SDK runs. For
    example, replace `opentelemetry-aws-sdk-2.2-autoconfigure` with `opentelemetry-aws-sdk-2.2`
    ([`aws-sdk-2.2/library` README][otel-aws-sdk-library]), and register its `ExecutionInterceptor` only when the
    upstream OpenTelemetry SDK runs;
  - the `OpenTelemetry` bean of a disabled OpenTelemetry Spring Boot starter also resolves to the DDOT SDK Java agent,
    so a library built from that bean, such as `OkHttpTelemetry.builder(openTelemetry)`, still creates spans. Remove
    the library, or build it only when the upstream OpenTelemetry SDK runs.

  In Datadog, the duplicates show as a child `http.client.request` span without `component` under each
  `okhttp.request` span, or as a sibling `http.client.request` span, such as `POST /`, next to each `aws.http` span.
  Observed in the Kubernetes dry run of the AWS retail store sample application, with the DDOT SDK Java agent 1.69.1
  and the OpenTelemetry Spring Boot starter 2.17, disabled with `otel.sdk.disabled: true`
  ([cyrille-leclerc/retail-store-sample-app#1][retail-store-k8s-dry-run], 2026-12): before the fix, `ui` had 330
  `okhttp.request` and 331 `http.client.request` spans, and `carts` had 155 `aws.http` and 155 `http.client.request`
  spans; after it, only the `okhttp.request` and `aws.http` spans remained. Check the bean behavior again when you
  update `dd-java-agent` or the OpenTelemetry Spring Boot starter.
- **Pin the version:** an image that downloads `dd-java-agent` from a `latest` URL doesn't pin its version: download
  a fixed version.
- **Memory:** a DDOT SDK Java agent added to a workload that had no Java agent adds non-heap memory. In Docker
  Compose, the Spring Boot services of the AWS retail store sample application used 200 to 340 MiB more after load
  with `dd-java-agent` 1.69.1 (2026-12-16), from the `docker stats` [before][retail-store-stats-before] and
  [after][retail-store-stats-after] the switch: `ui` +338 MiB, `cart` +265 MiB, `orders` +206 MiB. It's a noisy
  measurement: the services had no fixed `-Xmx`, so part of the increase can be heap. Measure again when you update
  `dd-java-agent`. A workload that already runs `dd-java-agent` keeps about the
  same footprint with the DDOT SDK settings. Check the memory limit of each Java workload against its heap setting,
  such as `-XX:MaxRAMPercentage=75`, and compare the memory usage of the canary workload before and after the
  switch, with `kubectl top pod` or `docker stats`: otherwise, the container can be `OOMKilled` under load.
- **Logs:** `dd-java-agent` doesn't export the logs of Log4j 2, Logback, or `java.util.logging` over OTLP: tail the
  standard output of these applications ([S-10](#s-10-send-each-log-line-to-datadog-once)).
- **Verify:** check the effective JVM arguments and environment of a running pod, then the active configuration in
  the **SDK Configuration** tab of the service's **Service Config** in Datadog APM:

  ```sh
  kubectl exec <pod> --namespace <namespace> -- sh -c 'tr "\0" " " < /proc/1/cmdline; echo; env | grep -E "^(DD|OTEL|JAVA_TOOL)_"'
  ```

  `/proc/1/cmdline` shows the `java` command when the startup script starts it with `exec`. Otherwise, find the
  process ID of `java` first. The command line doesn't show the options that the JVM reads from `JAVA_TOOL_OPTIONS`:
  look for them in the JVM's `Picked up JAVA_TOOL_OPTIONS:` message, and count the `-javaagent` options of both the
  command line and that message, which must total one:

  ```sh
  kubectl logs <pod> --namespace <namespace> | grep 'Picked up JAVA_TOOL_OPTIONS'
  ```

  Then check that `dd-java-agent` logs its `DATADOG TRACER CONFIGURATION` line, a few seconds after the start:

  ```sh
  kubectl logs <pod> --namespace <namespace> | grep 'DATADOG TRACER CONFIGURATION'
  ```

  The line is in the container output only when the tracer logs there and logs its startup configuration. Look for
  it in the file of `-Ddatadog.slf4j.simpleLogger.logFile` when that option sends the tracer's logs to a file, as
  above. `DD_TRACE_STARTUP_LOGS=false` removes the line. In these cases, or when the line is missing anyway, confirm
  in Datadog APM that the workload's traces arrive. A missing line with the default logging means that the tracing is
  off, for example because of `OTEL_SDK_DISABLED=true`.
- **Conflicts:** if the Datadog Cluster Agent's Admission Controller or another mechanism also adds a `-javaagent`, keep
  only one ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)).

### S-10: Send each log line to Datadog once

- **Requirement:** each log record reaches Datadog through one path: either the `daemon` OpenTelemetry Collector or
  the Datadog Agent tailing the container's standard output and error, or OTLP export from the SDK. The reference
  configuration tails the standard output: the `file_log` receiver of the `daemon` OpenTelemetry Collector tails the
  logs of every pod, with `include: [/var/log/pods/*/*/*.log]` and no `exclude`. S-01 sets `DD_LOGS_OTEL_ENABLED=true`
  for Java, Go, and Node.js, and for the Datadog SDK for Ruby, whose DDOT SDKs only export the logs emitted with the OpenTelemetry Logs API, and the
  `dotnet` and `python` sections of the `Instrumentation` set it to `false`. With `true`, the Python and .NET DDOT SDKs
  would also export the logs of the application's logging library over OTLP (see the table below), so every log line
  that the application also prints would reach Datadog twice.
- **Requirement:** inspect the existing log ownership before changing it. Render the configuration of every
  OpenTelemetry Collector and Datadog Agent that can collect the workload's logs. Record the matching
  `file_log.include` and `file_log.exclude` patterns. When an existing receiver already matches the workload, adapt
  that receiver instead of adding another one.
- **Fix:** choose a path for each log stream of the workload:
  - **Tail the standard output,** when the application already logs to it. This path collects everything the
    container prints, including the output of libraries that the SDK doesn't instrument. When the SDK exports the
    events of the application's logging library over OTLP, set `DD_LOGS_OTEL_ENABLED=false` in the workload's
    container `env`, which takes precedence over the `Instrumentation`
    ([S-06](#s-06-enable-optional-datadog-features-per-workload)): see the table below. Keep log injection,
    `DD_LOGS_INJECTION=true`, so that the log lines carry the trace and span IDs, and prefer JSON logs. Log injection
    stays on with `DD_LOGS_OTEL_ENABLED=true` in the DDOT SDKs for Java, .NET, and Go, in the Datadog SDK for PHP, except on a
    Monolog logger with the OpenTelemetry Monolog handler attached, and in these SDK versions or later:

    | SDK | Minimum version | Source |
    |-----|-----------------|--------|
    | DDOT SDK for Node.js | `dd-trace` 5.139.0 or 6.28.0 | [dd-trace-js#11714][dd-trace-js-11714] |
    | Datadog SDK for Ruby | `datadog` 2.50.0 | [dd-trace-rb#6807][dd-trace-rb-6807], [release notes][dd-trace-rb-2-50-0] |

    Earlier versions of these SDKs turn off log injection when `DD_LOGS_OTEL_ENABLED=true`: upgrade the SDK, or set
    `DD_LOGS_OTEL_ENABLED=false` for the workloads whose logs are tailed. Remove this sentence once these versions are
    the oldest that this guide supports.

    The released versions of the DDOT SDK for Python also turn off log injection when `DD_LOGS_OTEL_ENABLED=true`. Keep
    `DD_LOGS_OTEL_ENABLED=false` for its tailed workloads, which the table below already requires to avoid duplicate
    logs. [dd-trace-py#22523][dd-trace-py-22523] keeps log injection on: once a `ddtrace` release includes it, add
    Python to the table above, with that version, checked in the release notes.
  - **Export the logs over OTLP.** The log records carry the trace context and the resource attributes of the SDK,
    without parsing. Only the log events of the logging libraries that the SDK supports are exported. Exclude the
    container's log files from `file_log`, with a pattern of the form
    `/var/log/pods/<namespace>_<pod name prefix>*_*/<container name>/*.log` in its `exclude` list.
- **Python log coverage:** the SDK's root logging handler does not capture records from loggers with
  `propagate=False`. Before replacing stdout collection with SDK log export, verify delivery through the
  application's actual loggers. Keep stdout tailing with `DD_LOGS_OTEL_ENABLED=false` when it preserves
  log records that SDK export misses.
- **Link the tailed logs to their traces:** log one JSON object per line, with the trace ID of the request in a
  `dd.trace_id` or `trace_id` key, and its span ID in `dd.span_id` or `span_id`. Datadog parses the JSON lines that
  the `daemon` OpenTelemetry Collector tails and exports with the Datadog exporter, and sets the trace ID of the log
  from these keys, including the 32-hexadecimal-character trace IDs of the OpenTelemetry API. The
  OpenTelemetry Collector doesn't need to parse the lines. For example:
  - **Java, with Spring Boot 3.4 or later:** set `LOGGING_STRUCTURED_FORMAT_CONSOLE=logstash` in the container `env`.
    Spring Boot then writes its logs in JSON, with the MDC, where the DDOT SDK Java agent puts `dd.trace_id`,
    `dd.span_id`, `trace_id`, and `span_id` ([Spring Boot structured logging][spring-boot-structured-logging]).
  - **Loggers that the SDK doesn't inject the IDs into,** such as the NestJS logger in Node.js, or the access log of
    Gin in Go: write the JSON lines with the IDs of the active span, read from the OpenTelemetry API, which works with
    the DDOT SDKs and with the upstream OpenTelemetry SDKs. In Node.js, register the `TracerProvider` of the DDOT SDK
    first ([S-01](#s-01-enable-the-ddot-sdks)). In Go compiled with Orchestrion, the OpenTelemetry API doesn't return
    the active span of the DDOT SDK for Go ([known gaps](#known-gaps), [orchestrion#936][orchestrion-936]): read the
    IDs from `tracer.SpanFromContext` of `dd-trace-go`, and fall back to the OpenTelemetry API in the builds without
    Orchestrion.

  Verify: in the Log Explorer, search for `trace_id:<trace ID>` with the trace ID of a request, which finds the logs of
  every service that the request went through.

  This path is verified with the DDOT Collector deployed with the OpenTelemetry Kube Stack Helm chart. The other
  combinations of SDKs, log paths, and pipelines, such as plain-text lines or OTLP ingest in the Datadog Agent, are
  under review in OTEL-3491.
- **`DD_LOGS_OTEL_ENABLED=true` per language:** it always exports the logs that the application emits with the
  OpenTelemetry Logs API ([OpenTelemetry API support][dd-otel-api]). Only some DDOT SDKs also capture the
  application's usual logging library, in parallel with its existing output, such as the standard output. Their log
  lines then reach Datadog twice when that output is also tailed:

  | SDK | Logging library captured with `DD_LOGS_OTEL_ENABLED=true` | When the standard output is tailed |
  |-----|-----------------------------------------------------------|------------------------------------|
  | DDOT SDK for Python | Python's `logging` module: the SDK attaches an OpenTelemetry `LoggingHandler` to the root logger | Set `DD_LOGS_OTEL_ENABLED=false`, or export over OTLP and stop tailing |
  | DDOT SDK for .NET | `ILogger` (`Microsoft.Extensions.Logging`): the SDK adds a logger provider to the application's `LoggerFactory`. Not Serilog, NLog, or log4net | Same as Python for `ILogger` |
  | DDOT SDK Java agent | None: not Log4j 2, Logback, or `java.util.logging` | Keep `DD_LOGS_OTEL_ENABLED=true` |
  | DDOT SDK for Node.js | None: not winston, pino, or bunyan | Keep `DD_LOGS_OTEL_ENABLED=true` |
  | DDOT SDK for Go | None: logs are only exported after the application sets up the OpenTelemetry logger provider | Keep `DD_LOGS_OTEL_ENABLED=true` |
  | Datadog SDK for Ruby, which has no DDOT SDK | None: not Ruby's `Logger` | Keep `DD_LOGS_OTEL_ENABLED=true` |
  | Datadog SDK for PHP, which has no DDOT SDK | Monolog, only when the application attaches the OpenTelemetry Monolog handler to a logger | Keep `DD_LOGS_OTEL_ENABLED=true`, unless that handler and a standard output handler are both attached |

  **.NET, `AddJsonConsole`: export these logs over OTLP.** The lines of the JSON console formatter have their text in
  `Message` and their trace ID inside `Scopes`. When a Datadog Agent tails them, they arrive in Datadog with an empty
  message and no trace ID, also with `IncludeScopes` (observed on 2027-01-01 with the .NET tracer 3.61.1 on .NET 10).
  Export them over OTLP, and make the Datadog Agent skip the same lines. Each record then arrived once, with its message
  and its trace ID, with the DDOT SDK and with the upstream OpenTelemetry SDK 1.21.0. With the upstream SDK, read the
  `ClearProviders()` limitation of [S-14](#s-14-configure-the-upstream-opentelemetry-sdks) first: an application that
  calls it would then send no logs at all.

  In Docker Compose, in `compose.yaml`, under `services.<service>`:

  ```yaml
  services:
    shipping:
      environment:
        DD_LOGS_OTEL_ENABLED: "true" # DDOT SDK. With the upstream OpenTelemetry SDK: OTEL_LOGS_EXPORTER: otlp
      labels:
        com.datadoghq.ad.logs: '[{"source": "csharp", "service": "shipping", "log_processing_rules": [{"type": "exclude_at_match", "name": "ilogger_sent_over_otlp", "pattern": "^\\{\"EventId\":"}]}]'
  ```

  On Kubernetes, in the manifest of the workload, under `spec.template`. Replace `shipping` in the annotation key with
  the name of the container. This form isn't tested:

  ```yaml
  spec:
    template:
      metadata:
        annotations:
          ad.datadoghq.com/shipping.logs: '[{"source": "csharp", "service": "shipping", "log_processing_rules": [{"type": "exclude_at_match", "name": "ilogger_sent_over_otlp", "pattern": "^\\{\"EventId\":"}]}]'
      spec:
        containers:
          - name: shipping
            env:
              - name: DD_LOGS_OTEL_ENABLED # DDOT SDK. With the upstream OpenTelemetry SDK: OTEL_LOGS_EXPORTER, otlp
                value: "true"
  ```

  The rule comes from
  [Advanced Log Collection](https://docs.datadoghq.com/agent/logs/advanced_log_collection/#filter-logs).

  **Python, plain-text lines with the upstream OpenTelemetry SDK: export these logs over OTLP.** The lines of a
  `logging.basicConfig` text format carry no trace ID, so the tailed copy doesn't link to its trace. Export the records,
  which carry it, and make the Datadog Agent skip the same lines. The `multi_line` rule first groups a traceback with the
  line that it follows, so that both are skipped. This example matches
  `format="%(asctime)s %(levelname)s %(name)s %(message)s"`: adapt both patterns to the format of the application, and
  change them together. It keeps the lines of gunicorn, which start with `[`. In Docker Compose, in `compose.yaml`, under
  `services.<service>`:

  ```yaml
  services:
    reviews:
      environment:
        OTEL_LOGS_EXPORTER: otlp # upstream OpenTelemetry SDK
      labels:
        com.datadoghq.ad.logs: '[{"source": "python", "service": "reviews", "log_processing_rules": [{"type": "multi_line", "name": "line_starts_with_a_date", "pattern": "(\\d{4}-\\d{2}-\\d{2} |\\[\\d{4}-\\d{2}-\\d{2} )"}, {"type": "exclude_at_match", "name": "logging_sent_over_otlp", "pattern": "^\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2},\\d{3} [A-Z]+ "}]}]'
  ```

  Each record then arrived once, with its trace ID (2027-01-01, `opentelemetry-distro` 0.67b2, Datadog Agent 7.85.5).
  Tracebacks aren't tested. An undated line that follows a dated one, such as the output of `print`, is skipped too, and
  the SDK doesn't export it: keep tailing when the application needs these lines.

  For example, a Java application that logs with Log4j 2 to the standard output keeps tailing it, with
  `DD_LOGS_INJECTION=true`, and keeps `DD_LOGS_OTEL_ENABLED=true` for the logs it emits with the OpenTelemetry Logs
  API. Check that the log lines still carry the trace and span IDs. The Python, .NET, Java, Node.js, and Ruby rows are
  read from the source code of the Datadog SDKs; the Go and PHP rows come from the
  [OpenTelemetry API support][dd-otel-api] page. The table doesn't cover the upstream OpenTelemetry SDKs, which
  don't read `DD_LOGS_OTEL_ENABLED`. The Datadog SDKs for Ruby and PHP support the OpenTelemetry Logs API
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

  With `DD_LOGS_OTEL_ENABLED=false`, the SDK doesn't export the logs that the application emits with the
  OpenTelemetry Logs API, including the logs that logging-library bridges send through it. When a workload sends its
  logs only this way, for example after a migration from the upstream OpenTelemetry SDKs, set
  `DD_LOGS_OTEL_ENABLED=true` in its container `env`.
- **JSON logs with a `hostname` attribute, such as pino's, get the wrong host.** Datadog takes the host of a log from
  its `host`, `hostname`, or `syslog.hostname` JSON attribute. pino writes the container ID, or the pod name on
  Kubernetes, in `hostname`, so its log lines lose the host and the host tags of the machine. Observed on 2027-01-01
  with pino and a Datadog Agent in Docker Compose. It doesn't come from the migration, and the trace link still works:
  report it, and propose one of the fixes of
  [Hostname preprocessing](https://docs.datadoghq.com/containers/troubleshooting/log-collection/#hostname-preprocessing),
  such as a `mask_sequences` rule that renames `"hostname"`. In Docker Compose, in `compose.yaml`, under
  `services.<service>.labels`:

  ```yaml
  services:
    web:
      labels:
        com.datadoghq.ad.logs: '[{"source": "nodejs", "service": "web", "log_processing_rules": [{"type": "mask_sequences", "name": "rename_hostname", "pattern": "\"hostname\":", "replace_placeholder": "\"container_hostname\":"}]}]'
  ```

  On Kubernetes, in the manifest of the workload, under `spec.template.metadata.annotations`. Replace `web` in the key
  with the name of the container. This form isn't tested:

  ```yaml
  ad.datadoghq.com/web.logs: '[{"source": "nodejs", "service": "web", "log_processing_rules": [{"type": "mask_sequences", "name": "rename_hostname", "pattern": "\"hostname\":", "replace_placeholder": "\"container_hostname\":"}]}]'
  ```

  With this label in Docker Compose, the logs of pino arrived with the host of the Datadog Agent, and the container ID
  in `container_hostname` (2027-01-01, Datadog Agent 7.85.5).
- **Conflicts:** don't disable `file_log` for all the pods: it also collects the logs of the workloads that don't
  export logs over OTLP. Record the path chosen for each workload.
- **Conflicts:** the `ad.datadoghq.com/logs_exclude: "true"` annotation only stops the Datadog Agent from collecting
  the container logs. OpenTelemetry `file_log` receivers don't read this annotation. To stop an OpenTelemetry
  Collector from tailing a workload, change that receiver's `include` or `exclude` patterns.
- **Verify:** emit a marked record through the application's existing logging library and check that it appears once
  in Datadog Log Explorer and links to its trace. Test OpenTelemetry Logs API records separately when the application
  emits them. A successful API probe doesn't establish that Logback or another logging library's events are exported
  over OTLP. Record the verified path for each log stream. The logs link to their trace through the reserved
  `trace_id` attribute. The pod of a log is the `pod_name` tag when the Datadog Agent tails the logs, and the
  `@k8s.pod.name` attribute when the `daemon` OpenTelemetry Collector tails them. With the Docker container runtime,
  log lines over 16 KB, such as JSON stack traces, arrive split, unparsed, and without their trace ID. Docker writes
  a longer line as several log entries of 16 KiB, `defaultBufSize = 16 * 1024` in moby's
  [`daemon/logger/copier.go`][moby-log-copier]. The `container` operator recombines the partial lines of the
  `cri-o` and `containerd` formats, but not of the `docker` format, which needs a `recombine` operator
  ([`container` operator][otel-container-operator]). Observed in the Kubernetes dry runs of the `dd-apm` skills on
  the AWS retail store sample application ([datadog-labs/agent-skills#249][dd-apm-skills-249], 2026-12).

  To recombine them, add a `recombine` operator right after the `container` operator
  ([`recombine` operator][otel-recombine-operator]): in Kubernetes, in
  `collectors.daemon.config.receivers.file_log.operators` of `values.yaml`; in Docker Compose, in the `operators` of
  the `file_log` receivers of `receiver_creator/logs` in `ddot-collector/config.yaml`
  ([Docker Compose logs](#collect-the-container-logs-and-metrics-in-docker-compose)).
  Docker's `json-file` logging driver ends a complete line with a newline, and leaves it out of the partial entries
  ([`marshalMessage` in `jsonfilelog.go`][moby-jsonfilelog]), and the `docker` format keeps that newline in the body:

  ```yaml
  operators:
    - type: container
      id: container-parser
    # Docker's json-file logs only: recombine the 16 KiB partial entries of a long line, up to its final newline,
    # per file and stream, since stdout and stderr share the file
    - type: add
      id: docker-recombine-key
      field: attributes.docker_recombine_key
      value: EXPR((attributes["log.file.path"] ?? "") + "|" + attributes["log.iostream"])
    - type: recombine
      id: docker-partial-recombine
      combine_field: body
      combine_with: ""
      is_last_entry: 'body matches "\n$"'
      source_identifier: attributes.docker_recombine_key
      max_log_size: 102400
    - type: remove
      id: docker-recombine-key-remove
      field: attributes.docker_recombine_key
  ```

  Only add it for Docker's `json-file` logs: with the `containerd` and `cri-o` formats, the body has no final
  newline, so the operator would combine unrelated lines until `max_log_size` or its flush period. In Kubernetes,
  keep the other operators of the list, since Helm replaces lists. A container writes stdout and stderr to the same
  file: grouped by file only, the default `source_identifier`, a stderr line written in the middle of a long stdout
  line would end the stdout group and be merged into it, the same problem as the `container` operator has for CRI
  logs
  ([opentelemetry-collector-contrib#52471](https://github.com/open-telemetry/opentelemetry-collector-contrib/issues/52471),
  2026-12-17, open). The `add` operator builds a key from the file, `log.file.path`, which the `logsCollection`
  preset adds in Kubernetes, and the stream, `log.iostream`, which the `container` operator sets. In Docker Compose,
  the example doesn't add `log.file.path` (`include_file_path: false`), and each `file_log` receiver reads one file,
  so the key is the stream. The `remove` operator drops the key after the recombination. This configuration wasn't
  tested in the dry runs.

  [opentelemetry-collector-contrib#54631](https://github.com/open-telemetry/opentelemetry-collector-contrib/issues/54631)
  (2026-12-17, open) requests that the `container` operator recombine the partial lines of the `docker` format
  itself, as it does for `cri-o` and `containerd`. Once a release of the OpenTelemetry Collector Contrib and of the
  DDOT Collector includes it, remove this `recombine` operator.

### S-11: Align Datadog Unified Service Tagging with the OpenTelemetry service identity

- **Outside Kubernetes:** when the container has `DD_SERVICE`, `DD_VERSION`, or `DD_ENV`, set `OTEL_SERVICE_NAME`
  and the `service.version` and `deployment.environment.name` entries of `OTEL_RESOURCE_ATTRIBUTES` to the same
  values, from the same variables of the deployment, and keep the `DD_*` variables
  ([Service identity and endpoints](#service-identity-and-endpoints)). The
  labels and annotations of this rule don't apply.
- **Requirement:** when workloads have the [Unified Service Tagging][dd-unified-service-tagging] labels
  `tags.datadoghq.com/service`, `tags.datadoghq.com/version`, and `tags.datadoghq.com/env`, on the pod template or the
  parent workload, the OpenTelemetry service identity of the workload has the same values: `service.name`,
  `service.version`, and `deployment.environment.name`. Pods with several containers can have per-container labels,
  such as `tags.datadoghq.com/<container name>.service`.
- **Why:** these labels set more than the SDK configuration:
  - the Datadog Agent tags the telemetry it collects about the containers, such as logs and metrics, from them;
  - the Datadog Cluster Agent's Admission Controller injects `DD_SERVICE`, `DD_VERSION`, and `DD_ENV` from them in
    the pods it mutates, and manifests often set the same variables from the labels with the downward API;
  - in the DDOT SDKs, these `DD_*` variables can take precedence over the OpenTelemetry values
    ([OpenTelemetry environment variable interoperability][dd-otel-env]).

  When the values differ, the traces, logs, and metrics of a workload get different `service`, `version`, or `env`
  tags, and Datadog can't correlate them.
- **Requirement, strongly recommended:** when a workload already has a Datadog value, a `tags.datadoghq.com/*` label
  or a `DD_SERVICE`, `DD_VERSION`, or `DD_ENV` variable, that value is the source of the OpenTelemetry service
  identity. Set it in the `resource.opentelemetry.io/*` pod annotations, which:
  - the OpenTelemetry Operator adds to the `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` that it injects in the
    workloads it instruments. They take precedence over the `resourceAttributes` of the `Instrumentation`, such as the
    chart's defaults of [C-11](#c-11-set-the-deployment-environment). Don't set `OTEL_SERVICE_NAME` or
    `OTEL_RESOURCE_ATTRIBUTES` in these containers: the container's variables take precedence over the annotations
    and over the `Instrumentation`, and they would hide the values of both (see the
    [OpenTelemetry Operator's priority of resource attributes][otel-operator-resource-attributes]);
  - without the OpenTelemetry Operator, the SDK variables of [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) read with
    the downward API to configure the SDK: `OTEL_SERVICE_NAME`, and the `service.version` and
    `deployment.environment.name` entries of `OTEL_RESOURCE_ATTRIBUTES`. The `admission.datadoghq.com/enabled: "false"`
    label of S-08 stops the Datadog Cluster Agent's Admission Controller from injecting the `DD_*` variables from the
    labels, so the SDK only gets these values from the annotations;
  - the `k8s_attributes` processor reads for the telemetry that the OpenTelemetry Collector collects about the pod,
    such as its logs and metrics
    ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)).

  | Datadog source                                 | OpenTelemetry attribute       | SDK variable                                                                   | Pod annotation                                         |
  |------------------------------------------------|-------------------------------|--------------------------------------------------------------------------------|--------------------------------------------------------|
  | `tags.datadoghq.com/service` or `DD_SERVICE`   | `service.name`                | `OTEL_SERVICE_NAME`                                                            | `resource.opentelemetry.io/service.name`               |
  | `tags.datadoghq.com/version` or `DD_VERSION`   | `service.version`             | `OTEL_RESOURCE_ATTRIBUTES`, through `OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION` | `resource.opentelemetry.io/service.version`            |
  | `tags.datadoghq.com/env` or `DD_ENV`           | `deployment.environment.name` | `OTEL_RESOURCE_ATTRIBUTES`, through `OTEL_RESOURCE_ATTRIBUTES_DEPLOYMENT_ENVIRONMENT_NAME` | `resource.opentelemetry.io/deployment.environment.name` |

  This keeps the existing Datadog service name, so the APM service, its monitors, and its history continue after the
  migration ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

  Set the other environment-specific attributes, such as `k8s.cluster.name`, with the same mechanism as the
  workload's Datadog environment ([C-11](#c-11-set-the-deployment-environment)).
- **Requirement:** when the configuration has no Datadog value but the workload already reports to Datadog APM, the
  values in effect today are the source of `service.name` and `deployment.environment.name`. The Datadog SDK can
  derive a service name itself, for example from the jar or the main class in Java, the Datadog Cluster Agent's
  Admission Controller can inject `DD_SERVICE` from the workload name, and the Datadog Agent can add its own `env`.
  Nothing in the manifests or the chart shows these values, and the `admission.datadoghq.com/enabled: "false"` label
  of S-08 stops the injection. Read them from a running pod, before the switch:
  - in the configuration line that the Datadog SDK logs at startup, for example `DATADOG TRACER CONFIGURATION` in
    Java, which has the `service`, `env`, and `version` in effect:
    `kubectl logs <pod> --namespace <namespace> | grep 'DATADOG TRACER CONFIGURATION'`. Read it before the switch:
    the DDOT SDK Java agent logs `"env":null` when the environment comes from
    `deployment.environment.name` in `OTEL_RESOURCE_ATTRIBUTES`, although Datadog shows the right `env`;
  - or in Datadog APM, in the tags of the service, or in the **SDK Configuration** tab of its **Service Config**.
  - when the startup line has no `env` but Datadog APM shows one, in the default `env` of the Datadog Agent. The
    Datadog Agent applies it to the traces that arrive without one, from its `apm_config.env` or `env` settings, or
    an `env:` entry of its `tags`, such as `DD_ENV`, `DD_TAGS`, or `spec.global.tags` of the `DatadogAgent`:
    `kubectl exec <Datadog Agent pod> --namespace <namespace> -c agent -- agent config | grep -E '^ *env:|^tags:'`.
    This default is a value for the whole cluster: [C-11](#c-11-set-the-deployment-environment) says where to set it
    after the switch.

  Then pin them, as for a Datadog value: in the `tags.datadoghq.com/*` labels, the SDK variables, and the
  annotations, with the same value. For `service.version`, which changes on every release, the image tag of S-08
  is enough. Use the other sources of S-08, such as the chart's service name, only for the workloads that don't report
  to Datadog APM yet. When no `env` is in effect, or when the `env` in effect is the default of the
  Datadog Agent, set `deployment.environment.name` as [C-11](#c-11-set-the-deployment-environment) describes, with
  that value.
- **Requirement:** don't change the `service` or `env` of a workload that reports to Datadog APM without the user's
  approval. Report each change as a decision, with the value before and after.
- **Requirement:** when the workload carries `deployment.environment.name`, the OpenTelemetry Collector doesn't
  overwrite it. When you set `deployment.environment.name` in the `resourceAttributes` of the OpenTelemetry Kube Stack
  Helm chart, also set `resourceAttributesAction: insert`: the chart's default, `upsert`, overwrites the workload's
  value. Without the chart, use a `resource` processor with `action: insert`, after `k8s_attributes`, as the conflicts
  of [C-11](#c-11-set-the-deployment-environment) describe.
  The same applies to the bundled DDOT Collector
  ([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)). The OpenTelemetry
  Collectors don't set `service.name` or `service.version`, and the `infraattributes` processor only adds the values
  that the telemetry doesn't have.
- **Troubleshooting:** when SDK telemetry has the expected `env` but pod logs have the OpenTelemetry Collector's
  cluster-wide default, inspect the log pipeline for a `resource` processor that uses `action: upsert` on
  `deployment.environment.name`. Change the default to `action: insert`, after `k8s_attributes`, so that the workload
  annotation or resource attribute wins.
- **Exception:** in pods whose containers have different services, with per-container labels such as
  `tags.datadoghq.com/<container name>.service`, don't set the pod-level `resource.opentelemetry.io/service.name` and
  `resource.opentelemetry.io/service.version` annotations: they'd apply the same values to all the containers. Set the
  values in the SDK variables of each container. The `k8s_attributes` processor doesn't overwrite the attributes that
  the SDK's telemetry already has.
- **Fix:**
  - Make the `resource.opentelemetry.io/*` annotations the source of the service identity, and read the OpenTelemetry
    variables from them with the downward API, as in
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator). In a shared Helm chart, use the
    same chart value for both. Keep the labels while the Datadog Agent collects telemetry about these workloads, with
    the same values: a label and an annotation can't read each other.
  - Find the tools that change the labels after the deployment, such as a deployment script that runs
    `kubectl label` or `kubectl patch` on `tags.datadoghq.com/version`, and make them change the
    `resource.opentelemetry.io/*` annotation of the same attribute in the same patch. Otherwise, `DD_VERSION` follows
    the label, `service.version` keeps the annotation's value, and the two versions differ.
  - When you add `tags.datadoghq.com/*` labels from existing `DD_SERVICE`, `DD_VERSION`, or `DD_ENV` variables, don't
    delete the variables: removing them can cause regressions that users can't predict, for example in a Datadog
    feature or a startup script that reads them. Keep each variable, with its value read from the label with the
    downward API, and say in its comment that it can be removed, because the label replaces it. In the comment of
    each label, say where its value comes from, for example the variable and the ConfigMap that it read, so that
    reviewers can check the values:

    ```yaml
    spec:
      template:
        metadata:
          labels:
            # Same values as the resource.opentelemetry.io/* annotations, for the telemetry that the Datadog Agent
            # collects about the containers.
            # From `DD_SERVICE: <service name>` of the container env, which now reads this label.
            tags.datadoghq.com/service: <service name>
            # From `DD_VERSION: <service version>` of the container env, which now reads this label.
            tags.datadoghq.com/version: <service version>
          annotations:
            resource.opentelemetry.io/service.name: <service name>
            resource.opentelemetry.io/service.version: <service version>
        spec:
          containers:
            - env:
                - name: OTEL_SERVICE_NAME
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.annotations['resource.opentelemetry.io/service.name']
                - name: OTEL_RESOURCE_ATTRIBUTES_SERVICE_VERSION
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.annotations['resource.opentelemetry.io/service.version']
                # Kept to avoid any regression, but removable: the tags.datadoghq.com/* labels replace them.
                - name: DD_SERVICE
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.labels['tags.datadoghq.com/service']
                - name: DD_VERSION
                  valueFrom:
                    fieldRef:
                      fieldPath: metadata.labels['tags.datadoghq.com/version']
    ```

  - Copy the values of the `DD_SERVICE`, `DD_VERSION`, and `DD_ENV` variables that the manifests set to the
    OpenTelemetry annotations, and to the matching `tags.datadoghq.com/*` labels when the workload doesn't have them:
    the Datadog Agent tags the telemetry it collects about the containers from the labels or these variables. Then
    make the variables read the labels, as above, instead of deleting them. Then check the injected ones: the
    Datadog Cluster Agent's Admission Controller doesn't mutate pods that have the
    `admission.datadoghq.com/enabled: "false"` label
    ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation),
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)), and injects them in the other
    pods.
  - When the workload has no Datadog `env` and the OpenTelemetry Collector sets `deployment.environment.name`, use the
    same value for a `tags.datadoghq.com/env` label that you add later
    ([C-11](#c-11-set-the-deployment-environment)).
- **Verify:** check the effective variables of a running pod with
  `kubectl exec <pod> --namespace <namespace> -- env | grep -E '^(DD|OTEL)_'`, then check in Datadog that the traces,
  logs, and container metrics of the workload have the same `service`, `version`, and `env` tags.

### S-12: Send OTLP to the Datadog Agent instead of standalone OpenTelemetry Collectors

- **Docker and Docker Compose:** this rule covers Kubernetes. For a Datadog Agent in Docker that receives OTLP, use
  [Collect the container logs and metrics in Docker Compose](#collect-the-container-logs-and-metrics-in-docker-compose).
- **Requirement:** when an OpenTelemetry Collector DaemonSet deployed with the OpenTelemetry community tools isn't an
  option ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)), the DDOT SDKs export OTLP to
  the Datadog Agent DaemonSet, in decreasing order of preference:
  - **The DDOT Collector bundled in the Datadog Agent:** enable `spec.features.otelCollector.enabled` in the
    `DatadogAgent`, which runs an OpenTelemetry Collector in the `otel-agent` container of the Datadog Agent, on ports
    4317 and 4318. It has the same support of the OpenTelemetry Collector components as the standalone DDOT Collector.
    When you override the Datadog Agent image tag, use 7.67.0 or later, without the `-full` suffix: the Datadog
    Operator rejects a `-full` tag for this feature ([DDOT Collector in the Datadog Agent][dd-ddot-collector-agent]).
  - **OTLP ingest in the Datadog Agent:** enable `spec.features.otlp.receiver.protocols.grpc.enabled` and
    `spec.features.otlp.receiver.protocols.http.enabled`, which open ports 4317 and 4318. For logs, also enable
    `spec.features.logCollection.enabled`, and set `DD_OTLP_CONFIG_LOGS_ENABLED=true` in
    `spec.override.nodeAgent.containers.agent.env`: OTLP logs ingestion is off by default, and requires Datadog Agent
    7.48.0 or later ([OTLP ingest in the Datadog Agent][dd-otlp-ingest]).
- **Requirement:** point the SDKs at the Datadog Agent of their own node: the Datadog Agent doesn't accept OTLP from
  another node. In the container `env`, replace the `daemon` OpenTelemetry Collector endpoint of
  [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator):
  - **With the bundled DDOT Collector,** use the local Service of the Datadog Agent, `<DatadogAgent name>-agent`, the
    same convention as `DD_AGENT_HOST`. The Datadog Operator adds the ports 4317 and 4318 to this Service, with
    `internalTrafficPolicy: Local`, so that it reaches the Datadog Agent of the same node, on Kubernetes 1.22 or later:

    ```yaml
    - name: OTEL_EXPORTER_OTLP_ENDPOINT
      value: http://<DatadogAgent name>-agent.<namespace>.svc.cluster.local:4318
    ```

  - **With OTLP ingest, or on Kubernetes versions before 1.22,** use the node IP. The Datadog Operator publishes the
    ports of the bundled DDOT Collector as host ports by default, and the
    [OTLP ingest in the Datadog Agent][dd-otlp-ingest] docs use this endpoint. It only works when the Datadog Agent's
    container has a `hostPort` for the OTLP port. Without one, use the Service of the Datadog Agent when it has
    this port and `internalTrafficPolicy: Local`:

    ```yaml
    - name: HOST_IP
      valueFrom:
        fieldRef:
          fieldPath: status.hostIP
    - name: OTEL_EXPORTER_OTLP_ENDPOINT
      value: http://$(HOST_IP):4318
    ```

- **Fix, with the bundled DDOT Collector: add the `k8s_attributes` processor.** Datadog supports it as a community
  component of the upstream OpenTelemetry Collector Contrib, and it applies the OpenTelemetry Kubernetes conventions to
  all the telemetry ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes)). The Datadog Operator
  doesn't set it up: its default configuration of the bundled DDOT Collector only has the `infraattributes` processor,
  and the ClusterRole of the Datadog Agent doesn't allow `k8s_attributes` to watch the pods. Three changes are needed.
  All three are workarounds ([instructions for coding agents](#instructions-for-coding-agents), step 7), with the
  Datadog Operator and with the `datadog` Helm chart: OTEL-3474 tracks
  applying the OpenTelemetry Kubernetes conventions in the bundled DDOT Collector with a single setting, while keeping
  its default configuration. Remove the three changes once the Datadog Agent offers it:
  1. **The DDOT Collector configuration:** in `spec.features.otelCollector.conf.configData`, which replaces the default
     configuration, add the `k8s_attributes` processor of
     [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs), with its `filter`,
     `extract.otel_annotations: true`, `extract.metadata`, and `pod_association`, to every pipeline that receives the
     telemetry of the workloads. Keep `infraattributes` after it, to add the Datadog Agent tagger's tags. Start from
     the default configuration, as the next item explains.
  2. **The node name:** `k8s_attributes` only watches the pods of its node with `filter.node_from_env_var`, but the
     Datadog Operator only gives the `otel-agent` container the node IP, in `DD_KUBERNETES_KUBELET_HOST`. Add the
     node name in the `DatadogAgent`:

     ```yaml
     spec:
       override:
         nodeAgent:
           containers:
             otel-agent:
               env:
                 # Workaround: the Datadog Operator doesn't give the otel-agent container the node name, which the
                 # k8s_attributes processor needs (filter.node_from_env_var). Remove when the Datadog Operator adds it
                 # (https://github.com/DataDog/datadog-operator/issues/3863, fixed by
                 # https://github.com/DataDog/datadog-operator/pull/3864).
                 - name: K8S_NODE_NAME
                   valueFrom:
                     fieldRef:
                       fieldPath: spec.nodeName
     ```

     This is a workaround ([instructions for coding agents](#instructions-for-coding-agents), step 7). The
     OpenTelemetry Kube Stack Helm chart, for comparison, adds `K8S_NODE_NAME` to its OpenTelemetry Collectors itself.

  3. **The RBAC:** grant the ServiceAccount of the Datadog Agent DaemonSet the permissions of the
     [`k8s_attributes` RBAC][otel-k8sattributes-rbac], the same ones that the Datadog Operator grants its OpenTelemetry
     Agent Gateway, plus `get`, `list`, and `watch` on `nodes` if you extract node metadata, such as `k8s.node.uid`
     or node labels ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). Find the
     ServiceAccount name with
     `kubectl get daemonset --namespace <Datadog Agent namespace> -o jsonpath='{.items[*].spec.template.spec.serviceAccountName}'`:

     This is also a workaround: the Datadog Operator only grants these permissions to its OpenTelemetry Agent Gateway,
     whatever the name of the processor, and not to the `otel-agent` container of the Datadog Agent DaemonSet.

     ```yaml
     # Workaround: the Datadog Operator doesn't grant the permissions of the k8s_attributes processor to the
     # otel-agent container of the Datadog Agent DaemonSet. Remove this file when the Datadog Operator grants them
     # (https://github.com/DataDog/datadog-operator/issues/3862, fixed by
     # https://github.com/DataDog/datadog-operator/pull/3865 for the k8s_attributes processors of configData; keep it
     # for a configuration in a ConfigMap, which the Datadog Operator doesn't inspect).
     apiVersion: rbac.authorization.k8s.io/v1
     kind: ClusterRole
     metadata:
       name: datadog-agent-k8s-attributes
     rules:
       - apiGroups: [""]
         resources: ["pods", "namespaces"]
         verbs: ["get", "watch", "list"]
       - apiGroups: ["apps"]
         resources: ["replicasets"]
         verbs: ["get", "watch", "list"]
     ---
     apiVersion: rbac.authorization.k8s.io/v1
     kind: ClusterRoleBinding
     metadata:
       name: datadog-agent-k8s-attributes
     roleRef:
       apiGroup: rbac.authorization.k8s.io
       kind: ClusterRole
       name: datadog-agent-k8s-attributes
     subjects:
       - kind: ServiceAccount
         name: <ServiceAccount of the Datadog Agent DaemonSet>
         namespace: <Datadog Agent namespace>
     ```

- **The starting configuration of the bundled DDOT Collector.** `configData` replaces the
  [default configuration of the Datadog Operator][dd-operator-otel-default-config]: copy that default into
  `configData`, add `k8s_attributes` before `infraattributes` in its `traces`, `metrics`, and `logs` pipelines, and
  keep the rest. The default configuration has:
  - an `otlp` receiver on ports 4317 (gRPC) and 4318 (HTTP);
  - a `datadog` exporter and a `datadog/connector`, and a `traces` pipeline that exports to both;
  - the `infraattributes` processor, with `cardinality: 2`, in every pipeline;
  - a `prometheus` receiver that scrapes the internal metrics of the OpenTelemetry Collector on port 8888.

  The `otel-agent` container then completes this configuration with the DDOT converter
  ([converter README][ddot-converter]). The converter is a step of the startup of the `otel-agent` container: it reads
  the configuration, and adds the components that Datadog features need, when the configuration doesn't define them
  already. It only changes the pipelines that export to a `datadog` exporter, and names the components it adds with a
  `/dd-autoconfigured` suffix. By default, it adds:
  - the `infraattributes` processor, at the end of the pipelines that don't have one;
  - a `prometheus` receiver for the internal metrics, in its own pipeline, when no pipeline scrapes them. It sets the
    job name to `datadog-agent`, so that the health metrics of the OpenTelemetry Collector get the
    `service:datadog-agent` tag;
  - the `health_check`, `pprof`, `zpages`, and `ddflare` extensions;
  - from Datadog Agent 7.76.0, the `datadog` extension, which reports the OpenTelemetry Collector to
    [Fleet Automation][dd-fleet-automation];
  - from Datadog Agent 7.83.0, the `cumulativetodelta` processor, in the metrics pipelines.

  Keep the converter enabled, which is the default: without it, the bundled DDOT Collector loses the Datadog Agent
  tagger's tags, its health metrics, and its part of the Datadog Agent flare. With the default configuration and the
  converter, the OpenTelemetry Collector rules apply as follows:

  | Rule                                                            | With the bundled DDOT Collector                                                                                                                                                              |
  |-----------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
  | [C-01](#c-01-export-to-datadog-with-the-datadog-exporter)       | Already in the default configuration.                                                                                                                                                        |
  | [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling) | Already met while nothing samples the traces. The SDKs keep all the traces without the Datadog Agent's sampling rates (S-13): to sample, split the `traces` pipeline as C-02 does.                                                              |
  | [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs) | Add `k8s_attributes`, with the three changes above.                                                                                                            |
  | [C-04](#c-04-dont-stamp-the-opentelemetry-collectors-own-identity-on-incoming-telemetry) | Only when you add a `resource_detection` processor.                                                                                                  |
  | [C-06](#c-06-convert-cumulative-metrics-to-delta)               | From Datadog Agent 7.83.0, the converter adds `cumulativetodelta`. Before 7.83.0, add it when the SDKs export cumulative metrics. The converter never adds `delta_to_rate`: add it as C-06 says. |
  | [C-07](#c-07-report-the-opentelemetry-collectors-to-fleet-automation-with-the-datadog-extension) | Nothing to add: from Datadog Agent 7.76.0, the converter adds the `datadog` extension, and reuses one that you define. Before 7.76.0, the `ddflare` extension reports to Fleet Automation. |
  | [C-08](#c-08-export-the-opentelemetry-collectors-internal-metrics-through-its-own-pipeline) | Keep the default `prometheus` receiver instead of the OTLP loop of C-08: without a receiver that scrapes the internal metrics, the converter adds one, and the internal metrics reach Datadog twice. |
  | [C-09](#c-09-receive-otlp-over-both-grpc-and-http)              | Already in the default configuration.                                                                                                                                                        |
  | [C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere)   | Apply it when the telemetry needs `k8s.cluster.name`, with the cluster name of the Datadog Agent ([A-06](#a-06-use-the-same-kubernetes-cluster-name-as-the-opentelemetry-collectors)). |
  | [C-11](#c-11-set-the-deployment-environment)                    | Apply it with a `resource` processor when the cluster runs one environment.                                                                                                                  |
  | [C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node) | Possible with `receiver_creator` and `k8s_observer`, which need more RBAC. Only when you need it.                                                     |
  | [C-13](#c-13-keep-the-daemon-opentelemetry-collectors-service-node-local) | Doesn't apply: the local Service of the
  Datadog Agent is already node-local.
  |

- **The APM settings of the Datadog Agent:** the `DD_APM_*` settings of the Datadog Agent configure the Datadog Agent's
  trace agent that receives the traces of the Datadog SDKs on port 8126, for example `DD_APM_IGNORE_RESOURCES`,
  `DD_APM_COMPUTE_STATS_BY_SPAN_KIND`, `DD_APM_PEER_TAGS_AGGREGATION`, and `DD_APM_PEER_TAGS`. The OTLP traces of the
  DDOT SDKs go through the OpenTelemetry Collector pipeline instead: the `datadog` connector computes their RED
  metrics, and the `datadog` exporter sends them. Carry the settings in effect over to these components, here and in
  the DDOT Collector of [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) level 1, so that
  the migrated workloads keep the same RED metrics and the same ignored resources:

  | Datadog Agent setting                | OpenTelemetry Collector setting                                        |
  |--------------------------------------|------------------------------------------------------------------------|
  | `DD_APM_IGNORE_RESOURCES`            | `traces.ignore_resources` of the `datadog` connector and exporter, a list of regular expressions |
  | `DD_APM_COMPUTE_STATS_BY_SPAN_KIND`  | `traces.compute_stats_by_span_kind` of the `datadog` connector          |
  | `DD_APM_PEER_TAGS_AGGREGATION`       | `traces.peer_tags_aggregation` of the `datadog` connector               |
  | `DD_APM_PEER_TAGS`                   | `traces.peer_tags` of the `datadog` connector                           |

  The `datadog` Helm chart also gives the `otel-agent` container the `DD_APM_*` variables of the `agent` container.
  Whether the bundled DDOT Collector applies them to the OTLP traces isn't tested in this repository: set them in its
  configuration.
- **With the [`datadog` Helm chart][dd-helm-chart],** the bundled DDOT Collector differs from the Datadog Operator's:
  - **Endpoint:** the local Service is named after the chart's release, the `datadog.fullname` of the chart, or
    `agents.localService.overrideName`. The chart adds the ports of `datadog.otelCollector.ports`, 4317 and 4318 by
    default, to this Service, with `internalTrafficPolicy: Local`, on Kubernetes 1.22 or later. Port 8126 of the
    Datadog Agent is also on it, even with `datadog.apm.portEnabled: false`.
  - **Image:** the `otel-agent` container uses the `ddot-collector` image, with the tag of `agents.image.tag`, from
    Datadog Agent 7.67.0 (`datadog.otelCollector.useStandaloneImage: true`, the default). The chart rejects a tag with
    the `-full` suffix in this mode.
  - **Configuration:** `datadog.otelCollector.config` replaces the default configuration, as `configData` does. As
    with the Datadog Operator, this configuration and the RBAC and node name workarounds below are only needed until
    OTEL-3474 is done.
  - **RBAC:** the chart creates the ClusterRole of the pods, namespaces, and ReplicaSets itself
    (`datadog.otelCollector.rbac.create: true`, the default) when `datadog.otelCollector.config` has a processor whose
    name starts with `k8sattributes`, the deprecated name of `k8s_attributes`. It doesn't detect the `k8s_attributes`
    name ([helm-charts#3111][helm-charts-3111], fixed by [helm-charts#3112][helm-charts-3112]), nor the processor in
    a ConfigMap of `datadog.otelCollector.configMap`. Until it does, add the rules of the third change above with
    `datadog.otelCollector.rbac.rules`, plus `nodes` if you extract node metadata, as a workaround:

    ```yaml
    datadog:
      otelCollector:
        rbac:
          # Workaround: the chart only creates the RBAC of the k8s_attributes processor for its deprecated name,
          # k8sattributes (https://github.com/DataDog/helm-charts/issues/3111, fixed by
          # https://github.com/DataDog/helm-charts/pull/3112). Remove these rules once the deployed chart includes it.
          rules:
            - apiGroups: [""]
              resources: ["pods", "namespaces"]
              verbs: ["get", "watch", "list"]
            - apiGroups: ["apps"]
              resources: ["replicasets"]
              verbs: ["get", "watch", "list"]
    ```

  - **Node name:** the chart doesn't give the `otel-agent` container the node name either
    ([helm-charts#3118][helm-charts-3118], fixed by [helm-charts#3119][helm-charts-3119]): add `K8S_NODE_NAME` with
    `agents.containers.otelAgent.env`, as in the second change above, with a workaround comment that links the issue
    and the fix. Remove it once the deployed chart version includes the fix.
  - **Pod logs:** this guide keeps the Datadog Agent tailing the pod logs at this level. When the bundled DDOT
    Collector tails them instead, with a `file_log` receiver and `datadog.otelCollector.logs.enabled: true`, the chart
    only mounts the log directories of the node, such as `/var/log/pods`, into the `otel-agent` container when the
    receiver's name starts with `filelog`, the deprecated name of `file_log` ([helm-charts#3114][helm-charts-3114],
    fixed by [helm-charts#3113][helm-charts-3113]). Until the deployed chart includes the fix, mount them with
    `agents.volumes` and `agents.containers.otelAgent.volumeMounts`, with a comment that links the issue and the fix,
    as for the RBAC above.
- **Without `k8s_attributes`: the limits of the `infraattributes` processor.** When you can't add `k8s_attributes`
  to the bundled DDOT Collector, its `infraattributes` processor is the only enrichment
  ([`infraattributes` processor][dd-infraattributes]):
  - It looks up the entity of the telemetry, such as its container or pod, in the Datadog Agent tagger, from
    resource attributes such as `container.id`, `k8s.pod.uid`, or `k8s.namespace.name`. Without any of them, it can't
    enrich the telemetry: check that the SDK sets them.
  - **Association with the pod:** it has no equivalent of the `pod_association` setting of `k8s_attributes`, and never
    uses the IP address of the connection. It only associates the telemetry with Kubernetes objects through the
    resource attributes that the telemetry already has ([`common.go`][dd-infraattributes-source], functions
    `originInfoFromAttributes` and `entityIDsFromAttributes`, Datadog Agent 7.87.0):
    - **Container:** when the telemetry has no `container.id`, it computes one, as the origin detection of the
      Datadog Agent does, from the first of these that the telemetry has:

      | Resource attributes                                | Method                                                                 |
      |----------------------------------------------------|------------------------------------------------------------------------|
      | `process.pid` (integer)                            | The process ID of the container, as the node sees it                   |
      | `datadog.container.cgroup_inode` (integer)         | The cgroup inode of the container                                      |
      | `k8s.pod.uid` and `k8s.container.name`             | The pod and the name of the container. Set `datadog.container.is_init: true` for an init container |

    - **Tagger entities:** it then looks up the tags of each entity that the attributes identify: the container
      (`container.id`), the pod (`k8s.pod.uid`), the Deployment (`k8s.deployment.name` and `k8s.namespace.name`), the
      namespace (`k8s.namespace.name`), the node (`k8s.node.name`), the container image (`oci.manifest.digest`), the
      Amazon ECS task (`aws.ecs.task.arn`), and the process (`process.pid`).

    Compared with the `k8s_attributes` processor:

    | `k8s_attributes`                                                     | `infraattributes`                                                                |
    |----------------------------------------------------------------------|----------------------------------------------------------------------------------|
    | `pod_association` with `connection`, the IP address of the connection | No equivalent: the telemetry needs `k8s.pod.uid` or `container.id`              |
    | `pod_association` with `k8s.pod.uid`, `k8s.pod.ip`, or `container.id` | `container.id`, or `k8s.pod.uid` with `k8s.container.name`. No `k8s.pod.ip`      |
    | Watches the Kubernetes API                                           | Reads the Datadog Agent tagger, which knows the containers of its node           |

    So, for the telemetry of the SDKs, set `k8s.pod.uid` and `k8s.container.name` in `OTEL_RESOURCE_ATTRIBUTES`, with
    the downward API, as the variables of
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) do. `process.pid` alone only
    works when the Datadog Agent sees the processes of the node. Send the telemetry to the Datadog Agent of the
    workload's node, as the requirement above says: the tagger of the Datadog Agent normally only knows the
    containers of its node (derived from the source, not tested in this repository). OTEL-3516 tracks enriching the
    OTLP telemetry in the Datadog Agent with the same resource attributes and `pod_association` rules as the
    `presets.kubernetesAttributes` of the OpenTelemetry Kube Stack Helm chart. Once it's done, update this item.
  - It adds the Datadog Kubernetes tags of the entity, such as `kube_namespace` and `pod_name`, at the configured
    `cardinality`. The default, `0`, only adds the low-cardinality tags: set `cardinality: 2`, as the
    [DDOT Collector in the Datadog Agent][dd-ddot-collector-agent] example does, to add the pod and container tags.
  - It maps Unified Service Tagging to `service.name`, `deployment.environment`, and `service.version`, only for the
    attributes that the telemetry doesn't already have: the values of the SDK win. The tagger reads the
    `tags.datadoghq.com/*` labels, the `DD_ENV`, `DD_SERVICE`, and `DD_VERSION` variables, and the
    `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES` variables, but only their literal values in the pod spec: it
    skips the values set with `valueFrom`, such as the downward API variables of S-08 and the `OTEL_RESOURCE_ATTRIBUTES`
    that the OpenTelemetry Operator injects.
  - It doesn't read the `resource.opentelemetry.io/*` annotations. It can't set `service.instance.id`,
    `service.namespace`, or custom resource attributes on the telemetry that the OpenTelemetry Collector collects
    itself, such as pod logs and metrics.

  To follow the [OpenTelemetry Kubernetes conventions][otel-semconv-k8s-attributes] with these limits:
  - **Set the resource attributes in the SDK,** with the environment variables of
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator). They compute the attributes as
    the conventions do, including `service.instance.id`, whatever the destination of the telemetry.
  - **Add the Unified Service Tagging labels to the pod template,** with the same values as the OpenTelemetry
    attributes ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). The
    Datadog Agent reads them, instead of the annotations, for the telemetry it collects about the containers, such as
    logs and metrics:

    | OpenTelemetry resource attribute                                | Set in the SDK with                               | Unified Service Tagging label         | Datadog tag                       |
    |-----------------------------------------------------------------|---------------------------------------------------|---------------------------------------|-----------------------------------|
    | `service.name`                                                  | `OTEL_SERVICE_NAME`                               | `tags.datadoghq.com/service`          | `service`                         |
    | `service.version`                                               | `OTEL_RESOURCE_ATTRIBUTES`                        | `tags.datadoghq.com/version`          | `version`                         |
    | `deployment.environment.name`                                   | `OTEL_RESOURCE_ATTRIBUTES`                        | `tags.datadoghq.com/env`              | `env`                             |
    | `k8s.namespace.name`, `k8s.pod.name`, `k8s.container.name`, ... | `OTEL_RESOURCE_ATTRIBUTES`, with the downward API | None: `infraattributes` adds the tags | `kube_namespace`, `pod_name`, ... |

    In pods that have several containers, use the per-container labels, such as
    `tags.datadoghq.com/<container name>.service`.
  - **Keep the `resource.opentelemetry.io/*` annotations only for the components that read them,** such as the
    OpenTelemetry Operator, which computes the attributes it injects from them.
  - **For custom labels and annotations,** such as a team label, map them to tags in the Datadog Agent configuration
    ([Kubernetes tag extraction][dd-k8s-tags]).
- **With OTLP ingest:** the limits are at least those of the bundled DDOT Collector without `k8s_attributes`:
  - there's no OpenTelemetry Collector pipeline to configure, so you can't add `k8s_attributes`, and the
    OpenTelemetry Collector rules, C-01 to C-17, don't apply;
  - the `infraattributes` processor runs in the OTLP ingest pipelines for traces and metrics from Datadog Agent
    7.71.0, but not for logs;
  - no OpenTelemetry Collector pipeline can set `deployment.environment.name`. The Datadog Agent applies its default
    `env` to the traces that arrive without one. When the workloads need another value, set it in the SDKs
    ([C-11](#c-11-set-the-deployment-environment)), with the value of the `tags.datadoghq.com/env` label.
- **Datadog Agent features:** OTLP logs need `spec.features.logCollection.enabled`, which
  [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors) disables in the reference
  configuration. Keep it enabled.
- **Conflicts:** the Datadog Agent's log collection tails the logs of the containers, so logs that the SDK also exports
  over OTLP reach Datadog twice ([S-10](#s-10-send-each-log-line-to-datadog-once)). For a workload that exports its
  logs over OTLP, exclude its container from the Datadog Agent's log collection with the
  `ad.datadoghq.com/<container name>.logs_exclude: "true"` pod annotation, from Datadog Agent 7.45, or with
  `DD_CONTAINER_EXCLUDE_LOGS` ([container discovery management][dd-container-discovery]).
- **Verify:** the traces, metrics, and logs of the workload arrive in Datadog with the Kubernetes tags of the pod, and
  each log line appears once. With `k8s_attributes`, also check that the logs of the `otel-agent` container don't
  report RBAC errors, such as `pods is forbidden`.

### S-13: Migrate workloads from the Datadog SDKs

- **Requirement:** when the workloads already run Datadog SDKs, move them to the DDOT SDKs one workload at a
  time, and check what changes for each workload:
  - **Operation names:** in Java, the Datadog APM operation names, for example `servlet.request`, and the service-level RED
    metrics based on them, such as `trace.servlet.request.hits`, stay the same, so the monitors and dashboards based on
    them keep working. The DDOT SDK Java agent exports the Datadog APM operation name in the `operation.name` attribute of
    the OTLP spans, which Datadog uses as the Datadog APM operation name. This also holds with `DD_TRACE_OTEL_SEMANTICS_ENABLED=true`
    of [S-01](#s-01-enable-the-ddot-sdks), which only changes the Datadog APM resources and the HTTP tags (see below):
    observed with `dd-java-agent` 1.69.1, through the DDOT Collector 7.86.0, on Kubernetes and in Docker Compose
    (2026-12-14), with `servlet.request`, `spring.handler`, `netty.request`, `okhttp.request`, `aws.http`,
    `postgresql.query`, and `amqp.command` ([retail store dry run snapshot][retail-store-compose-apm]). In Python and Node.js, some HTTP spans take Datadog APM operation
    names derived from the OpenTelemetry semantic conventions instead, and so do their RED metrics. For example, with `ddtrace` 4.17.2 and `dd-trace` 6.23.0:
    - Python: the `flask.request` spans become `http.server.request`, and `trace.flask.request.hits` becomes
      `trace.http.server.request.hits`. The PostgreSQL spans of `psycopg`, `postgres.query` with the Datadog SDK,
      become `postgresql.query`, the Datadog APM operation name that the DDOT SDK Java agent already uses, observed with `ddtrace`
      4.17.2;
    - Node.js: part of the `web.request` and `http.request` spans become `http.server.request`,
      `http.client.request`, and `client.request`. The Redis spans, `redis.command` with the `redis` span type with the
      Datadog SDK, also become `client.request`, with the `http` span type and the command as Datadog APM resource, such as
      `GET`, observed with `dd-trace` 6.21.0. The MongoDB spans keep `mongodb.query` and the `mongodb` span type.
      In a Next.js application, each request has two server spans, from the `http` and `next` integrations:
      `web.request` and `next.request` with the Datadog SDK. Both become `http.server.request`, so
      `trace.http.server.request.hits` counts each request twice, where `trace.web.request.hits` and
      `trace.next.request.hits` each counted it once. Observed with `dd-trace` 6.23.0 and Next.js. To count the
      requests, filter the RED metric on the Datadog APM resources of one of the two spans;
    - Python and Node.js: the internal spans of the frameworks, such as the Django middleware spans
      (`django.middleware`), the Flask spans other than `flask.request` (`flask.dispatch_request`,
      `flask.preprocess_request`, `flask.process_response`, ...), the Express middleware spans
      (`express.middleware`), and the GraphQL `parse`, `validate`, and resolver spans, get the `Internal` operation
      name, with their Datadog APM resources unchanged. Observed with `ddtrace` 4.17.2 and `dd-trace` 6.21.0, through the
      DDOT Collector bundled in Datadog Agent 7.86.0, and for Flask through the DDOT Collector 7.86.0 deployed as a
      DaemonSet;
    - .NET: the spans of the process integration, `command_execution` with the Datadog SDK, which the tracer creates
      for `Process.Start` with the `internal` span kind, also get the `Internal` Datadog APM operation name, with the command as
      their Datadog APM resource, such as `/bin/bash`. Observed with the .NET tracer 3.59.0, through the same DDOT Collector.
      The ASP.NET Core spans, `aspnet_core.request` with the Datadog SDK, become `http.server.request`, and
      `trace.aspnet_core.request.hits` becomes `trace.http.server.request.hits`;
    - Go: the HTTP server spans of `net/http`, `http.request` with the Datadog SDK, become `http.server.request`, and
      `trace.http.request.hits` becomes `trace.http.server.request.hits`, observed with `dd-trace-go` v2.12.0, through
      the same DDOT Collector.

    In an application with services in several languages, the HTTP server spans of the same application then have
    different Datadog APM operation names, and their RED metrics too: for example, `trace.servlet.request.hits` and
    `trace.netty.request.hits` for the Java services, and `trace.http.server.request.hits` for the Go, Node.js, Python,
    and .NET services. A dashboard or a monitor that covers all the services needs the metrics of each Datadog APM operation name,
    or the service page of each service. Observed with the retail store sample application on Kubernetes and in Docker
    Compose (2026-12-14), with `dd-java-agent` 1.69.1, `dd-trace` 6.23.0, and the upstream OpenTelemetry SDK for Go
    ([retail store dry run snapshot][retail-store-compose-apm], which lists the Datadog APM operation names and the RED metrics
    of each service, and compares them with the Kubernetes dry runs). When you update the `dd-java-agent` version,
    check the Datadog APM operation names of a Java service, and update this item.

    In Java, with `dd-java-agent` 1.69.1 and `DD_TRACE_OTEL_SEMANTICS_ENABLED=true`, the `spring.handler` spans have
    the `server` span kind, under the `servlet.request` server span: each request of a Spring MVC application has two
    server spans, and `trace.spring.handler.hits` equals `trace.servlet.request.hits`. Count the requests with
    `trace.servlet.request.hits`. The Java spans also have no `otel.library.name` attribute: group them by
    `component` to tell the integrations apart. Observed with the AWS retail store sample application in Docker
    Compose (2026-12-16). When you update the `dd-java-agent` version, check the span kind of `spring.handler`.
    APMAPI-3077 (2026-12-17, open) tracks the `spring.handler` span kind and the missing `otel.library.name`.

    In Node.js, the DDOT SDK adds `net` and `dns` child spans, with the `client` span kind and the `client.request`
    Datadog APM operation name, under each `fetch` span, `http.client.request`: they aren't duplicates. An `http` span
    with a `fetch` child for each outgoing call, as in Next.js, is Node.js's `fetch` calling `http`, and the Datadog SDK
    creates it too. Observed in the Kubernetes dry runs of the `dd-apm` skills on Storedog (2026-12), with Next.js
    ([cyrille-leclerc/storedog#2][storedog-k8s-dry-run-2]). When you update the DDOT SDK for Node.js, check these
    child spans again.

    These RED metric names assume a `datadog` connector without `span_name_as_resource_name`
    ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)).

    OTEL-3496 tracks these changes, their impacts, and the options
    to keep the Datadog APM operation names. Until then, before switching a workload in another language than Java, list
    the monitors, SLOs, and dashboards that use its RED metrics or filter on `operation_name`, and update them with
    the Datadog APM resources below. The service name must also
    stay the same: take `service.name` from the existing `DD_SERVICE` or `tags.datadoghq.com/service` value, or from
    the service name in effect today
    ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)). Otherwise, the
    migrated workload appears as a new APM service.
  - **Datadog APM resources and HTTP tags:** with the OpenTelemetry semantic conventions of
    [S-01](#s-01-enable-the-ddot-sdks), `DD_TRACE_OTEL_SEMANTICS_ENABLED=true`, some
    Datadog APM resources and the HTTP tags change:

    The Datadog APM operation name and the Datadog APM resource come from different compatibility paths. The DDOT SDK
    preserves the Datadog APM operation name in the `operation.name` OTLP attribute. The Datadog APM resource follows the OpenTelemetry HTTP semantic
    conventions. Server spans can use the framework route template, but HTTP client spans normally have no route
    template and therefore fall back to the method unless a path mapping is configured. This avoids using raw,
    high-cardinality, or sensitive URL paths. The change happens in the SDK before export, not in the OpenTelemetry
    Collector.

    | Span                                             | Datadog APM resource with the Datadog SDK | Datadog APM resource with the DDOT SDK |
    |--------------------------------------------------|--------------------------------------------------------|------------------------------------------------------------------|
    | HTTP server, with a route of the framework       | `GET /users/{id}`                                      | `GET /users/{id}`, unchanged                                     |
    | HTTP server, without a route                     | From the URL, for example `GET /users/?`, or `404`     | The method only, for example `GET`                               |
    | HTTP client                                      | From the URL, for example `GET /users/?`               | The method only, for example `GET`, unless a path mapping matches |
    | Non-standard HTTP method                         | The method                                             | `_OTHER`, with the method in `http.request.method_original`      |

    The HTTP tags follow the OpenTelemetry semantic conventions, for example for the URL and the method, and the
    spans with an error status get `error.type`. Before the switch, list the monitors, SLOs, and dashboards of the
    service that filter on `resource_name` or on the HTTP tags, then, for each of them:
    - **update it** to the new Datadog APM resources and tags;
    - **or, for the HTTP client spans, keep a path in the Datadog APM resource** with
      `DD_TRACE_HTTP_CLIENT_PATH_RESOURCE_NAME_MAPPING`, which maps the request paths to Datadog APM resources, for example
      `/users/*:/users/?` gives `GET /users/?`
      ([Java tracer configuration][dd-java-config]).

    Until these are ready, keep the workload on the Datadog SDK.

    In a Next.js application, only the server spans of the `http` integration keep the route, such as
    `GET /[...pages]`. The Datadog APM resource of the `next` server spans becomes the method only, such as `GET`.
    Observed with `dd-trace` 6.23.0 and Next.js 12.3.7 (2026-12-23, [Storedog dry run][storedog-dry-run-7], finding
    F14).
  - **Custom instrumentation:** list the code that creates or changes spans without the OpenTelemetry API, for example
    the Datadog API, such as `@Trace` and `datadog.trace.api` in Java, the OpenTracing API through `dd-trace-ot` or
    `GlobalTracer`, `Datadog::Tracing` in Ruby, and patches of the internals of the SDK, such as a replacement of the
    `finish` method of the spans of `dd-trace` in Node.js to rewrite their tags. These spans and tags go through the
    DDOT SDK too. In Java, with `dd-java-agent` 1.69.1, the spans of the OpenTracing API, such as
    `GlobalTracer.get().buildSpan(...)`, and of `@Trace` are exported over OTLP with their Datadog APM operation names and
    Datadog APM resources, and in the same trace as the instrumented spans. A service set on a span with
    `setTag(DDTags.SERVICE_NAME, ...)` stays the service of that span, with the workload's service as its
    `base_service`, as with the Datadog SDK. In Node.js, with `dd-trace` 6.21.0, a replacement of the `finish` method
    of `dd-trace/packages/dd-trace/src/opentracing/span.js` still runs with the DDOT SDK, and still finds the
    Datadog tag names that it reads, such as `out.host`, `db.name`, and `db.instance`: the tags that it sets, such as
    `peer.service` and `network.destination.name`, reach Datadog. Such a patch depends on the internals of one SDK
    version: check it again after each upgrade. The other languages aren't tested in this repository: on the canary
    workload, check that these spans arrive, with the tags that the code sets, such as `peer.service`.
  - **Runtime metrics:** their names change to the OpenTelemetry names, for example `jvm.memory.used` for the JVM.
    Datadog maps them for the service page and the default runtime dashboards
    ([OpenTelemetry runtime metrics][dd-otel-runtime-metrics]). Check the custom monitors and dashboards that use the
    Datadog names ([S-07](#s-07-enable-runtime-metrics-where-supported)).
  - **Custom DogStatsD metrics:** converting the application's DogStatsD calls to OpenTelemetry API calls is a
    separate change from adopting DDOT SDKs. Before reusing a metric name, compare its
    [Datadog metric type][dd-metric-types] with the [OTLP metric mapping][dd-otlp-metric-types]: DogStatsD counters
    are stored as `RATE`, while OTLP monotonic sums map to `COUNT`. Existing queries can then report different
    counts even when the OpenTelemetry Collector receives the expected delta.
    Check the metric metadata and the existing queries with a known number of increments. If they aren't compatible,
    keep the application's DogStatsD sender until its migration is ready, or use a separate OTLP metric name and
    update the queries. Preserve the existing metric metadata while native workloads and their consumers rely on it.
  - **Trace sampling and ingestion:** the sampling rates of the Datadog Agent, which target about 10 traces per
    second per Datadog Agent, no longer apply. The Datadog Agent returns them in its responses to the traces that the
    Datadog SDKs send to port 8126, and the DDOT SDKs don't send traces there. Remote Configuration doesn't carry
    these rates: it carries the sample rates and sampling rules set in Datadog, which still apply with the DDOT SDKs.
    Without `DD_TRACE_SAMPLE_RATE`, sampling rules, or Remote Configuration sampling, the DDOT SDK Java agent keeps all
    the traces, as the OpenTelemetry `parentbased_always_on` sampler does, and the ingested spans of a busy service
    can grow a lot (OTEL-3477). With sampling rules, it also keeps the traces that no rule matches.
    `dd-trace-go` v2.12.0 does the same: without sampling settings, its startup configuration line reports
    `"OTEL_TRACES_SAMPLER":"parentbased_always_on"`. Per their source, `ddtrace` 4.17.2, `dd-trace` 6.21.0, and the
    .NET tracer 3.59.0 do the same: they only get the rates of the Datadog Agent from its responses on port 8126, so
    without them or a user rule, their samplers keep every trace. In `ddtrace`, `DD_TRACE_RATE_LIMIT` only applies
    when a rule matches.
    `DD_SPAN_SAMPLING_RULES` only keeps spans of the traces that the SDK drops, so it has no effect until trace
    sampling is set in the SDK. For example, Shopist's `coupon-django` sets `DD_SPAN_SAMPLING_RULES` and no trace
    sampling, so with the DDOT SDK it keeps every trace. Once traces are dropped, it depends on the SDK:
    - The DDOT SDK Java agent exports the sampled traces and the spans that the rules keep. `ddtrace` 4.17.2 and
      the .NET tracer 3.59.0 also discard rejected traces before OTLP export, retaining the spans kept by span
      sampling rules. This applies with client-side RED metrics disabled too.
      APMAPI-2883 tracks the .NET sampling behavior and intended ingestion controls,
      including validation of the resulting RED metrics.
    - `dd-trace` and `dd-trace-go` don't export the dropped traces at all, so the spans that the rules keep never
      leave the SDK. For workloads that rely on `DD_SPAN_SAMPLING_RULES`, configure and verify an OpenTelemetry
      Collector policy that preserves the intended span retention before switching. If no equivalent policy can be
      found, fall back to probabilistic trace sampling in the OpenTelemetry Collector and explain that spans previously
      retained by these rules may now be dropped.

    The rules match the span names of the Datadog SDK, such as `django.view.get`, while Datadog can show the kept
    spans under other Datadog APM operation names, such as `Internal`.
    Before the switch, record the ingested spans of the service, for example with the
    `datadog.estimated_usage.apm.ingested_spans` metric, and compare them after the switch of the canary workload.
    To choose a sampling rate, read the keep rate of each service that starts traces, before the switch: the share
    of **Complete traces ingested** in the **Traffic Breakdown** column of the Ingestion Control page, which "breaks
    down the destination of all traces starting from the service" ([Ingestion Controls][dd-ingestion-controls]).
    Toggle **Root services only** to list these services. Close to 100%, the service doesn't sample today. Lower,
    sample at about that rate. A service that only receives traces follows the sampling decision of the service that
    starts them. When the entry operation of a service only receives requests without a parent trace, such as a
    front end, `datadog.estimated_usage.apm.ingested_traces` divided by `trace.<Datadog APM operation name>.hits`,
    both by `service`, gives the same rate: the first counts the traces kept by head-based sampling, tagged with the
    service that starts them ([Usage Metrics][dd-apm-usage-metrics]), and the second counts all the spans of the
    operation, before sampling ([Trace metrics][dd-trace-metrics]). Don't use this ratio when the entry operation
    also receives propagated requests: they count in the denominator only, and the ratio understates the keep rate.
    The DDOT SDKs can also create more spans per request ([Install or reuse one SDK](#2-install-or-reuse-one-sdk)).
    Then sample in one of two places:
    - **In the OpenTelemetry Collector, after the `datadog` connector,** in the `traces/sampling` pipeline of
      [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling). The connector sees all
      the traces, so the APM RED metrics stay exact. This is the default recommendation, as for the workloads that
      the OpenTelemetry Operator instruments ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)).
      For example, a `probabilistic_sampler` processor that keeps 10% of the traces, in the values of the
      OpenTelemetry Kube Stack Helm chart. Helm replaces lists, so repeat the `receivers` and `exporters` of the
      pipeline:

      ```yaml
      collectors:
        daemon:
          config:
            processors:
              probabilistic_sampler:
                sampling_percentage: 10
            service:
              pipelines:
                traces/sampling:
                  receivers: [datadog/connector]
                  processors: [probabilistic_sampler]
                  exporters: [datadog/exporter]
      ```

      On the upstream OpenTelemetry Collector Contrib with the `span_metrics` connector and the `otlp_http` exporter
      of C-02, keep the `forward` connector and the `otlp_http` exporter of that pipeline:

      ```yaml
      collectors:
        daemon:
          config:
            processors:
              probabilistic_sampler:
                sampling_percentage: 10
            service:
              pipelines:
                traces/sampling:
                  receivers: [forward]
                  processors: [probabilistic_sampler]
                  exporters: [otlp_http]
      ```

    - **In the SDK,** with the sampling controls supported by the selected SDK version, such as
      `DD_TRACE_SAMPLING_RULES`, `DD_TRACE_SAMPLE_RATE`, or Remote Configuration sampling, and its rate limit.
      Follow the selected SDK's configuration documentation, such as the
      [Python trace sampling settings][dd-python-config]. SDK sampling also reduces the network traffic. The SDK sets
      the sampling probability in the `th` value of the W3C `tracestate` of the exported spans: from `dd-java-agent` 1.67.0, and in `ddtrace` 4.17.2,
      `dd-trace` 6.21.0, `dd-trace-go` v2.12.0, and the .NET tracer 3.59.0. Ordinary rejected traces are discarded
      before OTLP export; span sampling retention differs as described above. The `datadog` connector scales the APM
      RED metrics back up with this probability from Datadog Agent 7.82.0, in the bundled DDOT Collector and the
      DDOT Collector: with earlier versions, the RED metrics only count the sampled traces. Verify the exported
      sampling metadata and RED metrics with a known request count on the canary. The .NET investigation remains
      open in APMAPI-2883.

    **Existing sampling settings:** inventory `DD_TRACE_SAMPLE_RATE`, `DD_TRACE_SAMPLING_RULES`,
    `DD_SPAN_SAMPLING_RULES`, `-Ddd.trace.sampl*`, application code, and Remote Configuration sampling before the
    switch. If sampling stays in the SDK, preserve its intended policy using controls supported by that SDK version,
    and verify the effective behavior on the canary
    ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)). If sampling moves to the OpenTelemetry
    Collector, replace SDK settings that reject traces, including application code and Remote Configuration
    overrides, with settings that export every trace. Verify this before enabling the OpenTelemetry Collector policy
    after the connector: the OpenTelemetry Collector can only retain spans that reach it, and the connector needs
    every trace for exact APM RED metrics. Preserve the intended span retention in that policy, or report the
    retention change from a probabilistic fallback, as described above.
  - **Continuous Profiler:** it keeps working in the DDOT SDKs. The profiles stay in the Datadog profile format, and
    the SDK sends them to the Datadog Agent, through `DD_AGENT_HOST`
    ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)), instead of exporting them over OTLP: the
    OpenTelemetry profiles signal is in alpha ([OTLP export support matrix][dd-otlp-export]). A workload uses the
    profiler when `DD_PROFILING_ENABLED=true` or `-Ddd.profiling.enabled=true` is set or injected today
    ([S-06](#s-06-enable-optional-datadog-features-per-workload)). For these workloads:
    - set `DD_PROFILING_ENABLED=true`, and the other `DD_PROFILING_*` settings in effect today, explicitly in the
      container `env`: the `admission.datadoghq.com/enabled: "false"` label of
      [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) stops their injection;
    - without a Datadog Agent, report the profiler as `blocked`. The DDOT Full-Host Profiler is the alternative: it
      profiles the CPU usage of every process of the node with eBPF, without memory or lock profiling, and this
      guide's `install` script deploys it with `DD_HOST_PROFILER_ENABLED=true` ([Full-Host Profiler][host-profiler]).
  - **Trace and log correlation:** keep `DD_LOGS_INJECTION=true` in the DDOT SDKs, the same way as with the Datadog
    SDKs, so that the log lines carry the trace and span IDs, and check that the logs still link to the traces after
    the migration, whichever log path the workload uses ([S-10](#s-10-send-each-log-line-to-datadog-once)).
    `DD_LOGS_OTEL_ENABLED=true` keeps log injection on from the Node.js and Ruby SDK versions listed in S-10. The
    released versions of the DDOT SDK for Python turn it off: keep `DD_LOGS_OTEL_ENABLED=false` for its tailed workloads.
  - **Infrastructure telemetry,** when the OpenTelemetry Collectors replace the Datadog Agent's collection
    ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) level 1, with
    [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)): the Kubernetes metrics and the pod
    logs then come from the OpenTelemetry Collectors, with OpenTelemetry resource attributes instead of the tags that
    the Datadog Agent sets, such as `kube_namespace` or `source`. Check the monitors, dashboards, and log pipelines that
    filter on the Datadog Agent's tags before disabling its features. Set the `source` tag with the
    `datadog.log.source` resource attribute ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)).
- **Requirement: keep the workloads without a DDOT SDK on the Datadog SDK.** DDOT SDKs exist for Java, .NET,
  Node.js, Python, and Go ([OTLP export support matrix][dd-otlp-export]). The Datadog SDKs for Ruby and PHP support
  some OpenTelemetry APIs ([OpenTelemetry API support][dd-otel-api]), but don't export traces over OTLP, and neither do
  the Datadog modules of web servers and proxies, such as `nginx-datadog`. For these workloads:
  - report them as `skipped`, with the reason, and keep them on the Datadog SDK, sending to the Datadog Agent. Keep
    the Datadog Agent, its APM port, 8126, and its path for them, such as the sockets or `DD_AGENT_HOST`;
  - check their propagation configuration, as the next requirement describes, so that their traces stay connected
    with the migrated workloads;
  - when they start the traces, keep every trace in them, as the next requirement describes.
- **Requirement: keep every trace in the workloads that start the traces and stay on a Datadog SDK.** Otherwise, the
  APM RED metrics of the migrated workloads are too low. The Datadog Agent gives these workloads a sampling rate, and
  their decision travels with the trace. The DDOT SDKs follow it and don't export the dropped traces, so the `datadog`
  connector never counts their requests. A typical case is a proxy with `nginx-datadog` in front of the migrated
  services. The Datadog Agent still counts every request of the workload that starts the traces, so its own RED metrics
  don't show the problem. Set both variables in its environment:

  ```yaml
  - name: DD_TRACE_SAMPLE_RATE
    value: "1"
  # Traces per second, for each instance. Setting a sample rate turns on this limit, 100 by default
  - name: DD_TRACE_RATE_LIMIT
    value: "100000"
  ```

  Measured on 2026-12-23 with `nginx-datadog` in front of Storedog, against the access log of the proxy
  ([Storedog dry run][storedog-dry-run-7]):

  | Settings of the proxy | Traffic | Requests counted for the `ads` service |
  |---|---|---|
  | None: rate of the Datadog Agent, 61.5% | Low | 168 of 254 |
  | `DD_TRACE_SAMPLE_RATE=1` | Low | 89 of 89 |
  | `DD_TRACE_SAMPLE_RATE=1` | Up to 347 requests per second | 2,041 of 4,735 |
  | Both variables | Up to 510 requests per second | 13,894 of 13,894 |

  These settings raise the volume of ingested spans: tell the user, and reduce it in the OpenTelemetry Collector,
  after the connector (C-02). On the canary workload, compare the RED metrics with a request count from another
  source, such as the access log of the proxy, at the peak traffic. Wait two minutes after the time window: the last
  metrics arrive late.
- **Requirement:** every propagation configuration includes the W3C Trace Context (`tracecontext`) and W3C Baggage
  (`baggage`) styles, in the DDOT SDKs and in the Datadog SDKs of the workloads that aren't migrated yet:
  `DD_TRACE_PROPAGATION_STYLE`, `DD_TRACE_PROPAGATION_STYLE_EXTRACT`, `DD_TRACE_PROPAGATION_STYLE_INJECT`,
  `OTEL_PROPAGATORS`, and the `-Ddd.trace.propagation.*` system properties in Java. `tracecontext` keeps the traces
  connected with any OpenTelemetry SDK, and `baggage` carries the OpenTelemetry baggage between services. When these
  settings aren't set, the default list applies, which includes both. The `datadog` style is less useful now: the
  recent versions of all the Datadog SDKs support and enable `tracecontext` and `baggage` by default
  ([trace context propagation][dd-trace-context-propagation]). Keep `datadog` only for the workloads that exchange
  traces with older Datadog SDK versions, or with services configured with the `datadog` style alone that you can't
  change.
- **Requirement:** keep the traces connected between the migrated workloads and the ones that still run Datadog
  SDKs. The W3C Trace Context format, `tracecontext`, connects them: the recent versions of all the
  Datadog SDKs extract and inject the `datadog`, `tracecontext`, and `baggage` propagation styles by default
  ([trace context propagation][dd-trace-context-propagation]), and the migrated workloads keep `tracecontext`:
  - The DDOT SDK Java agent has the same default list. `OTEL_PROPAGATORS` replaces it: with `tracecontext,baggage`,
    which [O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector) sets through the `Instrumentation`'s
    `spec.propagators`, a migrated workload stops sending and reading the Datadog headers, but still sends and reads
    `tracecontext`.
  - `dd-trace-go` v2.12.0 doesn't map `baggage` from `OTEL_PROPAGATORS`: its mapping table only has `tracecontext`,
    `b3`, `b3multi`, `datadog`, and `none` (`propagationMapping` in
    [`otelenvconfigsource.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/internal/config/provider/otelenvconfigsource.go)).
    With `OTEL_PROPAGATORS=tracecontext,baggage`, it logs
    `Invalid configuration: "baggage" is not supported. This propagation style will be ignored.` at startup,
    propagates `tracecontext` only, and drops the baggage, observed in Docker Compose with the AWS retail store sample
    application (2026-12-16). `DD_TRACE_PROPAGATION_STYLE` supports `baggage`
    ([`textmap.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/ddtrace/tracer/textmap.go)), and takes
    precedence over `OTEL_PROPAGATORS`: for the Go workloads, set `DD_TRACE_PROPAGATION_STYLE=tracecontext,baggage`,
    or leave both variables unset so that the default list applies. When the `datadog` style is kept for the
    workloads that don't propagate `tracecontext`, as the last item of this list says, its
    `datadog,tracecontext,baggage` value already covers the Go workloads: don't override it with
    `tracecontext,baggage` in their containers. Workaround: when you update the `dd-trace-go`
    version, check `propagationMapping`; once it maps `baggage`, remove this item and the
    `DD_TRACE_PROPAGATION_STYLE` override.
  - **Check the workloads that still run Datadog SDKs:** the traces stay connected when they use the default
    propagation styles, or any list that includes `tracecontext`. Look for `DD_TRACE_PROPAGATION_STYLE`,
    `DD_TRACE_PROPAGATION_STYLE_EXTRACT`, and `DD_TRACE_PROPAGATION_STYLE_INJECT`, and their `-Ddd.trace.propagation.*`
    system properties in Java, set without `tracecontext` or `baggage`, for example to `datadog`, and add the missing
    styles. Also check the versions of their Datadog SDKs: for example, the Datadog SDK for .NET only injects
    `tracecontext` from version 2.22.0.
  - **Only when some of them don't extract or inject `tracecontext`,** and you can't change them first, keep the
    `datadog` style in the migrated workloads during the migration. The `Instrumentation`'s `spec.propagators` doesn't
    accept `datadog`, so set `DD_TRACE_PROPAGATION_STYLE` in its `spec.env`. It takes precedence over
    `OTEL_PROPAGATORS`, which the Datadog SDKs ignore when a `DD_TRACE_PROPAGATION_STYLE*` variable is set:

    ```yaml
    spec:
      env:
        - name: DD_TRACE_PROPAGATION_STYLE
          value: datadog,tracecontext,baggage
    ```

    Without the OpenTelemetry Operator, don't set `OTEL_PROPAGATORS`, so that the default list applies. Once these
    workloads are migrated or extract `tracecontext`, remove `DD_TRACE_PROPAGATION_STYLE`.
- **Requirement: move the pod logs one workload at a time,** when the `daemon` OpenTelemetry Collector replaces the log
  collection of the Datadog Agent ([C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes) level
  1). At levels 2 and 3, the Datadog Agent keeps tailing the pod logs, and nothing moves. During the migration, keep
  the log collection of the Datadog Agent enabled for the whole cluster, with `spec.features.logCollection.enabled`,
  and move the pod logs of each workload to the `daemon` OpenTelemetry Collector when you migrate it:
  - Add the `ad.datadoghq.com/logs_exclude: "true"` annotation to the pod template of the workload, for example with
    the `openTelemetry.podLogs.enabled` value of a shared Helm chart, so that the Datadog
    Agent stops collecting its logs, from Datadog Agent 7.45 ([container discovery management][dd-container-discovery]).
  - Make the `file_log` receiver of the `daemon` OpenTelemetry Collector tail the logs of the workload. Its default
    `include`, `/var/log/pods/*/*/*.log`, tails every pod: during the migration, limit it to the migrated workloads,
    for example with one pattern per migrated namespace or workload, of the form
    `/var/log/pods/<namespace>_<pod name prefix>*_*/*/*.log`, so that the logs of the other workloads aren't collected
    twice.
  - Disable the log collection of the Datadog Agent
    ([A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors)) only at the end of the migration,
    once the logs of all the workloads come from the `daemon` OpenTelemetry Collector. Then restore the default
    `include` of `file_log`, and remove the `ad.datadoghq.com/logs_exclude` annotations.
- **Fix: roll out one workload at a time.** The DDOT SDK is a configuration of the same binary as the Datadog SDK, so
  switching a workload doesn't need a new container image. Make the one-time image changes of
  [S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image) first, such as the startup script or the
  `dd-java-agent` version, and keep the workloads on the Datadog SDK while they roll out. Then switch a
  workload by adding the variables of [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)
  to its container `env`, for example with the `openTelemetry.apmSdk.enabled` value of a shared Helm chart, or by
  annotating its pods for the
  OpenTelemetry Operator ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)). Keep the Datadog Agent
  and its APM port, 8126, during the migration, for the workloads that still run Datadog SDKs.
- **Rollback:** remove the activation variables of the DDOT SDK
  ([S-01](#s-01-enable-the-ddot-sdks)) and the OTLP endpoint from the container `env`, or
  remove the OpenTelemetry Operator's annotation, then restart the workload: the Datadog SDK sends its telemetry to the
  Datadog Agent again. Also remove the `admission.datadoghq.com/enabled: "false"` label
  ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)), so that the Datadog Cluster
  Agent's Admission Controller injects its `DD_*` variables again, and the `ad.datadoghq.com/logs_exclude` annotation
  and the workload's `file_log` pattern, so that the Datadog Agent collects its logs again. With a shared Helm chart,
  turn `openTelemetry.apmSdk.enabled` and `openTelemetry.podLogs.enabled` off for the workload instead
  ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)).

  With GitOps, for example Argo CD or Flux, set the two values to `false` in the workload's values in Git, and let the
  pipeline deploy them: a rollback then takes one pipeline run. Don't change them directly in the cluster, with
  `helm` or `kubectl`: with self-heal on, Argo CD reverts direct changes to what Git says, and the workload switches
  back to the DDOT SDK.

  When Helm deploys the release directly, set the two values explicitly to `false` in the complete desired values for
  the release. Don't rely on omitting a canary values file: the previous value can remain in the Helm release or be
  reintroduced by another values layer.

  ```shell
  helm upgrade <release> <chart> \
    --reuse-values \
    --set <workload-values-path>.openTelemetry.apmSdk.enabled=false \
    --set <workload-values-path>.openTelemetry.podLogs.enabled=false
  ```

  Use `--reset-values` only when the command also supplies every required release override: resetting the release can
  remove unrelated configuration.

  Check the rendered and running workload:
  - the activation variables of the DDOT SDK and the OTLP endpoint are absent;
  - the `admission.datadoghq.com/enabled: "false"` label is absent;
  - the `ad.datadoghq.com/logs_exclude: "true"` annotation is absent;
  - the Datadog Admission Controller variables and volumes are injected again;
  - the startup configuration reports that OTLP signals are disabled;
  - a marked request reaches the Datadog Agent and remains connected to downstream services.
- **Verify:** for each migrated workload, compare its APM service before and after the migration: the same `service`
  and `env` tags as the values recorded before the switch
  ([S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity)), a `version` tag, the
  same Datadog APM operation names, or the expected OpenTelemetry ones in Python and Node.js, and connected traces with the
  workloads it calls and the ones that call it.

FIXME document the other enrichments that the Datadog Agent adds to the pod logs it collects, and that the logs tailed
by the `daemon` OpenTelemetry Collector don't get, and how to restore them. To restore the `source` tag, which selects
the Datadog log integration pipelines, see `datadog.log.source` in
[C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs).

### S-14: Configure the upstream OpenTelemetry SDKs

- **Target:** the workloads that run an upstream OpenTelemetry SDK. It replaces [S-01](#s-01-enable-the-ddot-sdks),
  [S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent),
  [S-06](#s-06-enable-optional-datadog-features-per-workload), and
  [S-07](#s-07-enable-runtime-metrics-where-supported), and the DDOT SDK documentation of
  [Install or reuse one SDK](#2-install-or-reuse-one-sdk).
- **Requirement:** with the OpenTelemetry Operator, `spec.env` of the `Instrumentation` holds the shared variables of
  `instrumentation.env` in `upstream/values.yaml`, and the endpoint, sampler, and propagators of
  [O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector). The language sections hold the variables of
  one SDK, such as the host detector variables of the `host.name` requirement below:

  ```yaml
  env:
    - name: OTEL_SEMCONV_STABILITY_OPT_IN
      value: "http,database,rpc,messaging"
    - name: OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE
      value: delta
  propagators:
    - tracecontext
    - baggage
  # The host resource detectors of the SDKs, off for containerized workloads: see the host.name requirement below
  dotnet:
    env:
      - name: OTEL_DOTNET_AUTO_HOST_RESOURCE_DETECTOR_ENABLED
        value: "false"
  java:
    env:
      - name: OTEL_JAVA_DISABLED_RESOURCE_PROVIDERS
        value: io.opentelemetry.instrumentation.resources.HostResourceProvider,io.opentelemetry.instrumentation.resources.HostIdResourceProvider
  nodejs:
    env:
      - name: OTEL_NODE_RESOURCE_DETECTORS
        value: container,process,serviceinstance,env
  ```

  `tracecontext,baggage` is the default of the upstream OpenTelemetry SDKs ([SDK environment
  variables][otel-sdk-env-vars]), and a subset of the OpenTelemetry Kube Stack Helm chart's default list, which also
  has `b3`, `b3multi`, `jaeger`, `xray`, and `ottrace` (`instrumentation.propagators` in the chart's `values.yaml`,
  chart 0.29.0). The chart always writes `spec.propagators`, and the OpenTelemetry Operator injects it as
  `OTEL_PROPAGATORS`, so `instrumentation.propagators` in `upstream/values.yaml` replaces the chart's list. Until
  DataDog/opentelemetry-examples#624, `upstream/values.yaml` didn't set it, and a Storedog dry run on 2026-12-21
  found the chart's seven propagators in the injected workloads: check `OTEL_PROPAGATORS` in an injected pod. With the Helm list
  replacement (step 4 of [Instructions for coding agents](#instructions-for-coding-agents)), an overlay's
  `instrumentation.env` replaces the list of `upstream/values.yaml`: repeat its variables in the overlay. The same
  holds for `instrumentation.<language>.env`, such as `instrumentation.nodejs.env`. A dry run on 2026-12-14 set them
  this way, before `upstream/values.yaml` had the host detector variables. Without the OpenTelemetry Operator, put these variables,
  `OTEL_PROPAGATORS=tracecontext,baggage`, the endpoint, and the service identity in the container `env`
  ([S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator)). The sampler needs no variable:
  the default of the SDKs is already `parentbased_always_on`
  ([SDK environment variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/#general-sdk-configuration)).
- **Requirement:** no `DD_*` variable in the configuration of the upstream SDKs. The upstream OpenTelemetry SDKs
  don't read `DD_SERVICE`, `DD_ENV`, `DD_VERSION`, or the other `DD_*` variables
  ([Unified Service Tagging with OpenTelemetry][dd-unified-service-tagging-otel]). Set the service identity with
  `OTEL_SERVICE_NAME` and `OTEL_RESOURCE_ATTRIBUTES`
  ([Move compatible configuration to environment variables](#3-move-compatible-configuration-to-environment-variables)).
- **Install the SDK in the image,** when the OpenTelemetry Operator can't inject it. The Dockerfile lines and the code are in
  [S-18](#s-18-install-the-java-sdks-without-the-opentelemetry-operator) for Java,
  [S-19](#s-19-install-the-nodejs-sdks-without-the-opentelemetry-operator) for Node.js,
  [S-20](#s-20-install-the-python-sdks-without-the-opentelemetry-operator) for Python,
  [S-21](#s-21-install-the-net-sdks-without-the-opentelemetry-operator) for .NET, and
  [S-22](#s-22-install-the-go-sdks-without-the-opentelemetry-operator) for Go. They come from the OpenTelemetry
  zero-code documentation: [upstream OpenTelemetry Java agent](https://opentelemetry.io/docs/zero-code/java/agent/),
  [Node.js](https://opentelemetry.io/docs/zero-code/js/), [Python](https://opentelemetry.io/docs/zero-code/python/),
  [.NET](https://opentelemetry.io/docs/zero-code/dotnet/), [Go](https://opentelemetry.io/docs/zero-code/go/)
  ([O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go)), and
  [PHP](https://opentelemetry.io/docs/zero-code/php/). The OpenTelemetry Operator injects none of the languages that
  have no DDOT SDK: install the SDK in the image for PHP, and add it in the application code for
  [Ruby](https://opentelemetry.io/docs/languages/ruby/) and [Rust](https://opentelemetry.io/docs/languages/rust/),
  which have no zero-code instrumentation in the OpenTelemetry documentation. Pin the version, as for the images of
  [O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource).
- **Signals that each SDK exports by default.** With the images of
  [O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource), the SDKs export
  traces, metrics, and logs over OTLP, including the logs of the usual logging libraries:

  | SDK | Logs exported over OTLP by default | Source |
  |---|---|---|
  | Upstream OpenTelemetry Java agent 2.34.0 | Logback, Log4j 2.11 and later, `java.util.logging`, and JBoss Log Manager | [Java agent configuration](https://opentelemetry.io/docs/languages/java/configuration/), [supported libraries](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.34.0/docs/supported-libraries.md) |
  | OpenTelemetry Spring Boot starter, in the application | Logback only | [Out-of-the-box instrumentation](https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/out-of-the-box-instrumentation/) |
  | Node.js 0.84.1 | pino and bunyan. winston only with `@opentelemetry/winston-transport` | [instrumentation-winston](https://github.com/open-telemetry/opentelemetry-js-contrib/blob/auto-instrumentations-node-v0.84.1/packages/instrumentation-winston/README.md) |
  | Python 0.67b1 | Python's `logging` module: a `LoggingHandler` on the root logger, unless `OTEL_PYTHON_LOG_AUTO_INSTRUMENTATION=false` | [opentelemetry-instrumentation-logging](https://github.com/open-telemetry/opentelemetry-python-contrib/blob/v0.67b1/instrumentation/opentelemetry-instrumentation-logging/src/opentelemetry/instrumentation/logging/__init__.py). The [OpenTelemetry Operator documentation](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/) still says that Python logs are disabled by default |
  | .NET 1.20.0 | `ILogger`, with `Microsoft.Extensions.Logging` 8.0.0 or later, before 12.0.0. Not on .NET Framework | [.NET configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.20.0/docs/config.md) |
  | Go SDK | Only what the application sets up: the Go SDK has no automatic log instrumentation, and the application bridges its logging library, such as `slog`, to the OpenTelemetry Logs API | [Go logs](https://opentelemetry.io/docs/languages/go/instrumentation/#logs) |

  **.NET: an application that calls `ClearProviders()` exports no log.** `builder.Logging.ClearProviders()` also
  removes the log provider that the upstream OpenTelemetry .NET automatic instrumentation adds, and nothing warns
  about it. Observed with 1.21.0 on .NET 10 in two Docker Compose tests on 2027-01-01: with the call, the SDK exported
  traces and metrics and made no request to `/v1/logs`. Without it, the `ILogger` logs reached Datadog with their trace
  IDs.
  When the logs go over OTLP, remove the call, which is a change to the application code, and check that its console
  output stays the same. Or keep it, and tail the standard output. The DDOT SDK for .NET isn't affected. Remove this
  workaround when
  [opentelemetry-dotnet-instrumentation#5890](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/issues/5890)
  is fixed in the version that you use.

- **Requirement: send each log line once** ([S-10](#s-10-send-each-log-line-to-datadog-once)). The `daemon`
  OpenTelemetry Collector of both reference configurations, `values.yaml` and `upstream/values.yaml`, tails the logs of
  every pod, so the log lines of the libraries above reach Datadog twice. Choose a path for each workload:
  - **Tail the standard output:** set `OTEL_LOGS_EXPORTER=none` in the workload's container `env`, or in the
    `Instrumentation` when every workload that uses it tails its logs. Set the `datadog.log.source` annotation of
    [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs), so that the integration pipeline of
    the language parses the tailed lines. To link the log lines to their traces, log
    in JSON, with the trace and span IDs: the upstream OpenTelemetry Java agent adds `trace_id` and `span_id` to the MDC of Logback and
    Log4j 2 ([logger MDC instrumentation](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.34.0/docs/logger-mdc-instrumentation.md)).
    Through the OTLP intake, Datadog parsed these keys in two dry runs, for the upstream OpenTelemetry Java agent and
    for Ruby with `lograge`. Check it for each workload ([known gaps](#known-gaps)).
  - **Export the logs over OTLP:** the log records carry the trace context without parsing
    ([correlate logs and traces][dd-otel-correlate-logs]). Exclude the workload's containers from the `file_log`
    receiver, as in S-10. Keep tailing the containers whose output the SDK doesn't capture, for example a Python
    logger with `propagate=False`, or a Node.js application that logs with `console`.
- **Requirement: in containerized and serverless workloads, the SDKs leave `host.name` unset.** There, the host
  resource detectors of the SDKs set `host.name` to the hostname of the container, the pod, or the serverless
  sandbox, which Datadog would show as a host
  ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)). The OpenTelemetry Collectors set
  the host attributes instead, and the OpenTelemetry Collectors of both reference configurations, `values.yaml` and
  `upstream/values.yaml`, don't replace an SDK's `host.name`. On non-cloud Kubernetes clusters, the
  `datadog.host.name` of C-03 takes precedence in Datadog. On EKS, GKE, and AKS, C-03 doesn't set it, and the effect
  of the pod name in `host.name` isn't verified yet. Keep the host detectors of workloads that run directly on a host,
  such as a virtual machine: there, `host.name` is the host's name. The DDOT SDKs don't set `host.name` in containers
  ("Hostname" in [Configure the DDOT Collector service](#configure-the-ddot-collector-service)), so these variables
  only apply to the upstream SDKs.

  `upstream/values.yaml` turns the detectors off in the language sections of the `Instrumentation`:
  `instrumentation.dotnet.env`, `instrumentation.java.env`, and `instrumentation.nodejs.env`, generated from
  `values.yaml.tmpl`. The OpenTelemetry Operator injects them with the SDK of that language. The `inject-sdk`
  annotation only injects `spec.env`, not the language sections
  ([O-06](#o-06-instrument-go-applications-at-compile-time)): for a workload that keeps its own SDK with this
  annotation, such as the OpenTelemetry Spring Boot starter, set the variable in the container's `env`. Without the
  OpenTelemetry Operator, for example in Docker Compose or Amazon ECS, also set them in the container's environment:

  | SDK | Setting | Source |
  |---|---|---|
  | Upstream OpenTelemetry Java agent and Spring Boot starter | `OTEL_JAVA_DISABLED_RESOURCE_PROVIDERS=io.opentelemetry.instrumentation.resources.HostResourceProvider,io.opentelemetry.instrumentation.resources.HostIdResourceProvider` | [SDK autoconfigure](https://opentelemetry.io/docs/languages/java/configuration/#properties-resource) |
  | Node.js | `OTEL_NODE_RESOURCE_DETECTORS=container,process,serviceinstance,env`: the default list has every detector, and this one drops `host` and `os`. `env` comes last, so that `OTEL_RESOURCE_ATTRIBUTES` takes precedence. The OpenTelemetry Operator's Node.js image starts `register.cjs` of `auto-instrumentations-node`, which reads this variable ([Dockerfile](https://github.com/open-telemetry/opentelemetry-operator/blob/v0.165.0/autoinstrumentation/nodejs/Dockerfile)) | [auto-instrumentations-node](https://github.com/open-telemetry/opentelemetry-js-contrib/blob/auto-instrumentations-node-v0.84.1/packages/auto-instrumentations-node/README.md) |
  | .NET | `OTEL_DOTNET_AUTO_HOST_RESOURCE_DETECTOR_ENABLED=false`: every resource detector is on by default, including `HOST` | [.NET configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.20.0/docs/config.md) |
  | Python | None: the SDK only runs its `service_instance` and `otel` detectors by default, unless `OTEL_EXPERIMENTAL_RESOURCE_DETECTORS` adds `host` | [`_build_resource_detectors`](https://github.com/open-telemetry/opentelemetry-python/blob/v1.46.0/opentelemetry-sdk/src/opentelemetry/sdk/resources/__init__.py) |
  | Go | In the application code: don't add `resource.WithHost()` or `resource.WithHostID()` to the resource of a containerized workload. With `otelc`, which has no setting to turn its host detector off, set `host.name` in `OTEL_RESOURCE_ATTRIBUTES` ([O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go)) | [Go resources](https://opentelemetry.io/docs/languages/go/resources/) |

  Check the OpenTelemetry resource of a span after the change: it has no `host.name` from the SDK and, on Kubernetes
  through an OpenTelemetry Collector, it has `k8s.node.name`. With `otelc`,
  `host.name` matches the value that you set in `OTEL_RESOURCE_ATTRIBUTES`.
- **Runtime metrics:** Datadog maps the OpenTelemetry runtime metrics to its runtime metrics views by their names:
  don't rename them ([OpenTelemetry runtime metrics][dd-otel-runtime-metrics]). By language:
  - **Java:** the upstream OpenTelemetry Java agent 2.x exports the stable `jvm.*` metrics by default, such as `jvm.memory.used` and
    `jvm.gc.duration`
    ([runtime telemetry](https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/v2.34.0/instrumentation/runtime-telemetry/library/README.md)).
  - **Node.js:** `@opentelemetry/auto-instrumentations-node` includes `@opentelemetry/instrumentation-runtime-node`.
    Datadog requires version 0.9.0 or later.
  - **.NET:** Datadog requires the OpenTelemetry SDK 1.5.0 or later, and recommends
    `OTEL_METRIC_EXPORT_INTERVAL=10000`. On .NET 9 and later, the metrics come from the `System.Runtime` meter.
  - **Python:** add the `opentelemetry-instrumentation-system-metrics` package to the manifest of the application:
    `opentelemetry-bootstrap` doesn't list it. Datadog documents no mapping of its names to the
    Datadog runtime metrics.
  - **Go:** the application starts `go.opentelemetry.io/contrib/instrumentation/runtime` v0.46.0 or later, with a
    `MeterProvider`.
- **Conflicts:** the Datadog features of [S-06](#s-06-enable-optional-datadog-features-per-workload) have no
  equivalent in the upstream SDKs
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component),
  [S-06](#s-06-enable-optional-datadog-features-per-workload)). Report each one that the workload used as `skipped`
  when the user approves its loss. When the user keeps one, choose the DDOT SDK for that workload: keep its DDOT SDK,
  or move it from a Datadog SDK with [S-13](#s-13-migrate-workloads-from-the-datadog-sdks). A workload in a language
  that has no DDOT SDK, such as Ruby or PHP, keeps its Datadog SDK instead, with the Datadog Agent that it needs:
  report its move to the upstream OpenTelemetry SDK as `blocked`. Record the choice in the report
  ([S-15](#s-15-migrate-workloads-from-the-datadog-sdks-or-the-ddot-sdks-to-the-upstream-opentelemetry-sdks)). Never
  add a Datadog SDK or Single Step Instrumentation next to the upstream OpenTelemetry SDK to keep a feature
  ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)).

### S-15: Migrate workloads from the Datadog SDKs or the DDOT SDKs to the upstream OpenTelemetry SDKs

- **Target:** the workloads that move to an upstream OpenTelemetry SDK. It migrates in the opposite direction of
  [S-13](#s-13-migrate-workloads-from-the-datadog-sdks).
- **Requirement: get the user's approval of what the workload loses, before removing anything.** For each workload,
  list the Datadog features it uses, from its effective environment and from Datadog. A workload injected with a
  DDOT SDK image runs a Datadog SDK, whose features the `Instrumentation` resource's `env` enables (Detection of
  [O-01](#o-01-use-the-ddot-sdk-images-in-the-instrumentation-custom-resource)):

  | Feature | Datadog SDK and DDOT SDK setting | Upstream OpenTelemetry SDK |
  |---|---|---|
  | Continuous Profiler | `DD_PROFILING_ENABLED` | No equivalent |
  | App and API Protection | `DD_APPSEC_ENABLED` | No equivalent |
  | Code Security IAST and SCA | `DD_IAST_ENABLED`, `DD_APPSEC_SCA_ENABLED` | No equivalent |
  | Data Streams Monitoring | `DD_DATA_STREAMS_ENABLED` | No equivalent |
  | Database Monitoring correlation | `DD_DBM_PROPAGATION_MODE` | No equivalent |
  | Dynamic Instrumentation and Live Debugger | `DD_DYNAMIC_INSTRUMENTATION_ENABLED` | No equivalent |
  | Remote Configuration, including the sampling rates of the Datadog Agent | Enabled by default with a Datadog Agent | No equivalent. Sample in `traces/sampling` of the OpenTelemetry Collector ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling) with the DDOT Collector, [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling) with an upstream OpenTelemetry Collector) |
  | Sampling rules | `DD_TRACE_SAMPLING_RULES`, `DD_TRACE_SAMPLE_RATE`, `DD_SPAN_SAMPLING_RULES` | `OTEL_TRACES_SAMPLER` and `OTEL_TRACES_SAMPLER_ARG`, or the `tail_sampling` processor of the OpenTelemetry Collector |
  | Runtime metrics | `DD_RUNTIME_METRICS_ENABLED` | OpenTelemetry runtime metrics, with other names ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)) |
  | Trace IDs in the log lines | `DD_LOGS_INJECTION` | The keys of the upstream SDK, such as `trace_id` ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)) |

  The [feature compatibility table][dd-otel-compatibility-upstream] is authoritative. When the user doesn't approve a
  loss, choose the DDOT SDK for that workload instead: keep its DDOT SDK, or move it from a Datadog SDK with
  [S-13](#s-13-migrate-workloads-from-the-datadog-sdks). A workload in a language that has no DDOT SDK, such as Ruby
  or PHP, keeps its Datadog SDK instead, with the Datadog Agent that it needs: report its move to the upstream
  OpenTelemetry SDK as `blocked`. Record the choice in the report.
- **Requirement:** convert the configuration with the
  [environment variable mapping][dd-otel-env]:
  - `DD_SERVICE` to `OTEL_SERVICE_NAME`, and `DD_ENV`, `DD_VERSION`, and `DD_TAGS` to `deployment.environment.name`,
    `service.version`, and other attributes of `OTEL_RESOURCE_ATTRIBUTES`. Convert the tag syntax, and keep the same
    values: otherwise, the workload appears as a new APM service.
  - `DD_TRACE_PROPAGATION_STYLE` to the propagators of
    [S-14](#s-14-configure-the-upstream-opentelemetry-sdks), `tracecontext` and `baggage`: `spec.propagators` of the
    `Instrumentation`, or `OTEL_PROPAGATORS=tracecontext,baggage` without the OpenTelemetry Operator. Drop the
    `datadog` style: the upstream SDKs don't support it, and the workloads that keep a Datadog SDK also propagate
    `tracecontext` (see the requirement on connected traces below).
  - Then remove every `DD_*` variable from the configuration of the migrated workload. Keep the
    `tags.datadoghq.com/*` labels when a Datadog Agent still collects the workload's logs or metrics. The `DD_*`
    variables of [S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity) stay
    only in the workloads that keep a Datadog SDK.
  - `DD_*` variables set in the image, such as `DD_GIT_REPOSITORY_URL` and `DD_GIT_COMMIT_SHA` in the `ENV` of a
    Dockerfile, stay in the container when the manifests remove theirs. Only the Datadog SDK reads them, so they have
    no effect once it's removed. For Source Code Integration, the upstream SDKs read the Git information from the
    `vcs.repository.url.full` and `vcs.ref.head.revision` resource attributes
    ([Embed Git information with OpenTelemetry SDKs][dd-sci-otel]): add them to `OTEL_RESOURCE_ATTRIBUTES` with the
    values of `DD_GIT_REPOSITORY_URL` and `DD_GIT_COMMIT_SHA`, when the build sets them. Report their removal as `blocked` for the owner of the image (step 8 of
    [Instructions for coding agents](#instructions-for-coding-agents)), and keep them out of the verification of
    `DD_*` variables for the workloads on upstream OpenTelemetry SDKs (step 7 of
    [Verify and report](#verify-and-report)).
- **Requirement:** remove the Datadog SDK's activation, and keep one SDK per process
  ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)):
  - **DDOT SDKs injected by the OpenTelemetry Operator:** switch the images of the `Instrumentation`
    ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)), and remove the
    variables of [S-01](#s-01-enable-the-ddot-sdks) and [S-06](#s-06-enable-optional-datadog-features-per-workload),
    and the .NET settings of [O-02](#o-02-configure-the-net-clr-profiler).
  - **Datadog SDKs in the image:** remove `-javaagent:` with `dd-java-agent.jar`, `ddtrace-run`, a `--require` or
    `--import` of `dd-trace`, and the Datadog .NET tracer's `CORECLR_*` variables from the image and its startup
    scripts. A startup script that sets `NODE_OPTIONS`, such as an npm script
    `"start": "NODE_OPTIONS='--require dd-trace/init' next start"` of `package.json`, also replaces the
    `NODE_OPTIONS` that the OpenTelemetry Operator injects with the `--require` of its SDK, and the upstream SDK
    doesn't load. Start the process without that script, and append to the injected value instead of replacing it,
    for example with `command: ["sh", "-c", "NODE_OPTIONS=\"$(NODE_OPTIONS) --require next-logger\" exec next start"]`
    in the container: Kubernetes expands `$(NODE_OPTIONS)` from the container's environment. A tool that expands
    shell variables in the manifests, such as `envsubst`, replaces a `$NODE_OPTIONS` written in shell syntax with an
    empty string. Observed in a dry run on 2026-12-14, with Next.js. When the container also builds the application
    at startup, such as `next build` before `next start`, clear `NODE_OPTIONS` for the build, so that the SDK doesn't
    instrument it: `command: ["sh", "-c", "NODE_OPTIONS= npx next build && NODE_OPTIONS=\"$(NODE_OPTIONS) --require next-logger\" exec npx next start"]`.
    Observed in a Storedog dry run on 2026-12-21. For Go, remove Orchestrion from the build, and `dd-trace-go` from the code
    ([O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go)).
  - **Datadog single step instrumentation:** keep the `admission.datadoghq.com/enabled: "false"` label of
    [O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation), so that the Datadog Cluster Agent doesn't
    inject the Datadog SDK again.
- **Workloads without an upstream SDK that the OpenTelemetry Operator injects,** such as Ruby workloads with the
  `datadog` gem, and nginx with the Datadog module. The OpenTelemetry Operator has no injection for Ruby or PHP. Its
  nginx injection is disabled by default, and supports nginx 1.22.0, 1.23.0, and 1.23.1 only
  ([OpenTelemetry Operator auto-instrumentation](https://opentelemetry.io/docs/platforms/kubernetes/operator/automatic/)).
  Migrate them in the code or the image, which is the recommended option: [OpenTelemetry Ruby](https://opentelemetry.io/docs/languages/ruby/)
  with `opentelemetry-sdk`, `opentelemetry-exporter-otlp`, and `opentelemetry-instrumentation-all` in the
  `Gemfile` and an initializer that calls `OpenTelemetry::SDK.configure { |c| c.use_all }`
  ([Ruby getting started](https://opentelemetry.io/docs/languages/ruby/getting-started/)), or an nginx image with the [nginx OpenTelemetry module](https://nginx.org/en/docs/ngx_otel_module.html)
  in place of the Datadog module. Configure them with the variables of
  [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator), or with the `inject-sdk`
  annotation of the OpenTelemetry Operator, which injects the variables without an SDK. When the change belongs to
  another team, or the user doesn't approve it now, keep the workload on its Datadog SDK for the time of the
  migration, with [S-11](#s-11-align-datadog-unified-service-tagging-with-the-opentelemetry-service-identity), and
  report its migration as `blocked`, with the change needed. The Datadog Agent then stays as a bridge for it
  ([Datadog Agent when no workload needs it](#choose-ddot-or-upstream-opentelemetry-for-each-component)), and the traces stay
  connected through `tracecontext` (see the requirement below).
  - **Ruby on Rails before 7:** check the Rails version in `Gemfile.lock` first. `opentelemetry-instrumentation-all`
    0.85.0 pins `opentelemetry-instrumentation-rails` 0.38.0, whose Rails, ActionPack, and ActiveRecord
    instrumentations need Rails 7 or later ([`MINIMUM_VERSION`][otel-ruby-rails-min]). With an older Rails, they
    don't install, and log `Instrumentation: OpenTelemetry::Instrumentation::Rails failed to install`. Nothing then
    inserts the Rack middleware, so the workload has no server spans, only client spans such as `postgresql.query`.
    Observed in a Storedog dry run on 2026-12-21, with Rails 6.1. Choose with the user:
    - Pin the instrumentation version that supports their Rails, from the
      [version compatibility table][otel-ruby-rails-compat], such as `= 0.34` for Rails 6.1. List the
      instrumentation gems one by one in place of `opentelemetry-instrumentation-all`, which pins its own version of
      `opentelemetry-instrumentation-rails`. Not tested in this guide.
    - Or keep `opentelemetry-instrumentation-all`, and insert the Rack middleware in the initializer, after
      `OpenTelemetry::SDK.configure`
      ([`middleware_args`][otel-ruby-rack-middleware]). The dry run did this. The server spans then have the Datadog
      APM resource `GET`, without route, and the ActiveRecord, ActionView, and ActiveJob spans of the Datadog SDK
      stay lost. Tell the user, and remove the line once the application runs Rails 7 or later:

      ```ruby
      Rails.application.config.middleware.insert_before(
        0, *OpenTelemetry::Instrumentation::Rack::Instrumentation.instance.middleware_args
      )
      ```

  - **nginx with the [nginx OpenTelemetry module][nginx-otel-module]:** the official nginx image has `-otel` tags with
    the module, such as `nginx:1.28.0-otel` ([nginx image][nginx-docker-image]). Load it with
    `load_module modules/ngx_otel_module.so;`. The dry run of 2026-12-21 used it in place of the Datadog module, and
    found:
    - The module exports OTLP/gRPC only. Point `otel_exporter.endpoint` at port 4317 of the `daemon` OpenTelemetry
      Collector, such as `opentelemetry-kube-stack-daemon-collector.opentelemetry-operator-system.svc.cluster.local:4317`,
      in place of the OTLP HTTP endpoint of [O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector).
    - The nginx configuration doesn't read environment variables, such as `OTEL_SERVICE_NAME` or
      `OTEL_RESOURCE_ATTRIBUTES`. Render the `otel_service_name` and `otel_resource_attr` directives at startup, for
      example with the templates of the official image (`/etc/nginx/templates/*.template`, rendered with
      `envsubst`), or with the image's entrypoint script.
    - Set `otel_trace_context propagate;`: the default, `ignore`, neither reads nor writes `traceparent`, and the
      traces through nginx break.
    - Turn off the traces of the `stub_status` location that the `nginx` receiver of
      [C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node) scrapes,
      for example with `otel_trace off;` in that location, or a `map` on `$server_port` for `otel_trace`. Tested on
      2026-12-22 with `nginx:1.28.0-otel`: `otel_trace off;` in the location stopped its spans. Otherwise,
      each scrape becomes a span.

    ```nginx
    load_module modules/ngx_otel_module.so;
    http {
        otel_exporter {
            endpoint opentelemetry-kube-stack-daemon-collector.opentelemetry-operator-system.svc.cluster.local:4317;
        }
        otel_service_name <service name>;
        otel_resource_attr deployment.environment.name <environment>;
        otel_trace on;
        otel_trace_context propagate;
        server {
            location /nginx_status {
                stub_status;
                otel_trace off;
            }
        }
    }
    ```
- **Requirement:** keep the code that uses the OpenTelemetry API. List the code that uses the Datadog API, such as
  `dd-trace-api`, the `@Trace` annotation, or `tracer.trace()` of `ddtrace` and `dd-trace`, and the DogStatsD calls.
  Rewrite it with the OpenTelemetry API. Until then, keep the workload on its SDK, report the move as `blocked`, and
  offer the DDOT SDK for that workload, which runs the Datadog API code ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).
- **Requirement:** keep the traces connected during the migration. The Datadog SDKs extract and inject the `datadog`,
  `tracecontext`, and `baggage` formats by default, and the upstream SDKs `tracecontext` and `baggage` ([trace context
  propagation][dd-otel-trace-context-propagation], [SDK environment variables][otel-sdk-env-vars]). Check that no
  workload that still runs a Datadog SDK limits `DD_TRACE_PROPAGATION_STYLE` to `datadog`. When a workload that keeps a
  Datadog SDK calls a migrated workload, also apply the sampling conflict of
  [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling), or, with the DDOT
  Collector, check the RED metrics as the [known gaps](#known-gaps) say.
- **Check what changes for each workload, and tell the user before switching it:**
  - **Operation names and RED metrics:** the upstream SDKs don't set the Datadog APM operation names, so Datadog derives
    them from the OpenTelemetry semantic conventions. For example, `trace.servlet.request.hits` of a Java service
    becomes `trace.http.server.request.hits`. From a DDOT SDK, the change hits mainly Java: the DDOT SDK Java agent
    keeps the Datadog APM operation names, while the DDOT SDKs for Python and Node.js already use OpenTelemetry names for
    part of their spans ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). List the monitors, SLOs, and
    dashboards that use the workload's RED metrics or filter on `operation_name`, as in S-13.
  - **Datadog APM resources:** the upstream instrumentation of a framework can miss the route that the Datadog integration
    put in the Datadog APM resource. Observed on 2026-12-14 with Next.js and the Node.js image 0.84.1: the resources
    `GET /products` and `GET /api/products` of the Datadog SDK became one resource `GET`, because the HTTP server
    spans had no `http.route`. The upstream OpenTelemetry Java agent and the Python image kept the routes, such as `GET /ads`. Compare the
    resources of each service before and after the switch, and list the monitors and dashboards that filter on
    `resource_name`. For Next.js, see its own [OpenTelemetry support](https://nextjs.org/docs/app/guides/open-telemetry).
  - **Runtime metrics:** the Datadog runtime metrics, such as `jvm.heap_memory`, stop. List the monitors and
    dashboards that use them.
  - **Log correlation:** the log lines carry `trace_id` and `span_id` instead of `dd.trace_id` and `dd.span_id`. Update
    the log pipelines and the queries that use the `dd.*` keys.
- **Fix: roll out one workload at a time,** with a second `Instrumentation`
  ([O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource)).
- **Verify:** for each migrated workload, compare its APM service before and after the migration: the same `service`
  and `env`, a `version`, the expected Datadog APM operation names, connected traces with the workloads it calls and the ones that
  call it, and its logs once, linked to their traces.

### S-16: Send OTLP from the SDKs straight to Datadog

- **Target:** the workloads whose SDK, DDOT or upstream, exports to Datadog's OTLP intake with neither an OpenTelemetry
  Collector nor a Datadog Agent in between. It applies on Kubernetes and outside it. An OpenTelemetry Collector that
  exports to the same intake follows [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter).
- **Recommendation: in production, send through an OpenTelemetry Collector or a Datadog Agent.** They add the host and
  Kubernetes attributes, process the signals, sample in one place, and hold the API key for every workload
  ([OTLP intake][dd-otlp-intake]). Export straight to Datadog when neither can run, such as in a serverless
  environment, for a trial or a first setup, or when the user prefers it. Moving to an OpenTelemetry Collector later
  changes the endpoint and removes the header.
- **Sites without an OTLP intake:** on `ddog-gov.com` and `us2.ddog-gov.com`, this rule can't apply. Send through an
  OpenTelemetry Collector with the Datadog exporter and the Datadog connector
  ([C-01](#c-01-export-to-datadog-with-the-datadog-exporter),
  [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)), or through a Datadog Agent.
- **Serverless and managed platforms:** some have their own endpoint and settings. Check
  [OTLP intake for serverless](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/serverless/) and
  [managed platforms](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/managed_platforms/) first.
- **Requirement:** in the environment of each workload, set the endpoint, the protocol, and one header string:

  ```text
  OTEL_EXPORTER_OTLP_ENDPOINT=https://otlp.<DD_SITE>
  OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
  OTEL_EXPORTER_OTLP_HEADERS=dd-api-key=<API key>,compute_stats=true
  OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
  ```

  - `<DD_SITE>` is the [Datadog site](https://docs.datadoghq.com/getting_started/site/) of the API key:
    `datadoghq.com`, `us3.datadoghq.com`, `us5.datadoghq.com`, `datadoghq.eu`, `ap1.datadoghq.com`,
    `ap2.datadoghq.com`, or `uk1.datadoghq.com`.
  - The SDK appends `/v1/traces`, `/v1/metrics`, and `/v1/logs` to the endpoint.
  - The traces intake accepts `http/protobuf` and `http/json`, and no gRPC ([OTLP traces
    intake][dd-otlp-intake-traces]). Some SDKs default to `grpc` ([S-03](#s-03-use-a-compatible-otlp-transport)).
  - `compute_stats=true` makes the traces intake compute the APM RED metrics, which it doesn't do by default
    ([OTLP traces intake][dd-otlp-intake-traces]). The metrics and logs intakes ignore it, so one header string serves
    the three signals. Use the variables of one signal, such as `OTEL_EXPORTER_OTLP_TRACES_HEADERS`, only when the
    signals go to different destinations.
  - The metrics intake drops cumulative counters and histograms, and still answers with a success
    ([OTLP metrics intake][dd-otlp-intake-metrics], [S-04](#s-04-export-delta-metrics)).
  - Never pass a Datadog application key to a workload: it can read and change the data of the
    organization, and the export doesn't need it.
- **Requirement: compute the RED metrics once.** Set `compute_stats=true` only on this path. Remove the whole header
  when the endpoint becomes an OpenTelemetry Collector or a Datadog Agent, which compute the RED metrics themselves. A
  DDOT SDK also needs `OTEL_TRACES_SPAN_METRICS_ENABLED=false` ([S-01](#s-01-enable-the-ddot-sdks)). Otherwise, the
  requests are counted twice.
- **Requirement: keep the API key out of the files of the repository.** The SDK replaces no variable inside
  `OTEL_EXPORTER_OTLP_HEADERS`, so the deployment must give it the complete string:

  **Kubernetes,** under `spec.template.spec.containers[].env` of the workload. Kubernetes replaces `$(NAME)` with a
  variable that the same list defines earlier. It leaves `${NAME}` as it is, and it replaces nothing in a ConfigMap. The
  variable isn't named `DD_API_KEY`, because the DDOT SDKs read that name:

  ```yaml
  - name: OTLP_DD_API_KEY
    valueFrom:
      secretKeyRef:
        name: datadog-secret
        key: api-key
  - name: OTEL_EXPORTER_OTLP_HEADERS # after OTLP_DD_API_KEY
    value: dd-api-key=$(OTLP_DD_API_KEY),compute_stats=true
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: https://otlp.<DD_SITE>
  ```

  Put these entries in place of the endpoint of
  [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator), and keep its other variables. The
  Secret must be in the namespace of the workload. Check it with `kubectl get secret datadog-secret -n <namespace>`.
  When it's missing, give the user this command, which keeps the key out of the list of processes:

  ```sh
  printf '%s' "$DD_API_KEY" \
    | kubectl create secret generic datadog-secret -n <namespace> --from-file=api-key=/dev/stdin
  ```

  **Docker Compose,** in `compose.yaml`. Docker Compose reads `DD_API_KEY` and `DD_SITE` from the shell, or from the
  `.env` file next to `compose.yaml`, which Git must ignore:

  ```yaml
  services:
    checkout:
      environment:
        OTEL_EXPORTER_OTLP_ENDPOINT: https://otlp.${DD_SITE:-datadoghq.com}
        OTEL_EXPORTER_OTLP_PROTOCOL: http/protobuf
        OTEL_EXPORTER_OTLP_HEADERS: dd-api-key=${DD_API_KEY:-},compute_stats=true
        OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE: delta
  ```

  Don't add `env_file: .env` to the service when that file also holds an application key. Without a key, the application
  starts, and the intake answers 403.

  **systemd,** in the unit of the service. systemd replaces no variable in `Environment=`, so load the header from a
  file that only root reads. The `-` lets the service start when the file is missing:

  ```ini
  [Service]
  Environment=OTEL_EXPORTER_OTLP_ENDPOINT=https://otlp.<DD_SITE>
  Environment=OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
  Environment=OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
  EnvironmentFile=-/etc/<service>/otel-headers.env
  ```

  Give the user the command that writes this file without printing the key:

  ```sh
  sudo install -d -m 0755 /etc/<service>
  printf 'OTEL_EXPORTER_OTLP_HEADERS=dd-api-key=%s,compute_stats=true\n' "$DD_API_KEY" \
    | sudo install -m 0600 /dev/stdin /etc/<service>/otel-headers.env
  ```

  **`docker run`:** write the same line to a file that Git ignores, and pass it with
  `docker run --env-file otel-headers.env <image>`. An `ENV` instruction of a Dockerfile can't hold the header: Docker
  replaces `${DD_API_KEY}` when it builds the image, with an empty value or with a key that stays in the image.

  **Amazon ECS:** store the whole header string in the secret store, and map it with `secrets` in the container
  definition
  ([Amazon ECS secrets](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/specifying-sensitive-data.html)).
- **Host:** nothing adds the host to the telemetry on this path, and Datadog documents no fallback hostname
  ([Known gaps](#known-gaps)).
  - **Kubernetes:** set `k8s.node.name`, from `spec.nodeName`, as
    [S-08](#s-08-configure-the-sdks-of-workloads-without-the-opentelemetry-operator) does ([hostname tagging over
    OTLP][dd-otlp-hostname-tagging]).
  - **Docker and Docker Compose:** the telemetry has no host by default. When Datadog already shows the machine as a
    host, add `host.name=<that name>` to `OTEL_RESOURCE_ATTRIBUTES`. Otherwise leave it out, and report it.
  - **systemd:** add `host.name=%H` to `OTEL_RESOURCE_ATTRIBUTES` in the unit. systemd replaces `%H` with the host name.
  - In containers, turn off the host detectors of the upstream OpenTelemetry SDKs
    ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)).
- **Logs:** on this path, nothing collects the standard output unless a log-collection component of the host or the Kubernetes
  cluster does. Check for one first, and send each line once ([S-10](#s-10-send-each-log-line-to-datadog-once)).
  - **DDOT SDKs:** set `DD_LOGS_OTEL_ENABLED=true`. The DDOT SDKs for Java, Node.js, and Go don't export the logs of the
    logging libraries, so these logs don't reach Datadog on this path. Tell the user before the change.
  - **Upstream OpenTelemetry SDKs:** set `OTEL_LOGS_EXPORTER=otlp`. S-14 lists the logs that each SDK exports.
- **Size of the requests:** the intake answers 413 above 15 MiB for traces, and above 5.1 MiB for metrics and for logs,
  uncompressed ([OTLP intake][dd-otlp-intake]). Lower `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` for traces, or
  `OTEL_BLRP_MAX_EXPORT_BATCH_SIZE` for logs ([SDK environment variables][otel-sdk-env-vars]).
- **Metric tags:** Datadog already maps `service.name`, `deployment.environment.name`, and `service.version` to tags. To
  turn the other resource attributes into tags too, append `dd-otel-metric-config`, with its JSON value URL-encoded, to
  the header string: `,dd-otel-metric-config=%7B%22resource_attributes_as_tags%22%3Atrue%7D`
  ([OTLP metrics intake][dd-otlp-intake-metrics]). It can raise the number of custom metrics sharply: add it only when
  the user asks.
- **Sampling:** no OpenTelemetry Collector can sample after the RED metrics are computed. Lowering the volume in the
  SDK, for example with `DD_TRACE_SAMPLE_RATE` in a DDOT SDK, isn't tested with `compute_stats=true`: compare the RED
  metrics with a known number of requests first.
- **Tested** by 2027-01-01, in Docker and Docker Compose, without a Datadog Agent. The traces, the RED metrics, and the
  metrics reached Datadog:
  - DDOT SDKs: `dd-java-agent` 1.70.0, `dd-trace` 6.31.0 and 6.32.0, `ddtrace` 4.17.3, the .NET tracer 3.60.0, and
    `dd-trace-go` v2.12.0 with Orchestrion v1.15.0. With the DDOT SDKs for Node.js and Go, no logs and no host arrived.
  - Upstream OpenTelemetry SDKs: the upstream OpenTelemetry Java agent, `opentelemetry-distro` 0.67b2 for Python, and
    the .NET automatic instrumentation 1.21.0. For each service, 20 requests gave 20 hits, and its logs arrived once,
    linked to their traces, without a host.
  - On Kubernetes, only the header was checked, on k3s: `$(OTLP_DD_API_KEY)` is replaced when the variable comes earlier
    in the list. The systemd unit isn't tested.
- **Verify:** turn on the export errors first ([S-17](#s-17-see-the-export-errors-of-the-sdks)): a refused export is
  silent in several SDKs. Then find each signal in Datadog ([Verify and report](#verify-and-report)).

### S-17: See the export errors of the SDKs

- **Target:** every workload, with a DDOT SDK or an upstream OpenTelemetry SDK, whatever the destination.
- **Requirement: before you read "no error" as a success, turn on the export errors.** Several SDKs print nothing when
  every export fails. Set the variable of this table for the time of the check, then remove it:

  | SDK | To see the errors | What a refused export (403) prints |
  |---|---|---|
  | DDOT SDK for Java, `dd-java-agent` 1.70.0 | Nothing to set, on the standard error. It prints one warning, then none for 5 minutes, whatever the signal ([`OtlpHttpSender`](https://github.com/DataDog/dd-trace-java/blob/v1.70.0/dd-trace-core/src/main/java/datadog/trace/core/otlp/common/OtlpHttpSender.java)): read the log from the start | `OTLP export to …/v1/traces failed with status 403: Forbidden (Will not log warnings for 5 minutes)` |
  | DDOT SDK for Node.js, `dd-trace` 6.32.0 | `OTEL_LOG_LEVEL=debug`, for failed connections only | Nothing, even with `DD_TRACE_DEBUG=true` ([dd-trace-js#11973](https://github.com/DataDog/dd-trace-js/issues/11973), OTEL-3577) |
  | DDOT SDK for Python, `ddtrace` 4.18.0 | A logging handler in the application, such as `logging.basicConfig()`. Without it, only the trace errors print | `failed to send, dropping 1 traces to intake at …/v1/traces: Error code: 403 Forbidden`, and `Failed to export metrics batch code: 403, reason: Forbidden` |
  | DDOT SDK for .NET 3.61.1 | Read `/var/log/datadog/dotnet/dotnet-tracer-managed-*.log`. The standard output shows nothing | `Failed to submit traces with status code 403 and message: Forbidden`, and `Metrics export failed`. No message named the logs, and the test didn't check that the SDK sent any |
  | DDOT SDK for Go, `dd-trace-go` v2.12.0 | `DD_LOGGING_RATE=0`. Otherwise, it groups the errors, and prints the first one after a minute ([`log.go`](https://github.com/DataDog/dd-trace-go/blob/v2.12.0/internal/log/log.go)) | `OTLP: lost 2 spans: HTTP 403: Forbidden`, and `failed to upload metrics: … 403 Forbidden` |
  | Upstream OpenTelemetry Java agent | Nothing to set. Standard error | `Failed to export 1 spans. Server responded with HTTP status code 403` |
  | Upstream OpenTelemetry SDK for Node.js | `OTEL_LOG_LEVEL=info`. Without it, nothing ([opentelemetry-js#7541](https://github.com/open-telemetry/opentelemetry-js/issues/7541), OTEL-3578) | `OTLPExporterError: Forbidden`, without the code |
  | Upstream OpenTelemetry SDK for Python | A logging handler in the application, such as `logging.basicConfig()` | `Failed to export spans batch code: 403, reason: Forbidden` |
  | Upstream OpenTelemetry .NET automatic instrumentation 1.21.0 | `OTEL_DOTNET_AUTO_LOGGER=console`, or read `/var/log/opentelemetry/dotnet/otel-dotnet-auto-*-Managed-*.log` ([configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.21.0/docs/config.md)). The standard output shows nothing by default | `HTTP request to …/v1/traces failed. Response: Forbidden.`, for each signal. A success prints `Export succeeded for …/v1/traces` |
  | Upstream OpenTelemetry SDK for Go, started in code | Nothing to set. Standard error | `traces export: failed to send to …: 403 Forbidden` |
  | Go compiled with `otelc` v1.3.0 | `OTEL_LOG_LEVEL=error` ([O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go)) | `OpenTelemetry SDK error` |

  The messages were observed on 2027-01-01 against a local receiver that answers 403. Once the issues of a row are
  closed in the version that you use, check that row again and update it.

  On Kubernetes, in the manifest of the workload, under `spec.template.spec.containers[].env`, for example for Go with
  the DDOT SDK:

  ```yaml
  - name: DD_LOGGING_RATE
    value: "0"
  ```

  In Docker Compose, in a temporary `compose.override.yaml`:

  ```yaml
  services:
    pricing:
      environment:
        DD_LOGGING_RATE: "0"
  ```
- **Requirement: wait 40 seconds after the test requests.** The SDKs retry a failed connection for about 30 seconds
  before they report it. Then search the logs of the container, for example:

  ```sh
  docker compose logs <service> \
    | grep -iE 'export|otlp|v1/(traces|metrics|logs)' \
    | grep -iE 'fail|error|forbidden|refused|time(d )?out'
  ```

- **Read the error:**

  | Symptom | Cause | Fix |
  |---|---|---|
  | 403 or `Forbidden`, on every signal | The API key and the endpoint belong to different Datadog sites, or the key is empty, or the header holds the name of the variable instead of the key | Match the site and the key, and check how the header is built ([S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog)) |
  | 413 | The request is larger than the intake accepts | Smaller batches ([S-16](#s-16-send-otlp-from-the-sdks-straight-to-datadog)) |
  | No error, and counters and histograms are missing in Datadog | Cumulative temporality: the intake answers with a success, then drops them | [S-04](#s-04-export-delta-metrics) |
  | `gRPC status code 13`, an HTTP/2 error, or a connection reset | gRPC sent to an HTTP endpoint | [S-03](#s-03-use-a-compatible-otlp-transport) |
  | Connection refused to an OpenTelemetry Collector or a Datadog Agent | The OTLP receiver is off, or listens on an address that the workload can't reach | [C-09](#c-09-receive-otlp-over-both-grpc-and-http), [S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors) |
  | Connection refused to `localhost:8126`, with a DDOT SDK | No Datadog Agent: this isn't an OTLP export error | None ([S-02](#s-02-point-optional-datadog-features-at-the-datadog-agent)) |

- **No error isn't yet a proof:**
  - A signal that the SDK never sends gives no error either. Look for a proof of each signal, such as one
    `Export succeeded for` line for each of `traces`, `metrics`, and `logs` with the upstream OpenTelemetry .NET automatic
    instrumentation, the `debug` exporter of an OpenTelemetry Collector, or the data in Datadog ([Verify and
    report](#verify-and-report)).
  - With the DDOT SDK for Node.js, the output can't show a refused export: check what the OpenTelemetry Collector
    receives, or Datadog. When neither is possible, report the export as `untested`.
  - When an SDK for Python also exports its logs, it exports its own error messages too, so the errors continue while
    the endpoint fails.

### S-18: Install the Java SDKs without the OpenTelemetry Operator

- **Target:** the Java workloads that the OpenTelemetry Operator doesn't instrument, in any environment. Install one
  SDK per process, DDOT or upstream, as the user chose
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
- **DDOT SDK for Java:** download `dd-java-agent`, with a fixed version, in the last stage of the Dockerfile, after the
  build steps. Every JVM that starts after this `ENV` loads it, Maven and Gradle included:

  ```dockerfile
  ARG DD_JAVA_AGENT_VERSION=1.70.0
  ADD --chmod=755 https://repo1.maven.org/maven2/com/datadoghq/dd-java-agent/${DD_JAVA_AGENT_VERSION}/dd-java-agent-${DD_JAVA_AGENT_VERSION}.jar /otel/javaagent.jar
  ENV JAVA_TOOL_OPTIONS="-javaagent:/otel/javaagent.jar"
  ```

  Then set the variables of [S-01](#s-01-enable-the-ddot-sdks). When the image already contains `dd-java-agent`, apply
  [S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image) instead.
- **Upstream OpenTelemetry Java agent:** the same lines, with another file. It needs Java 8 or later:

  ```dockerfile
  ARG OTEL_JAVAAGENT_VERSION=2.34.0
  ADD --chmod=755 https://repo1.maven.org/maven2/io/opentelemetry/javaagent/opentelemetry-javaagent/${OTEL_JAVAAGENT_VERSION}/opentelemetry-javaagent-${OTEL_JAVAAGENT_VERSION}.jar /otel/javaagent.jar
  ENV JAVA_TOOL_OPTIONS="-javaagent:/otel/javaagent.jar"
  ```

  Then set the variables of [S-14](#s-14-configure-the-upstream-opentelemetry-sdks). Source:
  [upstream OpenTelemetry Java agent](https://opentelemetry.io/docs/zero-code/java/agent/).
- **Requirement: keep `--chmod=755`.** `ADD` gives a downloaded file the mode `600`, so only root reads it. In an image
  that runs as another user, the JVM then stops at startup with `Error opening zip file or JAR manifest missing`. With
  `--chmod=644`, it stops too, because `ADD` also gives this mode to the `/otel` folder that it creates. Observed on
  2027-01-02 with Docker 29.9.2.
- **Without a Dockerfile,** download the same file to the host, and set `JAVA_TOOL_OPTIONS` in the environment of the
  service, such as its systemd unit.
- **Conflicts:** when `JAVA_TOOL_OPTIONS` already has a value, append to it. Remove any expansion of
  `${JAVA_TOOL_OPTIONS}` on the `java` command line, which loads the Java agent twice
  ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)).
- **Conflicts:** an application with the OpenTelemetry Spring Boot starter, or that builds its SDK in code, already has
  an upstream SDK. Keep it, and configure it with [S-14](#s-14-configure-the-upstream-opentelemetry-sdks). Before you
  load `dd-java-agent`, disable that SDK ([S-09](#s-09-configure-a-java-agent-bundled-in-the-container-image)).
- **Verify:** the log of the container has one `Picked up JAVA_TOOL_OPTIONS:` line, with one `-javaagent`. Tested on
  2027-01-02 with Java 21, as a user other than root: traces and `jvm.*` metrics reached a local OTLP receiver from
  both SDKs, and the `java.util.logging` logs from the upstream one.

### S-19: Install the Node.js SDKs without the OpenTelemetry Operator

- **Target:** the Node.js workloads that the OpenTelemetry Operator doesn't instrument, in any environment. Install one
  SDK per process, DDOT or upstream, as the user chose
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
- **Requirement: check the version of Node.js first,** in `engines.node`, `.nvmrc`, or the `FROM node:` line.
  `dd-trace` 6.32.0 needs Node.js 22 or later, and `@opentelemetry/auto-instrumentations-node` 0.85.0 needs 22.15.0 or
  later. For an older Node.js, [Install or reuse one SDK](#2-install-or-reuse-one-sdk) gives the release line of
  `dd-trace`. For the upstream SDK, take the newest version whose `engines.node` accepts it:
  `npm view @opentelemetry/auto-instrumentations-node@<version> engines.node`.
- **DDOT SDK for Node.js:** add the package with the package manager of the application, with a fixed version:

  ```sh
  npm install --save-exact dd-trace@6.32.0
  ```

  Load it before the code of the application, with `NODE_OPTIONS`, in the last stage of the Dockerfile:

  ```dockerfile
  # CommonJS
  ENV NODE_OPTIONS="--require dd-trace/init"
  ```

  ```dockerfile
  # ECMAScript modules: "type": "module", .mjs files, or TypeScript compiled to ECMAScript modules
  ENV NODE_OPTIONS="--import dd-trace/initialize.mjs"
  ```

  Then set the variables of [S-01](#s-01-enable-the-ddot-sdks), and register the `TracerProvider` as S-01 describes
  when the application creates spans with the OpenTelemetry API: otherwise, these spans are lost. Source:
  [Node.js tracing setup](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/nodejs/).
- **Upstream OpenTelemetry SDK for Node.js:** add both packages, from the same release. The second one is for
  ECMAScript modules:

  ```sh
  npm install --save-exact @opentelemetry/auto-instrumentations-node@0.85.0 @opentelemetry/instrumentation@0.303.0
  ```

  ```dockerfile
  # CommonJS
  ENV NODE_OPTIONS="--require @opentelemetry/auto-instrumentations-node/register"
  ```

  ```dockerfile
  # ECMAScript modules
  ENV NODE_OPTIONS="--experimental-loader=@opentelemetry/instrumentation/hook.mjs --require @opentelemetry/auto-instrumentations-node/register"
  ```

  With ECMAScript modules, keep the loader, although Node.js prints an `ExperimentalWarning` for it
  ([ESM support](https://github.com/open-telemetry/opentelemetry-js/blob/main/doc/esm-support.md)). Observed on
  2027-01-02 with Express and pino: without it, the `pino` logs weren't exported, and the server spans had no route.
  Then set the variables of [S-14](#s-14-configure-the-upstream-opentelemetry-sdks).
- **Requirement:** in the Dockerfile, put `ENV NODE_OPTIONS` after `npm ci` and the build steps: before them, `npm`
  itself tries to load a package that isn't installed yet. The process must start in the folder that holds
  `node_modules`, from `WORKDIR` or the systemd `WorkingDirectory=`. Otherwise it stops with
  `Cannot find module 'dd-trace/init'`, or the upstream equivalent.
- **Requirement:** set the `OTEL_*` and `DD_*` variables in the deployment. A `.env` file that the application loads
  with `dotenv` arrives after the SDK starts.
- **Next.js** loads its instrumentation from `register()` in `instrumentation.ts`: follow its
  [OpenTelemetry guide](https://nextjs.org/docs/app/guides/open-telemetry) for the upstream SDK. Pass no exporter,
  endpoint, or OpenTelemetry resource in the code, because each one takes precedence over its variable.
- **Conflicts:** when `NODE_OPTIONS` already has a value, append to it, and keep one SDK in it.
- **Logs:** the DDOT SDK exports no logs of pino, winston, or bunyan
  ([S-10](#s-10-send-each-log-line-to-datadog-once)). The upstream SDK exports the ones that S-14 lists. Neither
  exports the output of `console`.
- **Verify:** tested on 2027-01-02 with Node.js 24, Express, and pino, with CommonJS and ECMAScript modules: traces and
  runtime metrics reached a local OTLP receiver from both SDKs, and the logs from the upstream one.

### S-20: Install the Python SDKs without the OpenTelemetry Operator

- **Target:** the Python workloads that the OpenTelemetry Operator doesn't instrument, in any environment. Install one
  SDK per process, DDOT or upstream, as the user chose
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
- **DDOT SDK for Python:** in the manifest that the build installs from, such as `requirements.txt`.
  [S-01](#s-01-enable-the-ddot-sdks) explains the `opentelemetry-*` lines, and when to remove them:

  ```text
  ddtrace[opentelemetry]==4.18.0
  opentelemetry-api<1.46
  opentelemetry-sdk<1.46
  opentelemetry-exporter-otlp<1.46
  ```

  Load it at the top of the module that the start command loads first, before any other import. The start command stays
  the same:

  ```python
  import ddtrace.auto
  import opentelemetry.metrics  # starts the OpenTelemetry logs and metrics of ddtrace (S-01)
  ```

  When the service already starts with `ddtrace-run`, keep this command and leave out `import ddtrace.auto`: both load
  the same SDK. Then set the variables of [S-01](#s-01-enable-the-ddot-sdks).
- **Upstream OpenTelemetry SDK for Python:** for example, for an application that uses Flask and Requests:

  ```text
  opentelemetry-distro==0.67b2
  opentelemetry-exporter-otlp-proto-http==1.46.2
  opentelemetry-instrumentation-flask==0.67b2
  opentelemetry-instrumentation-requests==0.67b2
  # Logs of the logging module
  opentelemetry-instrumentation-logging==0.67b2
  # Runtime metrics
  opentelemetry-instrumentation-system-metrics==0.67b2
  ```

  Each `0.x` release goes with one `1.x` release, such as 0.67b2 with 1.46.2: take them from the same one. To find the
  instrumentation packages, run `opentelemetry-bootstrap -a requirements` where the dependencies of the application are
  installed. Add the ones of the libraries that the application itself uses. Leave out `-a install`, which installs
  packages without recording them. Source:
  [Python zero-code instrumentation](https://opentelemetry.io/docs/zero-code/python/).

  At the top of the first module, before any other import:

  ```python
  from opentelemetry.instrumentation.auto_instrumentation import initialize

  initialize()  # starts the SDK from the OTEL_* variables, and instruments the installed libraries
  ```

  Or change the start command to `opentelemetry-instrument <command>`, without these lines. Then set the variables of
  [S-14](#s-14-configure-the-upstream-opentelemetry-sdks).
- **Where the first lines go:**

  | Framework | Module |
  |---|---|
  | Django | `manage.py`, and `wsgi.py` or `asgi.py`. With the upstream SDK, after `os.environ.setdefault("DJANGO_SETTINGS_MODULE", …)`, which its instrumentation reads |
  | Flask | The module that creates `Flask(…)`, or that defines `create_app()` |
  | FastAPI | The module that `uvicorn` or `gunicorn` loads |

- **Conflicts: servers that fork after loading the application,** such as `gunicorn --preload`, or uWSGI without
  `lazy-apps`. With the upstream SDK, the threads that export the data don't survive the fork. Call `initialize()` in
  the `post_fork` hook of `gunicorn.conf.py`, or turn on `lazy-apps`
  ([fork process model](https://opentelemetry-python.readthedocs.io/en/latest/examples/fork-process-model/README.html)).
- **Conflicts:** when the application loads a `.env` file that holds `OTEL_*` or `DD_*` variables, load it before the
  SDK, and don't let it replace the variables of the deployment: `load_dotenv(override=False)`.
- **Logs:** only the records at or above the level of the root logger are exported. It's `WARNING` by default: the
  `INFO` logs need the `logging.basicConfig(level=logging.INFO)` of the application, or its equivalent
  ([S-10](#s-10-send-each-log-line-to-datadog-once)).
- **Verify:** tested on 2027-01-02 with Python 3.13, Flask, and gunicorn, with the lines at the top of the module:
  traces, runtime metrics, and logs with their trace IDs reached a local OTLP receiver from both SDKs, and the console
  output stayed.

### S-21: Install the .NET SDKs without the OpenTelemetry Operator

- **Target:** the .NET workloads that the OpenTelemetry Operator doesn't instrument, in any environment. Install one
  SDK per process, DDOT or upstream, as the user chose
  ([Choose DDOT or upstream OpenTelemetry for each component](#choose-ddot-or-upstream-opentelemetry-for-each-component)).
- **DDOT SDK for .NET:** download the .NET tracer in its own stage, with a fixed version, and copy it to the last stage:

  ```dockerfile
  FROM debian:bookworm-slim AS datadog-dotnet
  ARG DD_TRACE_DOTNET_VERSION=3.61.1
  ARG TARGETARCH
  RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
  RUN case "$TARGETARCH" in arm64) suffix=.arm64 ;; *) suffix= ;; esac \
   && mkdir -p /opt/datadog \
   && curl -fsSL "https://github.com/DataDog/dd-trace-dotnet/releases/download/v${DD_TRACE_DOTNET_VERSION}/datadog-dotnet-apm-${DD_TRACE_DOTNET_VERSION}${suffix}.tar.gz" | tar -xz -C /opt/datadog

  # In the last stage, before USER
  COPY --from=datadog-dotnet /opt/datadog /opt/datadog
  RUN /opt/datadog/createLogPath.sh
  ENV CORECLR_ENABLE_PROFILING=1 \
      CORECLR_PROFILER={846F5F1C-F9AE-4B07-969E-05C26BC060D8} \
      CORECLR_PROFILER_PATH=/opt/datadog/Datadog.Trace.ClrProfiler.Native.so \
      DD_DOTNET_TRACER_HOME=/opt/datadog
  ```

  - On Alpine, use the `-musl` archive, `datadog-dotnet-apm-<version>-musl.tar.gz`, which exists for x64 only, and run
    the script with `sh`. Not tested.
  - `createLogPath.sh` creates the folder of the logs, `/var/log/datadog/dotnet`, for a user other than root.
  - Then set the variables of [S-01](#s-01-enable-the-ddot-sdks). With the Continuous Profiler
    ([S-06](#s-06-enable-optional-datadog-features-per-workload)), on x64 only, also set
    `LD_PRELOAD=/opt/datadog/continuousprofiler/Datadog.Linux.ApiWrapper.x64.so`
    ([enabling the profiler](https://docs.datadoghq.com/profiler/enabling/), .NET on Linux). Not tested.

  Source: [.NET tracing setup](https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/dotnet-core/).
- **Upstream OpenTelemetry .NET automatic instrumentation:** in the same way:

  ```dockerfile
  FROM debian:bookworm-slim AS otel-dotnet-auto
  ARG OTEL_DOTNET_AUTO_VERSION=v1.21.0
  # musl for an Alpine image
  ARG OTEL_DOTNET_AUTO_LIBC=glibc
  ARG TARGETARCH
  RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl unzip
  RUN case "$TARGETARCH" in amd64) arch=x64 ;; *) arch=$TARGETARCH ;; esac \
   && case "$OTEL_DOTNET_AUTO_LIBC" in musl) dir=linux-musl-$arch ;; *) dir=linux-$arch ;; esac \
   && curl -fsSL -o /tmp/otel.zip "https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/releases/download/${OTEL_DOTNET_AUTO_VERSION}/opentelemetry-dotnet-instrumentation-linux-${OTEL_DOTNET_AUTO_LIBC}-${arch}.zip" \
   && unzip -q /tmp/otel.zip -d /otel-dotnet-auto \
   && ln -s "$dir" /otel-dotnet-auto/native

  # In the last stage
  COPY --from=otel-dotnet-auto /otel-dotnet-auto /otel-dotnet-auto
  ENV OTEL_DOTNET_AUTO_HOME=/otel-dotnet-auto \
      CORECLR_ENABLE_PROFILING=1 \
      CORECLR_PROFILER={918728DD-259F-4A6A-AC2B-B85E1B658318} \
      CORECLR_PROFILER_PATH=/otel-dotnet-auto/native/OpenTelemetry.AutoInstrumentation.Native.so \
      DOTNET_STARTUP_HOOKS=/otel-dotnet-auto/net/OpenTelemetry.AutoInstrumentation.StartupHook.dll
  ```

  Then set the variables of [S-14](#s-14-configure-the-upstream-opentelemetry-sdks), and these ones in the environment
  of the workload:

  ```text
  OTEL_DOTNET_AUTO_LOGS_INCLUDE_FORMATTED_MESSAGE=true
  OTEL_DOTNET_AUTO_TRACES_ADDITIONAL_SOURCES=<ActivitySource name>,<ActivitySource name>
  OTEL_DOTNET_AUTO_METRICS_ADDITIONAL_SOURCES=<Meter name>,<Meter name>
  ```

  - Without the first one, each log shows its template, such as `Request starting {Protocol} {Method}`, without the
    values.
  - The other two name the `ActivitySource` and `Meter` objects that the application creates: search the code for
    `new ActivitySource(` and `new Meter(`. Without them, these spans and metrics aren't exported. The DDOT SDK exports
    them without a list.

  Source:
  [configuration](https://github.com/open-telemetry/opentelemetry-dotnet-instrumentation/blob/v1.21.0/docs/config.md).
- **Without a Dockerfile,** extract the same archive on the host, and set the same variables in the environment of the
  service, such as its systemd unit.
- **Conflicts: both SDKs use the `CORECLR_*` variables, so only one can run.** To move to the DDOT SDK, also remove
  `DOTNET_STARTUP_HOOKS` and the `OTEL_DOTNET_AUTO_*` variables: the hook would start a second SDK. When
  `DOTNET_STARTUP_HOOKS` has another hook, keep it, and put the OpenTelemetry one before it, with `:` between them.
- **Conflicts:** an application that builds its SDK with `OpenTelemetry.Extensions.Hosting` already has an upstream
  SDK. Keep it, without the automatic instrumentation. Remove from `AddOtlpExporter(…)` the endpoint, protocol, and
  headers that the variables set. To move it to the DDOT SDK, first remove this SDK from the code.
- **Verify:** tested on 2027-01-02 with .NET 10 on arm64, as a user other than root: traces, metrics, and `ILogger`
  logs reached a local OTLP receiver from both SDKs, and from the upstream one on Alpine too. x64 isn't tested with
  these files.

### S-22: Install the Go SDKs without the OpenTelemetry Operator

- **Target:** the Go workloads, in any environment. The SDK is always part of the binary: the OpenTelemetry Operator
  only injects its configuration. Build each binary with one SDK, DDOT or upstream, as the user chose.
- **Recommendation: instrument at compile time,** without a change to the code of the application, with Orchestrion for
  the DDOT SDK ([O-06](#o-06-instrument-go-applications-at-compile-time)) or `otelc` for the upstream SDK
  ([O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go)). Start the SDK in the code instead when
  the version of Go is too old for these tools, when they don't support the libraries of the application, or when the
  application already registers its own `TracerProvider`.
- **DDOT SDK, compiled with Orchestrion:** pin the versions in `go.mod`:

  ```sh
  go get -tool github.com/DataDog/orchestrion@v1.15.0
  go get github.com/DataDog/dd-trace-go/v2@v2.12.0
  go get github.com/DataDog/dd-trace-go/contrib/net/http/v2@v2.12.0
  go get github.com/DataDog/dd-trace-go/contrib/log/slog/v2@v2.12.0
  ```

  Next to `go.mod`, write `orchestrion.tool.go` with the integrations of the libraries that the application uses, here
  `net/http` and `log/slog`. O-06 explains why not to import all of them:

  ```go
  //go:build tools

  package tools

  import (
      _ "github.com/DataDog/orchestrion"

      _ "github.com/DataDog/dd-trace-go/contrib/log/slog/v2"
      _ "github.com/DataDog/dd-trace-go/contrib/net/http/v2"
      _ "github.com/DataDog/dd-trace-go/v2/ddtrace/tracer"
      _ "github.com/DataDog/dd-trace-go/v2/orchestrion"
  )
  ```

  In the `main` package, add a file such as `runtimemetrics.go`, for the runtime metrics over OTLP
  ([S-07](#s-07-enable-runtime-metrics-where-supported)):

  ```go
  package main

  import _ "github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry/metric"
  ```

  In the Dockerfile, build with Orchestrion, after `go mod tidy`:

  ```dockerfile
  RUN go tool orchestrion go build -o /out/app .
  ```
- **Upstream SDK, compiled with `otelc`:**

  ```sh
  go get -tool go.opentelemetry.io/otelc/tool/cmd/otelc@v1.3.0
  go tool otelc pin
  go mod tidy
  ```

  `otelc pin` writes `otel.instrumentation.go`, with one import for each supported library: commit it. With a web
  framework, keep the instrumentation of the framework or the one of `net/http`, because each one creates a server
  span. In the Dockerfile:

  ```dockerfile
  RUN go tool otelc go build -o /out/app .
  ```

  For the host name, the logs, and the export errors, apply
  [O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go).
- **SDK started in the code:** both SDKs use the same `setupOTel` function, in a file such as `otel.go` of the `main`
  package, and neither holds a setting: they read the variables. Use one of these two files.

  **DDOT SDK for Go:**

  ```go
  package main

  import (
      "context"

      ddotel "github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry"
      ddotellog "github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry/log"
      _ "github.com/DataDog/dd-trace-go/v2/ddtrace/opentelemetry/metric" // the tracer installs the global MeterProvider, with the Go runtime metrics
      "go.opentelemetry.io/contrib/propagators/autoprop"
      "go.opentelemetry.io/otel"
      "go.opentelemetry.io/otel/log/global"
  )

  // setupOTel starts the DDOT SDK for Go from DD_* and OTEL_* variables.
  func setupOTel(ctx context.Context) (func(context.Context) error, error) {
      tp := ddotel.NewTracerProvider() // starts the Datadog tracer
      otel.SetTracerProvider(tp)
      otel.SetTextMapPropagator(autoprop.NewTextMapPropagator()) // otelhttp and the other libraries extract with it
      if err := ddotellog.Start(ctx); err != nil { // no-op unless DD_LOGS_OTEL_ENABLED=true
          otel.Handle(err)
      } else if lp := ddotellog.GetGlobalLoggerProvider(); lp != nil {
          global.SetLoggerProvider(lp) // ddotellog.Start doesn't set it, and otelslog reads it
      }
      return func(context.Context) error {
          err := ddotellog.Stop()
          tp.Shutdown() // stops the tracer and flushes the spans and metrics
          return err
      }, nil
  }
  ```

  **Upstream OpenTelemetry SDK for Go:**

  ```go
  package main

  import (
      "context"
      "errors"
      "fmt"
      "os"

      "go.opentelemetry.io/contrib/exporters/autoexport"
      "go.opentelemetry.io/contrib/instrumentation/runtime"
      "go.opentelemetry.io/contrib/propagators/autoprop"
      "go.opentelemetry.io/otel"
      "go.opentelemetry.io/otel/log/global"
      sdklog "go.opentelemetry.io/otel/sdk/log"
      sdkmetric "go.opentelemetry.io/otel/sdk/metric"
      "go.opentelemetry.io/otel/sdk/resource"
      sdktrace "go.opentelemetry.io/otel/sdk/trace"
  )

  // setupOTel starts the SDK from OTEL_* variables.
  func setupOTel(ctx context.Context) (func(context.Context) error, error) {
      noop := func(context.Context) error { return nil }
      if os.Getenv("OTEL_SDK_DISABLED") == "true" {
          return noop, nil
      }
      // Report export errors on stderr even after slog.SetDefault redirects the log package.
      otel.SetErrorHandler(otel.ErrorHandlerFunc(func(err error) {
          fmt.Fprintln(os.Stderr, "opentelemetry:", err)
      }))
      res, err := resource.New(ctx,
          resource.WithFromEnv(), // OTEL_SERVICE_NAME and OTEL_RESOURCE_ATTRIBUTES
          resource.WithTelemetrySDK(),
          resource.WithContainer(), // container.id, which tells replicas apart
          resource.WithProcessPID(),
      )
      if errors.Is(err, resource.ErrPartialResource) {
          otel.Handle(err) // for example, a malformed OTEL_RESOURCE_ATTRIBUTES entry; keep the rest
      } else if err != nil {
          return noop, err
      }
      spanExp, err := autoexport.NewSpanExporter(ctx)
      if err != nil {
          return noop, err
      }
      reader, err := autoexport.NewMetricReader(ctx)
      if err != nil {
          return noop, err
      }
      logExp, err := autoexport.NewLogExporter(ctx)
      if err != nil {
          return noop, err
      }
      tp := sdktrace.NewTracerProvider(sdktrace.WithBatcher(spanExp), sdktrace.WithResource(res))
      mp := sdkmetric.NewMeterProvider(sdkmetric.WithReader(reader), sdkmetric.WithResource(res))
      lp := sdklog.NewLoggerProvider(sdklog.WithProcessor(sdklog.NewBatchProcessor(logExp)), sdklog.WithResource(res))
      global.SetLoggerProvider(lp)
      otel.SetTracerProvider(tp)
      otel.SetMeterProvider(mp)
      if err := runtime.Start(); err != nil { // go.* runtime metrics
          otel.Handle(err)
      }
      otel.SetTextMapPropagator(autoprop.NewTextMapPropagator())
      return func(ctx context.Context) error {
          return errors.Join(tp.Shutdown(ctx), mp.Shutdown(ctx), lp.Shutdown(ctx))
      }, nil
  }
  ```

  `resource.WithProcess()` is left out, because it also sends the arguments of the command, which can hold secrets.

  Call it first in `main`, and stop it after the server, so that the last data is sent. Wrap the handler and the
  clients with the instrumentation libraries, such as `otelhttp`, which work with both SDKs:

  ```go
  ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
  defer stop()
  shutdown, err := setupOTel(ctx)
  if err != nil {
      slog.Error("OpenTelemetry setup failed", "error", err) // the application still starts
  }
  slog.SetDefault(slog.New(slog.NewMultiHandler( // Go 1.26
      slog.NewJSONHandler(os.Stdout, nil), // the existing handler, for the console output
      otelslog.NewHandler("<service name>"), // exports the records over OTLP
  )))

  client := http.Client{Transport: otelhttp.NewTransport(http.DefaultTransport)}
  srv := &http.Server{Addr: ":8080", Handler: otelhttp.NewHandler(mux, "server")}
  go srv.ListenAndServe()

  <-ctx.Done()
  c, cancel := context.WithTimeout(context.Background(), 10*time.Second)
  defer cancel()
  srv.Shutdown(c)
  shutdown(c)
  ```

  Leave out the `otelslog` handler when another component collects the standard output
  ([S-10](#s-10-send-each-log-line-to-datadog-once)).
- **Requirement:** with the DDOT SDK, set the variables of [S-01](#s-01-enable-the-ddot-sdks), and
  `DD_TRACE_PROPAGATION_STYLE=tracecontext,baggage`: it doesn't read `baggage` from `OTEL_PROPAGATORS`
  ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). With the upstream SDK, set the variables of
  [S-14](#s-14-configure-the-upstream-opentelemetry-sdks).
- **To build both from the same source,** put `//go:build ddot` at the top of the files of the DDOT SDK, and
  `//go:build !ddot` at the top of the files of the upstream one. Then build the DDOT SDK with `-tags ddot`. Don't
  choose between them with an `OTEL_*` variable, because both read them.
- **Conflicts:** `go get` can raise the version of Go in `go.mod`. The official `golang` images set
  `GOTOOLCHAIN=local`, so the build fails when the image is older: update the image, or ask the user first.
- **Logs:** with both compile-time tools, the logs of `log/slog` get their trace IDs, and aren't exported over OTLP.
  Collect the standard output, or, with `otelc`, add the handler of
  [O-08](#o-08-instrument-go-applications-with-the-opentelemetry-sdk-for-go).
- **Verify:** the four builds were tested on 2027-01-02 with Go 1.26, `net/http`, and `log/slog`: traces and `go.*`
  runtime metrics reached a local OTLP receiver from all of them, and the logs from the two that start the SDK in the
  code. With Orchestrion, the exports of the metrics also created `POST` client spans
  ([S-07](#s-07-enable-runtime-metrics-where-supported)).

## Datadog Agent and Datadog Operator rules

These rules use the Datadog Operator's `DatadogAgent` custom resource (`datadoghq.com/v2alpha1`), as in
[`datadog-agent.yaml`][dd-agent-yaml]. With the [`datadog` Helm chart][dd-helm-chart], apply the same changes with
the chart values of this table. The table is read from the chart's source, version 3.276.0, and isn't tested in this
repository (OTEL-3478): report the changes made with the chart as `untested`.

| `DatadogAgent` of the Datadog Operator                         | Values of the `datadog` Helm chart                                                          |
|----------------------------------------------------------------|---------------------------------------------------------------------------------------------|
| `spec.global.clusterName`                                      | `datadog.clusterName`                                                                       |
| `spec.global.tags`                                             | `datadog.tags`                                                                              |
| `spec.override.nodeAgent.env`                                  | `datadog.env`, for all the containers of the Datadog Agent DaemonSet                        |
| `spec.override.nodeAgent.containers.agent.env`                 | `agents.containers.agent.env`                                                               |
| `spec.override.nodeAgent.containers.otel-agent.env`            | `agents.containers.otelAgent.env`                                                           |
| `spec.override.clusterAgent.env`                               | `clusterAgent.env`                                                                          |
| `spec.features.otelCollector.enabled`                          | `datadog.otelCollector.enabled`                                                             |
| `spec.features.otelCollector.conf.configData`                  | `datadog.otelCollector.config`, or an existing ConfigMap with `datadog.otelCollector.configMap` |
| `spec.features.otlp.receiver.protocols.grpc.enabled`, `.http.enabled` | `datadog.otlp.receiver.protocols.grpc.enabled`, `.http.enabled`                      |
| `DD_OTLP_CONFIG_LOGS_ENABLED=true`                             | `datadog.otlp.logs.enabled: true`                                                           |
| `spec.features.logCollection.enabled`                          | `datadog.logs.enabled`, with `datadog.logs.containerCollectAll`                             |
| `spec.features.kubeStateMetricsCore.enabled`                   | `datadog.kubeStateMetricsCore.enabled`                                                      |
| `spec.features.orchestratorExplorer.enabled`                   | `datadog.orchestratorExplorer.enabled`                                                      |
| `spec.features.eventCollection.collectKubernetesEvents`        | `datadog.collectEvents`                                                                     |
| `spec.features.clusterChecks.enabled`                          | `datadog.clusterChecks.enabled`                                                             |
| `spec.features.liveProcessCollection.enabled`                  | `datadog.processAgent.processCollection`                                                    |
| `spec.features.processDiscovery.enabled`                       | `datadog.processAgent.processDiscovery`                                                     |
| `spec.features.dynamicInstrumentation.enabled`                 | `datadog.dynamicInstrumentationGo.enabled`                                                  |
| `spec.features.apm.instrumentation.enabled`                    | `datadog.apm.instrumentation.enabled`                                                       |
| The Datadog Cluster Agent's Admission Controller `mutateUnlabelled` setting | `clusterAgent.admissionController.mutateUnlabelled`                            |

The chart also differs on the bundled DDOT Collector
([S-12](#s-12-send-otlp-to-the-datadog-agent-instead-of-standalone-opentelemetry-collectors)), and its
`datadog.profiling.enabled` value makes the Datadog Cluster Agent's Admission Controller inject `DD_PROFILING_ENABLED`
in the pods ([S-06](#s-06-enable-optional-datadog-features-per-workload)).

### A-01: Disable the features that duplicate the OpenTelemetry Collectors

- **Requirement:** disable a Datadog Agent feature only when its equivalent is enabled in the OpenTelemetry Collectors,
  to avoid collecting the same telemetry twice. The reference [`values.yaml`][values] enables all these equivalents,
  but the user may have changed the installer's defaults or configured OpenTelemetry Collectors without
  some of them: check each equivalent in the user's OpenTelemetry Collector configuration before disabling the Datadog Agent feature,
  and keep the Datadog Agent feature when its equivalent isn't enabled. The presets add their receivers to the
  pipelines: check the receivers in the rendered `OpenTelemetryCollector` custom resources, not only in the values.

  | Datadog Agent feature                                                                  | OpenTelemetry Collector equivalent, in the `opentelemetry-kube-stack` chart                                                                                                                                          |
  |----------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
  | `kubeStateMetricsCore`, and the legacy `kubernetes_state` check (`DD_IGNORE_AUTOCONF`) | `cluster` OpenTelemetry Collector scraping kube-state-metrics (`prometheus/ksm` receiver), and its `clusterMetrics` preset (`k8s_cluster` receiver)                                                                                |
  | `orchestratorExplorer`, `DD_ORCHESTRATOR_EXPLORER_KUBELET_CONFIG_CHECK_ENABLED`        | `cluster` OpenTelemetry Collector's `kubernetesObjects` preset (`k8s_objects` receiver), and `orchestrator_explorer.enabled: true` on its Datadog exporter                                                                         |
  | `eventCollection.collectKubernetesEvents`                                              | **No equivalent: keep it in the Datadog Agent.** Datadog Event Management doesn't handle the Kubernetes events that the `k8s_events` receiver, or the `k8s_objects` receiver of the `kubernetesEvents` preset, collects (OTEL-3509)      |
  | `logCollection`                                                                        | `daemon` OpenTelemetry Collector's `logsCollection` preset (`file_log` receiver), tailing the container logs, enabled by the chart's `daemon` defaults                                                                             |
  | `clusterChecks`                                                                        | OpenTelemetry Collector receivers for the cluster-level services, such as the middleware of [C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node)                                                  |
  | `liveProcessCollection`, `processDiscovery`, `DD_DISCOVERY_ENABLED`                    | No exact equivalent: disabled in the reference to keep the Datadog Agent to its enabler role. Keep them if the user uses them                                                                                        |

  Kubernetes events have no OpenTelemetry Collector equivalent for Datadog: the `k8s_events` receiver, and the
  `k8s_objects` receiver watching the `events.k8s.io` events, collect them, but Datadog doesn't turn them into events of
  [Datadog Event Management][dd-event-management] (OTEL-3509, open as of 2026-12-11). Keep
  `eventCollection.collectKubernetesEvents` enabled in the Datadog Agent, as the reference does, and keep the
  `kubernetesEvents` preset disabled. A deployment of OpenTelemetry Collectors without a Datadog Agent gets no
  Kubernetes events in Datadog: report them as `blocked` by this gap when the user needs them.

  **Once OTEL-3509 is fixed**, check it end to end before you change anything: enable the `kubernetesEvents` preset
  on one OpenTelemetry Collector, and verify that a Kubernetes event of the cluster, such as a pod restart, shows up in
  Datadog Event Management with the cluster's tags. Then remove this workaround:
  - In the A-01 table, make the `kubernetesEvents` preset the equivalent of `eventCollection.collectKubernetesEvents`:
    the `k8s_objects` receiver watching the `events.k8s.io` events, on one OpenTelemetry Collector only, the `cluster`
    one, so that each event is collected once. The `kubernetesObjects` preset doesn't collect events.
  - Disable `eventCollection.collectKubernetesEvents` in the Datadog Agent only once the preset is enabled, the same
    way as the other rows of the table.
  - Stop reporting the Kubernetes events as `blocked` for a deployment of OpenTelemetry Collectors without a Datadog
    Agent.
  - Remove the OTEL-3509 comments of `datadog-agent.yaml` and `values.yaml.tmpl`, then run `make generate`, and update
    the sentences about the Kubernetes events in `INSTALL.md` and `README.md` of this folder.

  The Datadog Agent features of the reference configuration:

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/datadog-agent.yaml path=.spec.features snippet-path=.spec.features mode=subset sha=217b1a33b30c -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/datadog-agent.yaml path=.spec.override.nodeAgent.containers.agent.env snippet-path=.spec.override.nodeAgent.containers.agent.env mode=subset sha=9c17ce9913bc -->
  ```yaml
  spec:
    features:
      clusterChecks: { enabled: false }
      orchestratorExplorer: { enabled: false }
      kubeStateMetricsCore: { enabled: false }
      liveProcessCollection: { enabled: false }
      processDiscovery: { enabled: false }
      eventCollection: { collectKubernetesEvents: true }
      logCollection: { enabled: false }
    override:
      nodeAgent:
        containers:
          agent:
            env:
              - name: DD_ORCHESTRATOR_EXPLORER_KUBELET_CONFIG_CHECK_ENABLED
                value: "false"
              - name: DD_DISCOVERY_ENABLED
                value: "false"
              # The legacy kubernetes_state check autodiscovers kube-state-metrics and duplicates its metrics.
              - name: DD_IGNORE_AUTOCONF
                value: kubernetes_state
  ```

- **Conflicts:** if the user relies on one of these features for something the OpenTelemetry Collectors don't collect,
  keep it, and say so in the report. If the user prefers to keep a Datadog Agent feature, disable its equivalent in
  the OpenTelemetry Collectors instead, rather than collecting the telemetry twice. To keep all of them, for example
  to migrate only the SDKs first, see the values of the "Level 1 for APM only" conflict of
  [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes). If `DD_IGNORE_AUTOCONF` is already set,
  append `kubernetes_state` to its space-separated list.
  During a migration from the Datadog SDKs, keep `logCollection` enabled until the end, and exclude the migrated
  workloads pod by pod ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)).

### A-02: Keep the Datadog Cluster Agent

- **Requirement:** don't disable the Datadog Cluster Agent: the Datadog Agent running on each node relies on it for
  cluster-level metadata, and the Datadog Operator doesn't fully support running without it
  ([datadog-operator#3521][dd-operator-3521]).

### A-03: Enable Live Debugger and Dynamic Instrumentation

- **Requirement:**

  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/datadog-agent.yaml path=.spec.features.dynamicInstrumentation snippet-path=.spec.features.dynamicInstrumentation mode=exact sha=26b3426b2593 -->
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/datadog-agent.yaml path=.spec.override.nodeAgent.containers.agent.env[name=DD_APM_DEBUGGER_LOGS_ENABLED_OVERRIDE] snippet-path=.spec.override.nodeAgent.containers.agent.env[name=DD_APM_DEBUGGER_LOGS_ENABLED_OVERRIDE] mode=exact sha=a5a8c3ce88de -->
  ```yaml
  spec:
    features:
      dynamicInstrumentation: { enabled: true }
    override:
      nodeAgent:
        containers:
          agent:
            env:
              # Required by Live Debugger, as log collection is disabled.
              - name: DD_APM_DEBUGGER_LOGS_ENABLED_OVERRIDE
                value: "true"
  ```

- **Note:** Live Debugger for Go needs the system-probe module that `dynamicInstrumentation` enables, and Linux
  kernel >= 5.17 ([Live Debugger for Go][dd-live-debugger-go]).

### A-04: Disable single-step APM instrumentation, or exclude OpenTelemetry-instrumented pods

- **Requirement:** `spec.features.apm.instrumentation.enabled: false` when the OpenTelemetry Operator instruments all
  the workloads.
- **Conflicts:** when the user keeps single-step APM instrumentation for some workloads (hybrid OpenTelemetry and
  Datadog instrumentation, for example during a migration), keep it enabled, and make sure every
  OpenTelemetry-instrumented pod has the `admission.datadoghq.com/enabled: "false"` label
  ([O-05](#o-05-annotate-workloads-and-prevent-double-instrumentation)). A pod must never be instrumented by both.

### A-05: Log in JSON

- **Recommended:** two settings on the pods of the Datadog Agent and of the Datadog Cluster Agent, whose logs the
  `daemon` OpenTelemetry Collector tails. [`datadog-agent.yaml`](datadog-agent.yaml) sets both, in
  `spec.override.nodeAgent` and `spec.override.clusterAgent`:
  - the pod annotation `resource.opentelemetry.io/datadog.log.source: agent`, which selects the Datadog Agent logs
    pipeline of Datadog;
  - `DD_LOG_FORMAT_JSON=true`, so that Datadog turns the fields of each line, such as `file` and `func`, into log
    attributes.

  ```yaml
  spec:
    override:
      nodeAgent:
        annotations:
          resource.opentelemetry.io/datadog.log.source: agent
        env:
          - name: DD_LOG_FORMAT_JSON
            value: "true"
      clusterAgent:
        annotations:
          resource.opentelemetry.io/datadog.log.source: agent
        env:
          - name: DD_LOG_FORMAT_JSON
            value: "true"
  ```

  Set the same annotation on the Datadog Operator, in the values of its Helm chart. The [`install`][install-script]
  script passes it with `--set-string`:

  ```yaml
  podAnnotations:
    resource.opentelemetry.io/datadog.log.source: agent
  ```

- **Why:** without a log source, these logs get `source:otlp_log_ingestion`, and every line has the status `info`,
  including the errors. The Datadog Agent logs pipeline
  ([`agent.yaml` in integrations-core][dd-agent-logs-pipeline]) maps `level` to the status. Tested on 2026-12-23 with
  test pods that wrote each format, through the DDOT Collector. With `agent`, all these lines get the right status:
  - the JSON lines of the Datadog Agent, the Datadog Cluster Agent, and the Agent Data Plane;
  - the text lines that `system-probe-lite` writes even with `DD_LOG_FORMAT_JSON=true`;
  - the JMXFetch lines, which the versions before 7.86.0 wrap in the `msg` field
    ([datadog-agent#57387](https://github.com/DataDog/datadog-agent/issues/57387));
  - the JSON lines of the Datadog Operator. The pipeline doesn't list a source for the Datadog Operator, so `agent` is
    a workaround there: replace it when the pipeline, or a new one, does.
- **Limits:** the pipeline sets the status in Datadog only. The `daemon` OpenTelemetry Collector forwards the lines
  unparsed, without an OpenTelemetry severity. The pipeline doesn't map the `stacktrace` key of the Datadog Operator to
  `error.stack`.
- **Conflicts:** an earlier version of [`values.yaml`][values] parsed these logs in the OpenTelemetry Collector, with
  operators whose IDs start with `datadog-json-`, in `collectors.daemon.config.receivers.file_log.operators`. Once the
  annotations are set, remove these operators. Also remove the `container` operator of that list when nothing else is
  left in it: the chart's `logsCollection` preset adds it by default. Keep them when the same OpenTelemetry Collector
  also sends the logs to another backend, or filters them by severity.

### A-06: Use the same Kubernetes cluster name as the OpenTelemetry Collectors

- **Requirement:** `spec.global.clusterName` equals the OpenTelemetry Collectors' `k8s.cluster.name`
  ([C-10](#c-10-use-the-same-kubernetes-cluster-name-everywhere)). On EKS, GKE, and AKS, it can be omitted so the
  Datadog Agent detects it, unless [Fleet Automation][dd-fleet-automation] Remote Configuration is enabled, which
  requires it.
- **Recommended on non-cloud Kubernetes clusters:** use `<node name>-<cluster name>` as the Datadog Agent hostname,
  matching the `datadog.host.name` value described in
  [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs):

  ```yaml
  spec:
    override:
      nodeAgent:
        env:
          # Kubernetes expands references to variables defined earlier in this list.
          - name: K8S_NODE_NAME
            valueFrom:
              fieldRef: { fieldPath: spec.nodeName }
          - name: K8S_CLUSTER_NAME
            value: "<CLUSTER_NAME>"
          - name: DD_HOSTNAME
            value: "$(K8S_NODE_NAME)-$(K8S_CLUSTER_NAME)"
  ```

## Known gaps

Report these as `blocked` when the user's setup depends on them:

- **RED metrics behind a Datadog SDK root, with the Datadog connector:** when a workload that keeps a Datadog SDK
  starts a trace and calls a workload that exports to the DDOT Collector, the called workload follows the root's
  sampling decision with `parentbased_always_on` ([O-04](#o-04-point-the-sdks-at-the-daemon-opentelemetry-collector)),
  and the Datadog connector only sees the spans of the kept traces.
  [C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling) says that the connector scales
  the RED metrics back up with the sampling probability in the W3C `tracestate`. Whether it does so for a decision
  made by a Datadog SDK isn't verified: the Datadog SDKs write their decision in the `dd=` entry of `tracestate`. With
  the `span_metrics` connector, the RED metrics are too low in this case
  ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). Compare the hits of
  each called workload with its RED metrics before the migration, over the same traffic, and report them as `untested`
  until they match.
- **App & API Protection with the DDOT SDK for Go:** App & API Protection data of the DDOT SDK for Go isn't sent to
  Datadog (OTEL-3411).
- **OpenTelemetry API in Go compiled with Orchestrion:** spans created with the OpenTelemetry API aren't bridged to the
  DDOT SDK for Go ([orchestrion#936][orchestrion-936]). Check whether the selected stable `dd-trace-go/v2` release
  includes that fix, and verify the bridge before removing the block.
- **Datadog Agent checks next to the OpenTelemetry Collectors:** the Datadog Agent of the reference
  [`datadog-agent.yaml`][dd-agent-yaml] still runs its `container`, `kubelet`, `docker`, `cpu`, `disk`, `io`,
  `memory`, and `network` core checks, and the Autodiscovery checks of the middleware it finds, such as `redisdb`,
  `rabbitmq`, `openmetrics`, and `cert_manager`. Some of their metrics have the same names as those of the
  `kubelet_stats`, `host_metrics`, and middleware receivers of the OpenTelemetry Collectors, such as
  `container.cpu.usage`, and Datadog merges series with the same name and tags.
  [A-01](#a-01-disable-the-features-that-duplicate-the-opentelemetry-collectors) doesn't cover these checks yet. List
  them with `agent status` in the Datadog Agent pod, keep the Autodiscovery checks of the middleware that no
  OpenTelemetry Collector receiver monitors ([C-12](#c-12-collect-middleware-telemetry-from-the-daemon-opentelemetry-collector-on-the-same-node)),
  and report a possible duplicate of the container and host metrics as `blocked`.
- **Pod logs tailed by the `daemon` OpenTelemetry Collector:** at level 1 of
  [C-14](#c-14-choose-where-the-opentelemetry-collector-runs-on-kubernetes), when the OpenTelemetry Collector tails the
  pod logs instead of the Datadog Agent, the logs miss enrichments of the Datadog Agent. Set the `source` tag that
  selects the Datadog log integration pipelines with the `datadog.log.source` resource attribute
  ([C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs)), and link the logs to the traces
  with JSON log lines ([S-10](#s-10-send-each-log-line-to-datadog-once)). This guide doesn't yet document the other
  enrichments (FIXME of [S-13](#s-13-migrate-workloads-from-the-datadog-sdks)). Keep the Datadog Agent tailing the
  pod logs of the workloads that depend on these, and report the move of their logs as `blocked`.

  Tell the user about two other effects of the move, observed on 2026-12-23 with the reference
  [`values.yaml`][values] ([Storedog dry run][storedog-dry-run-7], findings F10 and F15):
  - **Multi-line logs are split.** The `file_log` receiver ignores the `auto_multi_line_detection` and `multi_line`
    settings of the `ad.datadoghq.com/<container>.logs` annotations: three Ruby errors with their stack traces arrived
    as nine log entries, with the DDOT Collector 7.87.0. Look for these settings, and for applications that print
    stack traces as plain text. Have the application log in JSON, or add a `recombine` operator for the container. The
    `multi_line` example of [Containers outside Kubernetes](#containers-outside-kubernetes) shows the operator; it
    isn't tested on Kubernetes.
  - **The existing log files are sent once more.** At its first start, the `file_log` receiver reads the files from the
    beginning, including the lines that the Datadog Agent already sent. The log monitors and the log-based metrics can
    count them twice. It happens once: the reference stores the read positions (`storeCheckpoints: true`).
- **Live Debugger for Go on arm64 with Linux >= 6.18:** Go probes fail to load with
  `invalid bpf_context access off=328 size=8` ([datadog-agent#57314][dd-agent-57314]). Use x86_64 nodes or an older
  arm64 kernel.

With an upstream OpenTelemetry Collector exporting to Datadog's OTLP intake
([C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter), [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)):

- **RED metrics from the `span_metrics` connector:** Datadog documents the dimensions to configure
  ([span metrics connector][dd-span-metrics-connector]), but not how its OTLP intake turns the connector's metrics
  into the `trace.*` metrics, or which Datadog APM operation names they get
  ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). OTEL-3545 tracks this
  documentation: update this entry when it's published. The RED metrics were observed
  in two dry runs on 2026-12-14, with the names of the semantic conventions, such as
  `trace.http.server.request.hits`. Query the RED metrics of each migrated service, and report them as `untested`
  until you find them.
- **Tailed log lines linked to their traces through the OTLP intake:** the JSON keys of
  [S-10](#s-10-send-each-log-line-to-datadog-once) are verified with the Datadog exporter only. Datadog's
  [log collection documentation][dd-otel-correlate-logs] parses the trace IDs in the OpenTelemetry Collector with a
  `json_parser` and a `trace_parser` operator, which `upstream/values.yaml` doesn't configure. On 2026-12-14, with
  upstream OpenTelemetry Collector Contrib 0.166.0 and `datadoghq.eu`, the JSON log lines of the upstream OpenTelemetry Java agent 2.34.0, with the `trace_id` and
  `span_id` keys of its Logback MDC, tailed without these operators, were found by `trace_id:<trace ID>` in the Log
  Explorer: Datadog parsed the JSON body and the trace ID. On 2026-12-21, in a Storedog dry run with the same
  versions, the `trace_id` and `span_id` keys of the JSON log lines of a Ruby on Rails workload, added by a `lograge`
  `custom_options` lambda from `OpenTelemetry::Trace.current_span.context`, became the reserved `trace_id` and
  `span_id` of the logs. The trace of the checked log line wasn't retained, so the link to the trace wasn't opened.
  Other keys and formats aren't verified. Search for
  `trace_id:<trace ID>` in the Log Explorer for each workload, and report the correlation as `untested` until it
  works, or export the logs over OTLP ([S-14](#s-14-configure-the-upstream-opentelemetry-sdks)).
- **Hostname on the OTLP intake path:** Datadog documents no fallback hostname for the telemetry that reaches the OTLP
  intake without host attributes ([C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter)). On
  2026-12-14, with upstream OpenTelemetry Collector Contrib 0.166.0 and `datadoghq.eu`, the spans, the RED metrics, and the Kubernetes and
  OpenTelemetry Collector metrics took their host from the `datadog.host.name` resource attribute. The logs got no
  host, although they had the same `datadog.host.name` and `k8s.node.name` attributes. This applies both to the logs
  that the `daemon` OpenTelemetry Collector tails and to the logs that an SDK exports over OTLP, observed with the
  Python image 0.67b1. They keep the `service`, `env`,
  `version`, `pod_name`, `container_id`, and `kube_*` tags, which link them to the traces and the Kubernetes
  resources. Report the host of the logs as a gap when the user filters logs by host. OTEL-3544 tracks the hostname
  resolution of the OTLP logs intake: update this entry when it's fixed.
- **`version` of the spans on the OTLP intake path:** on 2026-12-21, in a Storedog dry run with upstream OpenTelemetry
  Collector Contrib 0.166.0 and `datadoghq.eu`, the spans had `service.version` as an attribute, but grouping them by
  `version` gave `N/A`. The APM RED metrics of the `span_metrics` connector had the `version` tag
  ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)). Check the `version` of
  the spans of each migrated service, and report it as a gap when the user filters spans or Deployment Tracking by
  `version`.
- **Upstream components outside Kubernetes:** this guide has no rules for the upstream OpenTelemetry SDKs and the
  upstream OpenTelemetry Collector on Docker Compose or other hosts outside Kubernetes. A Docker Compose dry run on
  2026-12-22 proceeded at the user's request
  ([cyrille-leclerc/retail-store-sample-app#9](https://github.com/cyrille-leclerc/retail-store-sample-app/pull/9)). It
  adapted [C-15](#c-15-export-to-datadogs-otlp-intake-with-the-otlp-http-exporter),
  [C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling), and
  [S-14](#s-14-configure-the-upstream-opentelemetry-sdks), and the log collection of
  [Containers outside Kubernetes](#containers-outside-kubernetes), with `docker_stats` and `host_metrics`: the traces,
  the APM RED metrics, the logs, and the container and host metrics reached Datadog. OTEL-3548 tracks the rules to add:
  a reference OpenTelemetry Collector Contrib configuration for Docker Compose, S-14 in the rules that apply outside
  Kubernetes, neutral labels instead of `com.datadoghq.tags.*` for the service of the container logs, and the host
  name for `host_metrics` and `docker_stats`. Until then, follow the "Run the OpenTelemetry Collector outside Kubernetes"
  row of [the table of upstream choices](#choose-ddot-or-upstream-opentelemetry-for-each-component), which says when to
  proceed and when to report these choices as `blocked`. To proceed, adapt the Kubernetes rules as that dry run did.
  Once OTEL-3548 adds the rules, remove this entry and that row's exception.

## Verify and report

Build and run each resulting container with the same command and runtime that production uses. Generate identifiable
traffic and test telemetry. Use a unique validation resource attribute, and emit a known span, metric point, and log
record for each enabled signal.

Verify all of the following:

1. **Activation:** process arguments, startup logs, or SDK diagnostics prove that one intended loader, profiler,
   runtime agent such as a Java agent, or compiled integration is active. The startup configuration line,
   `DATADOG TRACER CONFIGURATION`, is on the standard output for Java, Node.js, and Go. The .NET tracer writes it to
   `/var/log/datadog/dotnet/dotnet-tracer-managed-*.log`. `ddtrace` 4.18.0 logged it by default in an application that
   sets its root logger to `INFO`, and earlier versions didn't: when it's missing, check the version with
   `python -c 'import ddtrace; print(ddtrace.__version__)'`. `ddtrace-run --info` reports `Writing traces to` the
   Datadog Agent URL, also when the DDOT SDK exports OTLP, observed with `ddtrace` 4.17.2. In the line, the OTLP export
   shows as `"OTEL_TRACES_EXPORTER":"otlp"` for Java, `"otlp_traces_export_enabled":true` for Node.js, observed with
   `dd-trace` 6.23.0, and `"_dd.sdk.otlp_export":"true"` for Go. Its `agent_url` on port 8126 is for the
   Datadog-specific features, such as Remote Configuration.
2. **Effective configuration:** inspect the running container's environment and SDK diagnostics. Confirm service
   identity, whether application code or the injected SDK registers the `TracerProvider`, `MeterProvider`, and
   `LoggerProvider` and configures their exporters, enabled signals, destinations, and shared versus signal-specific
   precedence. Redact headers and credentials from retained evidence. For example, `.status.clusterAgent.generatedToken`
   of the `DatadogAgent` holds the token of the Datadog Cluster Agent: leave out `status` from saved manifests.
3. **OpenTelemetry Collector receipt:** OpenTelemetry Collector telemetry and temporary debug output show the unique test data for every enabled
   signal. A healthy receiver without the test record is insufficient. When nothing arrives, or when the SDKs export
   straight to Datadog, turn on the export errors of the SDKs:
   [S-17](#s-17-see-the-export-errors-of-the-sdks). For the temporary debug output:
   - Add a `debug` exporter with `verbosity: detailed` to the traces and metrics pipelines of the `daemon`
     OpenTelemetry Collector, and read its pod logs with `kubectl logs`.
   - First, exclude the `daemon` OpenTelemetry Collector's own log files from its `file_log` receiver, with
     `/var/log/pods/<namespace>_<helm-release-name>-daemon-collector-*/*/*.log` in `exclude`. The `file_log` receiver
     tails every pod, including the OpenTelemetry Collector, and sends the debug output to Datadog as logs: in a test,
     a `detailed` debug exporter sent 159,315 log lines in 20 minutes.
   - To check the logs, add a separate logs pipeline with a second `file_log` receiver, such as `file_log/verify`,
     limited to the application's pods with `include: [/var/log/pods/<namespace>_*/*/*.log]`, and the `debug`
     exporter. Never add the `debug` exporter to the logs pipeline that exports to Datadog: every debug line would be
     read again and printed again.
   - When a Datadog Agent collects the logs of all the containers (`logCollection.containerCollectAll`), it also
     sends the debug output to Datadog. Exclude the `daemon` OpenTelemetry Collector's container from the Datadog
     Agent's log collection for the time of the check, for example with
     `DD_CONTAINER_EXCLUDE_LOGS="kube_namespace:^<collectors-namespace>$"`, a space-separated list of regular
     expressions, in `spec.override.nodeAgent.env` of the `DatadogAgent`
     ([container discovery management](https://docs.datadoghq.com/containers/guide/container-discovery-management/)).
     When the variable is already set, append the expression to its list.
     Prefer this to a pod annotation set through the chart's values: in a dry run on 2026-12-14, with the OpenTelemetry
     Operator v0.162.0, an annotation removed from `collectors.daemon.podAnnotations` stayed in the template of the
     `daemon` DaemonSet. After the check, run
     `kubectl get daemonset <helm-release-name>-daemon-collector -o jsonpath='{.spec.template.metadata.annotations}'`
     and check that the temporary annotations are gone.
   - Remove the `debug` exporters, the extra pipeline, and the exclusions after the check.
4. **Datadog receipt:** find the same test data in Trace Explorer, Metrics Explorer, and Log Explorer as applicable.
   Check `service`, `env`, `version`, and expected semantic-convention attributes. For the logs that the OpenTelemetry
   Collectors tail, also check the `source` tag of each application and middleware: `source:otlp_log_ingestion`
   means that the `datadog.log.source` annotation or label of
   [C-03](#c-03-enrich-the-telemetry-with-the-resource-attributes-datadog-needs) is missing, and middleware logs under
   the service of an application mean that its `service.name` annotation is missing. This check applies to the DDOT
   Collector and to the upstream OpenTelemetry Collector alike. Only the indexed spans are
   searchable: a search by the `trace_id` of a log often finds nothing, so start from a span.
5. **Runtime metrics:** when enabled, find runtime-specific metric names in Datadog and record whether they traveled by
   OTLP or DogStatsD. Successful application metrics do not establish runtime metrics delivery.
6. **No duplicates:** confirm one expected trace tree per request, one copy of the marked log record, and the expected
   metric series and points. Check both OpenTelemetry Collector and Datadog Agent paths. To find the client spans that
   two instrumentations create for the same call, group the spans of each service by `operation_name` and
   `@otel.library.name` in Datadog, or by `component` for Java, whose spans have no `otel.library.name`
   ([S-13](#s-13-migrate-workloads-from-the-datadog-sdks)): for example, as many `http.client.request` spans as
   `okhttp.request` spans in a Java service means that an upstream OpenTelemetry library and the DDOT SDK Java agent
   both instrument OkHttp ([Inspect the existing setup](#1-inspect-the-existing-setup)).
7. **Workloads on an upstream OpenTelemetry SDK:** the Datadog SDK startup line `DATADOG TRACER CONFIGURATION` doesn't exist.
   Prove the activation with the SDK's own startup log or diagnostics, for example the version line of the upstream OpenTelemetry Java agent,
   or `OTEL_LOG_LEVEL=debug` for Node.js. Check that each process has one SDK, as
   [O-07](#o-07-use-the-upstream-opentelemetry-images-in-the-instrumentation-custom-resource) describes, that its
   effective environment has no `DD_*` variable, and that each service has APM RED metrics, from the Datadog
   connector ([C-02](#c-02-compute-apm-red-metrics-with-the-datadog-connector-before-any-sampling)) or from the
   `span_metrics` connector ([C-16](#c-16-compute-apm-red-metrics-with-the-span-metrics-connector-before-any-sampling)),
   depending on the OpenTelemetry Collector.
8. **Idempotence:** run the coding agent against the adapted repository again. It must report the setup as satisfied
   without changing dependencies, activation, global `TracerProvider`, `MeterProvider`, or `LoggerProvider`
   registration, exporter configuration, or deployment configuration.

Telemetry in Datadog doesn't prove that the application works. An idle application logs no errors. A broker that
refuses the application's user only shows when the application publishes, while its HTTP spans still arrive. Some
INFO lines of the Datadog SDKs contain words such as "Exception", for example `Started Exception Replay` in Java.
Observed in the Kubernetes dry runs of the `dd-apm` skills (2026-12): the baseline of an idle application missed a
RabbitMQ refusal in [datadog-labs/agent-skills#249][dd-apm-skills-249], and finding A-14 of
[datadog-labs/agent-skills#257][dd-apm-skills-257] covers the INFO lines.

For Kubernetes deployments, also verify:

1. **Rendered configuration:** run `helm template` with the deployment values, or
   `kubectl apply --dry-run=server`. Compare the result with [`examples/default/rendered/`][examples-rendered], or
   with [`upstream/examples/default/rendered/`][upstream-examples-rendered], for the `DD_INSTALL_FLOW=upstream`
   reference configuration.
2. **Runtime resources:** confirm that every OpenTelemetry Collector, OpenTelemetry Operator, Datadog Operator, and Datadog Agent
   component present in the selected architecture is healthy. A deployment without a Datadog Agent and manual
   instrumentation without the OpenTelemetry Operator are valid. Confirm that each instrumented pod has the SDK chosen for it, DDOT
   or upstream, and the effective `OTEL_*` environment, with the required `DD_*` variables for the DDOT SDKs only.

   ```sh
   kubectl get pods --namespace <collectors-namespace>
   kubectl get pods --namespace <Datadog Agent namespace>
   kubectl get pod <instrumented-pod> --namespace <namespace> -o yaml | grep -E 'image:|OTEL_|DD_'
   ```

3. **Platform data in Datadog:** for components present in the architecture, confirm that [Fleet
   Automation][dd-fleet-automation] lists the Datadog Agents and OpenTelemetry Collectors under the Kubernetes cluster name and that
   **OpenTelemetry Collector** dashboard shows no refused or failed telemetry. Confirm that the services appear in APM
   with their environment and Kubernetes tags. Fleet Automation entries and host tags are keyed on the hostname: after
   a reinstallation on the same hosts, such as a reset local cluster, they keep the earlier cluster name and tags, and
   a recreated cluster with the same name reports under the same `kube_cluster_name`. Count only the data after the
   creation of the cluster's `kube-system` namespace.

Record a result for every attempted application:

| Field | Required evidence |
|---|---|
| Source | Application revision, guide revision, fixture revision, and starting state |
| Versions | Runtime, operating system, architecture, SDK package or image digest, OpenTelemetry Collector, and Datadog Agent |
| Activation | Exact build and startup mechanism and evidence that it loaded |
| Configuration | Effective non-secret destination, protocol, enabled signals, resource identity, and whether application code or an injected SDK registers the `TracerProvider`, `MeterProvider`, and `LoggerProvider` and configures their exporters |
| Traces | OpenTelemetry Collector evidence, Datadog evidence, semantic attributes, and duplicate check |
| Application metrics | OpenTelemetry Collector evidence, Datadog evidence, temporality, and duplicate check |
| Application logs | OpenTelemetry Collector evidence, Datadog evidence, correlation, and duplicate check |
| Runtime metrics | Enabled state, transport, metric names, Datadog evidence, or explicit reason it was not enabled |
| Conflicts | Deliberate disables, secondary exporters, `TracerProvider`, `MeterProvider`, or `LoggerProvider` registration in application code, activation mechanisms, and preserved decisions |
| Outcome | `passed`, `failed`, `blocked`, or `untested`, with the reason |

A blocked or untested signal is not a pass. Limit the final claim to the recorded language, versions, runtime,
operating system, architecture, deployment type, and signals. See [TROUBLESHOOTING.md][troubleshooting] when telemetry
does not appear.

[install]: ../install
[install-script]: ../install
[host-profiler]: ./README.md#host-profiler-optional
[values]: ./values.yaml
[otel-resourcedetection-precedence]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/resourcedetectionprocessor/README.md#ordering
[dd-event-management]: https://docs.datadoghq.com/events/
[dd-agent-yaml]: ./datadog-agent.yaml
[dd-integrations]: https://docs.datadoghq.com/integrations/
[cert-manager]: https://cert-manager.io/
[kube-stack-upgrading]: https://github.com/open-telemetry/opentelemetry-helm-charts/blob/main/charts/opentelemetry-kube-stack/UPGRADING.md
[kube-stack-2596]: https://github.com/open-telemetry/opentelemetry-helm-charts/issues/2596
[dd-helm-chart]: https://github.com/DataDog/helm-charts/tree/main/charts/datadog
[helm-charts-3111]: https://github.com/DataDog/helm-charts/issues/3111
[helm-charts-3112]: https://github.com/DataDog/helm-charts/pull/3112
[helm-charts-3114]: https://github.com/DataDog/helm-charts/issues/3114
[helm-charts-3113]: https://github.com/DataDog/helm-charts/pull/3113
[helm-charts-3118]: https://github.com/DataDog/helm-charts/issues/3118
[helm-charts-3119]: https://github.com/DataDog/helm-charts/pull/3119
[examples-rendered]: ./examples/default/rendered/
[upstream-examples-rendered]: ../upstream/examples/default/rendered/
[troubleshooting]: ./TROUBLESHOOTING.md
[architecture]: ./assets/deployment-architecture-diagram_k8s_ddot-with-dd-agent.svg.png
[cluster-name]: https://github.com/DataDog/opentelemetry-examples/blob/main/guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/README.md#kubernetes-cluster-name-constraints
[dd-fleet-automation]: https://docs.datadoghq.com/agent/fleet_automation/
[dd-otel-extension-resource]: https://docs.datadoghq.com/opentelemetry/integrations/datadog_extension/
[dd-live-debugger-go]: https://docs.datadoghq.com/tracing/live_debugger/?prog_lang=go
[dd-ddi]: https://docs.datadoghq.com/tracing/trace_collection/dynamic_instrumentation/
[dd-dbm]: https://docs.datadoghq.com/database_monitoring/
[dd-dsm]: https://docs.datadoghq.com/data_streams/
[dd-dsm-setup]: https://docs.datadoghq.com/data_streams/setup/
[dd-dsm-kafka]: https://docs.datadoghq.com/data_streams/setup/technologies/kafka/#supported-kafka-deployments
[dd-dsm-rabbitmq]: https://docs.datadoghq.com/data_streams/setup/technologies/rabbitmq/
[dd-confluent-cloud]: https://docs.datadoghq.com/integrations/confluent_cloud/
[dd-amazon-msk-agent]: https://docs.datadoghq.com/integrations/amazon-kafka/
[spring-boot-structured-logging]: https://docs.spring.io/spring-boot/reference/features/logging.html#features.logging.structured
[dd-secrets-k8s-namespaces]: https://docs.datadoghq.com/agent/configuration/secrets-management/#example-reading-a-kubernetes-secret-across-namespaces
[dd-dbm-postgres]: https://docs.datadoghq.com/database_monitoring/setup_postgres/
[dd-dbm-mysql]: https://docs.datadoghq.com/database_monitoring/setup_mysql/
[dd-compatibility]: https://docs.datadoghq.com/tracing/trace_collection/compatibility/
[dd-aap]: https://docs.datadoghq.com/security/application_security/
[dd-iast]: https://docs.datadoghq.com/security/code_security/iast/
[dd-sca]: https://docs.datadoghq.com/security/code_security/software_composition_analysis/
[orchestrion]: https://github.com/DataDog/orchestrion
[orchestrion-936]: https://github.com/DataDog/orchestrion/issues/936
[dd-trace-js-11714]: https://github.com/DataDog/dd-trace-js/pull/11714
[dd-trace-py-22523]: https://github.com/DataDog/dd-trace-py/pull/22523
[dd-trace-rb-6807]: https://github.com/DataDog/dd-trace-rb/pull/6807
[dd-trace-rb-2-50-0]: https://github.com/DataDog/dd-trace-rb/releases/tag/v2.50.0
[dd-operator-3521]: https://github.com/DataDog/datadog-operator/issues/3521
[dd-agent-57314]: https://github.com/DataDog/datadog-agent/issues/57314
[otel-operator-sdk-go]: https://github.com/open-telemetry/opentelemetry-operator/blob/v0.159.0/internal/instrumentation/sdk.go
[dd-correlate-metrics-traces]: https://docs.datadoghq.com/opentelemetry/correlate/metrics_and_traces/
[dd-docker-agent]: https://docs.datadoghq.com/containers/docker/
[dd-docker-logs]: https://docs.datadoghq.com/containers/docker/log/
[dd-docker-metrics-correlate]: https://docs.datadoghq.com/opentelemetry/integrations/docker_metrics/#correlate-traces-with-container-metrics
[dd-k8s-otel]: https://docs.datadoghq.com/containers/kubernetes/opentelemetry/
[dd-collector-k8s-manifest]: https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/?tab=kubernetesmanifestreference#2-configure-and-deploy-the-collector
[dd-unified-service-tagging]: https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/?tab=kubernetes#configuration
[otel-semconv-k8s-attributes]: https://opentelemetry.io/docs/specs/semconv/non-normative/k8s-attributes/
[otel-operator-resource-attributes]: https://github.com/open-telemetry/opentelemetry-operator/blob/v0.159.0/docs/auto-instrumentation/resource-attributes.md#priority-for-setting-resource-attributes
[otel-semconv-v1-22-0]: https://github.com/open-telemetry/semantic-conventions/releases/tag/v1.22.0
[otel-k8sattributes-semconv]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/k8sattributesprocessor/README.md#semantic-conventions-compatibility
[otel-helm-charts-2538]: https://github.com/open-telemetry/opentelemetry-helm-charts/issues/2538
[dd-hostname-mapping]: https://docs.datadoghq.com/opentelemetry/mapping/hostname/?tab=datadogexporter
[dd-log-integration-pipelines]: https://docs.datadoghq.com/logs/log_configuration/pipelines/?tab=source#integration-pipelines
[dd-collector-setup]: https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/
[dd-datadog-exporter]: https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/datadog_exporter/
[dd-span-metrics-connector]: https://docs.datadoghq.com/opentelemetry/setup/collector_exporter/#span-metrics-connector
[dd-otlp-intake]: https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/
[dd-otlp-intake-traces]: https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/traces/
[dd-otlp-intake-metrics]: https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/
[dd-otlp-hostname-tagging]: https://docs.datadoghq.com/opentelemetry/config/hostname_tagging/#opentelemetry-collector-exporting-to-datadog-over-otlp
[dd-ingestion-mechanisms]: https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_mechanisms/
[nginx-datadog-sample-rate]: https://github.com/DataDog/nginx-datadog/blob/v1.31.0/doc/configuration.md#datadog_sample_rate
[dd-otel-trace-metrics]: https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/
[dd-otel-compatibility-upstream]: https://docs.datadoghq.com/opentelemetry/compatibility/?otel_sdk=upstream_otel_sdk&otel_destination=upstream_otel_collector
[dd-otel-correlate-logs]: https://docs.datadoghq.com/opentelemetry/correlate/logs_and_traces/
[dd-otel-trace-context-propagation]: https://docs.datadoghq.com/opentelemetry/reference/trace_context_propagation/
[dd-unified-service-tagging-otel]: https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/#opentelemetry
[dd-otel-env]: https://docs.datadoghq.com/opentelemetry/config/environment_variable_support/
[dd-otel-api]: https://docs.datadoghq.com/opentelemetry/instrument/dd_sdks/api_support/
[dd-otlp-export]: https://docs.datadoghq.com/opentelemetry/instrument/dd_sdks/otlp_trace_export/
[dd-profiler]: https://docs.datadoghq.com/profiler/
[dd-ust-docker]: https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/?tab=docker
[otel-java-supported-libraries]: https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/docs/supported-libraries.md
[otel-js-winston]: https://github.com/open-telemetry/opentelemetry-js-contrib/tree/main/packages/instrumentation-winston#log-sending
[otel-js-pino]: https://github.com/open-telemetry/opentelemetry-js-contrib/tree/main/packages/instrumentation-pino#log-sending
[otel-js-bunyan]: https://github.com/open-telemetry/opentelemetry-js-contrib/tree/main/packages/instrumentation-bunyan#log-sending
[otel-spring-starter-sdk-config]: https://opentelemetry.io/docs/zero-code/java/spring-boot-starter/sdk-configuration/
[dd-ssi-docker]: https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/single-step-apm/docker/
[otel-otlphttp-exporter]: https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/otlphttpexporter
[dd-api-validate]: https://docs.datadoghq.com/api/latest/authentication/#validate-api-key
[docker-compose-merge]: https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/
[docker-json-file]: https://docs.docker.com/engine/logging/drivers/json-file/
[retail-store-compose-dry-run]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/42edb388e3af3125f004ffa014d6c092f9c0591a/src/app/otel-collector-config.yml
[retail-store-k8s-dry-run]: https://github.com/cyrille-leclerc/retail-store-sample-app/pull/1
[retail-store-k8s-dry-run-2]: https://github.com/cyrille-leclerc/retail-store-sample-app/pull/2
[retail-store-k8s-dry-run-3]: https://github.com/cyrille-leclerc/retail-store-sample-app/pull/3
[retail-store-compose-dry-run-7]: https://github.com/cyrille-leclerc/retail-store-sample-app/pull/7
[retail-store-compose-findings]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/8222789a3eb296258e389aca531707c371032859/zz-migration-debug-output/skill-findings.md
[retail-store-assert-traces]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/8222789a3eb296258e389aca531707c371032859/src/e2e/scripts/assert-traces.sh
[dd-agent-logs-pipeline]: https://github.com/DataDog/integrations-core/blob/master/datadog_cluster_agent/assets/logs/agent.yaml
[storedog-k8s-dry-run-2]: https://github.com/cyrille-leclerc/storedog/pull/2
[dd-apm-skills-249]: https://github.com/datadog-labs/agent-skills/pull/249
[dd-apm-skills-257]: https://github.com/datadog-labs/agent-skills/pull/257
[storedog-dry-run-7]: https://github.com/cyrille-leclerc/storedog/pull/7
[retail-store-compose-apm]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/db1449d0e6f90b07e99b8590eaf0d11a989d32ae/out/compose/snapshot/datadog-apm.md
[retail-store-stats-before]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/8222789a3eb296258e389aca531707c371032859/zz-migration-debug-output/before/docker-stats.txt
[retail-store-stats-after]: https://github.com/cyrille-leclerc/retail-store-sample-app/blob/8222789a3eb296258e389aca531707c371032859/zz-migration-debug-output/after/docker-stats.txt
[dd-java-config]: https://docs.datadoghq.com/tracing/trace_collection/library_config/java/
[dd-java-otel-env-config]: https://github.com/DataDog/dd-trace-java/blob/v1.69.1/utils/config-utils/src/main/java/datadog/trace/bootstrap/config/provider/OtelEnvironmentConfigSource.java
[dd-otlp-ingest]: https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/?tab=kubernetesoperator
[dd-ddot-collector-agent]: https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/install/kubernetes_daemonset/
[dd-ddot-sdks]: https://docs.datadoghq.com/opentelemetry/instrument/ddot_sdks/
[dd-agents-collector]: https://docs.datadoghq.com/opentelemetry/setup/agent/#agents-collector
[dd-full-host-profiler]: https://docs.datadoghq.com/profiler/enabling/full_host/
[dd-ddot-collector]: https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/
[otel-collector-install]: https://opentelemetry.io/docs/collector/install/
[dd-ddot-collector-components]: https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/#included-components
[dd-ddot-collector-custom-components]: https://docs.datadoghq.com/opentelemetry/setup/ddot_collector/custom_components/
[dd-otlp-ingest-setup]: https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest_in_the_agent/
[dd-container-discovery]: https://docs.datadoghq.com/containers/guide/container-discovery-management/
[dd-apm-usage-metrics]: https://docs.datadoghq.com/tracing/trace_pipeline/metrics/#ingested-spans-volume
[dd-trace-metrics]: https://docs.datadoghq.com/tracing/metrics/metrics_namespace/
[dd-trace-java-appsec-config]: https://github.com/DataDog/dd-trace-java/blob/v1.70.0/dd-java-agent/appsec/src/main/java/com/datadog/appsec/config/AppSecConfigServiceImpl.java
[dd-trace-java-telemetry-router]: https://github.com/DataDog/dd-trace-java/blob/v1.70.0/telemetry/src/main/java/datadog/telemetry/TelemetryRouter.java
[dd-ingestion-controls]: https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/#traffic-breakdown
[dd-k8s-tags]: https://docs.datadoghq.com/containers/kubernetes/tag/
[otel-collector-chart]: https://github.com/open-telemetry/opentelemetry-helm-charts/tree/main/charts/opentelemetry-collector
[otel-operator-chart]: https://github.com/open-telemetry/opentelemetry-helm-charts/tree/opentelemetry-operator-0.132.0/charts/opentelemetry-operator
[otel-ocb]: https://opentelemetry.io/docs/collector/extend/ocb/
[otel-k8sattributes-rbac]: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/k8sattributesprocessor#role-based-access-control
[otel-k8sattributes-annotations]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/main/processor/k8sattributesprocessor/README.md#configuring-recommended-resource-attributes
[dd-infraattributes]: https://github.com/DataDog/datadog-agent/blob/main/comp/otelcol/otlp/components/processor/infraattributesprocessor/README.md
[dd-infraattributes-source]: https://github.com/DataDog/datadog-agent/blob/7.87.0/comp/otelcol/otlp/components/processor/infraattributesprocessor/common.go
[dd-operator-otel-default-config]: https://github.com/DataDog/datadog-operator/blob/main/internal/controller/datadogagent/feature/otelcollector/defaultconfig/defaultconfig.go
[ddot-converter]: https://github.com/DataDog/datadog-agent/blob/main/comp/otelcol/converter/README.md
[ddot-converter-defaults]: https://github.com/DataDog/datadog-agent/blob/7.87.0/pkg/config/setup/generatedsettings/all_settings.go
[ddot-manifest]: https://github.com/DataDog/datadog-agent/blob/7.87.0/comp/otelcol/collector-contrib/impl/manifest.yaml
[otel-deltatocumulative]: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/deltatocumulativeprocessor
[otel-filter-processor]: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor
[otel-filelog-receiver]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/receiver/filelogreceiver/README.md
[otel-filelog-rotation]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/receiver/filelogreceiver/README.md#log-rotation
[dd-otel-integrations]: https://docs.datadoghq.com/opentelemetry/integrations/
[dd-otel-postgresql]: https://docs.datadoghq.com/opentelemetry/integrations/postgres_metrics/
[dd-otel-mysql]: https://docs.datadoghq.com/opentelemetry/integrations/mysql_metrics/
[dd-otel-sqlserver]: https://docs.datadoghq.com/opentelemetry/integrations/sqlserver_metrics/
[dd-otel-mongodb]: https://docs.datadoghq.com/opentelemetry/integrations/mongodb_metrics/
[dd-otel-redis]: https://docs.datadoghq.com/opentelemetry/integrations/redis_metrics/
[dd-otel-rabbitmq]: https://docs.datadoghq.com/opentelemetry/integrations/rabbitmq_metrics/
[dd-otel-kafka]: https://docs.datadoghq.com/opentelemetry/integrations/kafka_metrics/
[dd-otel-nginx]: https://docs.datadoghq.com/opentelemetry/integrations/nginx_metrics/
[dd-otel-apache]: https://docs.datadoghq.com/opentelemetry/integrations/apache_metrics/
[dd-otel-haproxy]: https://docs.datadoghq.com/opentelemetry/integrations/haproxy_metrics/
[otel-receiver-creator]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/receiver/receivercreator/README.md#container
[otel-receiver-creator-hints]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.166.0/receiver/receivercreator/README.md#generate-receiver-configurations-from-provided-hints
[otel-receiver-creator-discovery]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.166.0/receiver/receivercreator/discovery.go
[otel-nginx-receiver]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.166.0/receiver/nginxreceiver/README.md
[nginx-otel-module]: https://nginx.org/en/docs/ngx_otel_module.html
[nginx-docker-image]: https://hub.docker.com/_/nginx
[otel-ruby-rails-compat]: https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/opentelemetry-instrumentation-rails/v0.38.0/instrumentation/rails/README.md#version-compatibility
[otel-ruby-rails-min]: https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/opentelemetry-instrumentation-rails/v0.38.0/instrumentation/rails/lib/opentelemetry/instrumentation/rails/instrumentation.rb
[otel-ruby-rack-middleware]: https://github.com/open-telemetry/opentelemetry-ruby-contrib/blob/opentelemetry-instrumentation-rack/v0.28.2/instrumentation/rack/lib/opentelemetry/instrumentation/rack/instrumentation.rb
[dd-sci-otel]: https://docs.datadoghq.com/source_code/service-mapping/opentelemetry/
[otel-docker-observer-endpoint]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/extension/observer/dockerobserver/extension.go
[otel-receiver-creator-attributes]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/receiver/receivercreator/README.md#configuration
[otel-filter-processor-v0163]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/processor/filterprocessor/README.md
[otel-transform-processor-v0163]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/processor/transformprocessor/README.md
[otel-ottl-replace-pattern]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/pkg/ottl/ottlfuncs/README.md#replace_pattern
[dd-container-collect-all]: https://docs.datadoghq.com/containers/troubleshooting/log-collection/#container-collect-all-configuration
[dd-advanced-log-collection]: https://docs.datadoghq.com/agent/logs/advanced_log_collection/
[otel-container-operator]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/pkg/stanza/docs/operators/container.md
[moby-log-copier]: https://github.com/moby/moby/blob/4482047ac39859189faa845c8227dad824b88724/daemon/logger/copier.go
[moby-jsonfilelog]: https://github.com/moby/moby/blob/4482047ac39859189faa845c8227dad824b88724/daemon/logger/jsonfilelog/jsonfilelog.go
[otel-recombine-operator]: https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.163.0/pkg/stanza/docs/operators/recombine.md
[otel-aws-sdk-autoconfigure]: https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library-autoconfigure/README.md
[otel-aws-sdk-library]: https://github.com/open-telemetry/opentelemetry-java-instrumentation/blob/main/instrumentation/aws-sdk/aws-sdk-2.2/library/README.md
[ddot-exporter-hostname]: https://github.com/DataDog/datadog-agent/blob/7.87.0/comp/otelcol/otlp/components/exporter/datadogexporter/factory.go
[dd-trace-context-propagation]: https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/
[dd-runtime-metrics]: https://docs.datadoghq.com/tracing/metrics/runtime_metrics/
[dd-otel-runtime-metrics]: https://docs.datadoghq.com/opentelemetry/integrations/runtime_metrics/
[dd-metric-types]: https://docs.datadoghq.com/metrics/types/
[dd-otlp-metric-types]: https://docs.datadoghq.com/opentelemetry/reference/otlp_metric_types/
[dd-deployment-tracking]: https://docs.datadoghq.com/tracing/services/deployment_tracking/
[otel-go]: https://opentelemetry.io/docs/languages/go/
[otel-sdk-env-vars]: https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/
[otel-go-autoexport]: https://pkg.go.dev/go.opentelemetry.io/contrib/exporters/autoexport
[otel-go-autoprop]: https://pkg.go.dev/go.opentelemetry.io/contrib/propagators/autoprop
[k8s-dependent-env-vars]: https://kubernetes.io/docs/tasks/inject-data-application/define-interdependent-environment-variables/
[dd-agent-network]: https://docs.datadoghq.com/agent/configuration/network/#open-ports
[dd-trace-go-5407]: https://github.com/DataDog/dd-trace-go/pull/5407
[dotnet-setup]: https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/dotnet-core/
[go-setup]: https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/go/
[java-setup]: https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/java/?tab=wget
[node-setup]: https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/nodejs/
[python-setup]: https://docs.datadoghq.com/tracing/trace_collection/dd_libraries/python/
[dd-python-config]: https://docs.datadoghq.com/tracing/trace_collection/library_config/python/#registry-trace_sampling
