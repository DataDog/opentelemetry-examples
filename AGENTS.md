# Documentation guidelines

These rules apply to Markdown documentation in this repository, including READMEs and files under `guides/`.

- Follow the [Google developer documentation style guide](https://developers.google.com/style) and the [Google Technical Writing](https://developers.google.com/tech-writing) guidelines.
- Follow the [Federal Plain Language Guidelines](https://digital.gov/guides/plain-language).
- Don't group items in threes for rhythm.
- State claims directly. Avoid negative parallelisms such as "X, not Y", "not X but Y", "it's not just X, it's Y", and "not only X but also Y". For example, rewrite "This is a configuration change, not a code change." as "This change only touches configuration."
- Name each Java agent: "DDOT SDK Java agent", "upstream OpenTelemetry Java agent", or "Datadog `dd-trace-java` agent". Don't write `the Java agent`, `the OpenTelemetry Java agent`, or `agent` alone for a Java agent: readers can't tell which one it is, and "agent" alone reads as the Datadog Agent. Generic mentions, such as "a Java agent" or "two Java agents", are fine. The `-javaagent` JVM option and file names, such as `dd-java-agent.jar`, stay as they are.
- Name the Datadog Agent and the OpenTelemetry Collector in full: write "Datadog Agent", never `Agent` or `agent` alone, and "OpenTelemetry Collector", never `Collector` or `collector` alone, also in compounds such as "the daemon OpenTelemetry Collector". When a statement applies to one version of the OpenTelemetry Collector only, write "DDOT Collector" or "upstream OpenTelemetry Collector". For the `otel/opentelemetry-collector-contrib` image, write "OpenTelemetry Collector Contrib" or "upstream OpenTelemetry Collector Contrib": "Contrib" already means the upstream version, so "upstream" is optional. Never write `Contrib` or `Collector Contrib` alone. A short name is ambiguous: "agent" can be the Datadog Agent or a Java agent, and "collector" can be the DDOT Collector or the upstream OpenTelemetry Collector. Component, file, and key names stay as they are, such as `datadog/exporter`, `otel-agent`, and `collectors.daemon`. This rule also applies to comments in configuration files and to pull request descriptions.
- Write "APM RED metrics" or "RED metrics" for the request rate, error rate, and duration metrics of each service and operation, never "trace metrics" or "APM stats". The name describes what the metrics measure: traces are only one way to compute them, and a component can compute them without traces. On first use in a file, define the term and say that the Datadog documentation calls these metrics trace metrics, so that readers can find them. Metric names, such as `trace.*`, component names, such as `span_metrics`, and the titles of linked pages stay as they are.
- Write "DDOT" for the group of Datadog OpenTelemetry components, or "Datadog OpenTelemetry (DDOT)" at first mention, never "DDOT Suite", "DDOT Ecosystem", or "DDOT Family". Use bare "DDOT" only for the group: name each component in full, "DDOT Collector", "DDOT SDKs", or "DDOT Full-Host Profiler". File names and stable IDs stay as they are.
- Name each APM SDK: "Datadog SDK" for the `dd-trace-*` libraries with Datadog semantics and protocols, "DDOT SDK" for Datadog's version of the OpenTelemetry SDKs, which uses OpenTelemetry semantics and OTLP, and "upstream OpenTelemetry SDK" for the SDKs of the OpenTelemetry project. Never write "Datadog APM SDK", or "OTel SDK" or "OpenTelemetry SDK" without a qualifier when the text means one of them. Don't qualify a DDOT SDK with a mode, such as "OpenTelemetry mode" or "default mode": contrast the SDKs instead, for example "move a workload from the Datadog SDK to the DDOT SDK". Write that a DDOT SDK exports OTLP, never that a Datadog SDK does.
- Name each Kubernetes operator in full: "OpenTelemetry Operator" or "Datadog Operator", never "Operator" or "the operator" alone, because several operators run in the same Kubernetes cluster. "Upstream OpenTelemetry Operator" is fine, and so are generic plurals, such as "Kubernetes operators". Also say whose admission webhook you mean, such as "the OpenTelemetry Operator's admission webhook" or "the Datadog Cluster Agent's Admission Controller".
- Write "OpenTelemetry Kube Stack Helm chart", or `opentelemetry-kube-stack` in code format, never "Kube Stack chart", "kube-stack chart", or "kube-stack" alone: readers can confuse them with the Prometheus Community `kube-prometheus-stack` Helm chart. After the full name, "the chart" is fine. Folder names, such as `opentelemetry-kube-stack/`, stay as they are.
- Qualify "operation" and "resource", which Datadog APM and OpenTelemetry both use for different things. Write "Datadog APM operation name", such as `servlet.request`, or "OpenTelemetry span name". Write "Datadog APM resource", such as `GET /users/{id}`, "OpenTelemetry resource" or "resource attributes", such as `service.name`, or "Kubernetes resource", such as an `Instrumentation` custom resource. Code, facets, and attribute names, such as `operation_name`, `resource_name`, and `db.operation.name`, stay as they are.
- Write "Full-Host Profiler", with the hyphen, as on its [documentation page](https://docs.datadoghq.com/profiler/enabling/full_host/), and "DDOT Full-Host Profiler" next to the other DDOT components. Never write "DDOT Host Profiler".
- Never write "pure OpenTelemetry" or "pure OTel": it suggests that other setups aren't pure. Describe compliance instead, such as "complies with OpenTelemetry", "follows the OpenTelemetry semantic conventions", "standard OTLP", or "standard OpenTelemetry configuration".
- Link to public sources only. When a public issue or pull request tracks a problem, for example on GitHub, link to it. When only an internal Datadog issue tracks it, such as a Jira issue, write its identifier, for example "OTEL-3509", and don't link to `datadoghq.atlassian.net` or to another private system: readers outside Datadog, and coding agents, can't open these links. This rule also applies to comments in configuration files, such as `values.yaml.tmpl`, and to pull request descriptions.
- When another source already documents a topic, link to it. Sources to link include the [OpenTelemetry documentation](https://opentelemetry.io/docs/), the [OpenTelemetry Helm charts documentation](https://github.com/open-telemetry/opentelemetry-helm-charts), and the [Datadog documentation](https://docs.datadoghq.com/).
- Cover each topic in one file in this repository. Link to that file from other files.
- Refer to configuration that exists in this repository by file and key path, for example "`collectors.daemon.config.exporters` in `values.yaml`". Don't copy it into code blocks or link to line numbers.

## Content that coding agents read

Coding agents read the Markdown files under `guides/kubernetes/configuration/opentelemetry-kube-stack/`, such as
`ddot/ADAPT-EXISTING-CONFIG.md`, to install the OpenTelemetry Kube Stack Helm chart and DDOT, and to adapt existing
setups. A coding agent often reads one file only,
doesn't follow links, or only gets a summary of a linked page. In these files, the following rules replace the last
three rules above:

- Keep in the file everything that a coding agent needs to apply an instruction, even when another file of this
  repository or another source already documents it. Also link to that source, for the details.
- Copy the configuration that an instruction requires into code blocks, and also name its file and key path in this
  repository. Don't link to line numbers.
- Don't remove content from these files to deduplicate it, and don't replace it with a link.
- Write the content so that coding agents can maintain it: check it and update it when its sources change. Coding
  agents, more than people, do this maintenance. Next to each copied fact, configuration, version, or workaround, keep
  the reference to its source: the documentation page, the issue or pull request, or the release notes. Prefer a
  public issue, and cite an internal Jira issue by its identifier only, as the rule on public sources above says. A
  coding agent can then check each source without searching for it. For a workaround, also say what to remove once the issue is
  fixed. Update the content when a source changes, for example when an issue is closed or a new version is released.

The other rules above still apply to these files.

### Snippets and their sources

In the files that coding agents read:

- **Make snippets complete for the rule.** A snippet can be long when the rule needs it, for example the full `env` list of a container. Show it as a fragment to merge into existing configuration, and still don't copy whole files.
- **Mark the source of each snippet** that comes from a file of this repository, with a `snippet-source` comment on the line right before its code fence, and state that the files win when a snippet and its source disagree. Use one comment per source node:

  ```markdown
  <!-- snippet-source: file=guides/kubernetes/configuration/opentelemetry-kube-stack/ddot/values.yaml path=.instrumentation.env mode=subset sha=d743bf605b4b -->
  ```

  - `file` is relative to the repository root, and `path` selects the quoted node in a yq-like syntax, such as `.defaultCRConfig.config.processors["resource_detection/env"]` or `.instrumentation.env[name=OTEL_EXPORTER_OTLP_PROTOCOL]`. Point to the smallest node the snippet quotes. Add `snippet-path` when the snippet wraps the node in other keys.
  - `mode` is `exact` when the snippet equals the node, `subset` when it shows only some of its keys or list items, and `adapted` when it rewrites the node, for example the raw Collector configuration behind a chart preset. Placeholders such as `<CLUSTER_NAME>` match any value.
  - `sha` is a hash of the source node at the last review of the snippet. Don't write it by hand: `make check-doc-snippets ARGS=--update-hashes` stores it, and doesn't store it for a snippet that doesn't match its source.
- **Show the raw configuration behind chart presets.** When a rule relies on a preset of the OpenTelemetry Kube Stack Helm chart, such as `presets.kubernetesAttributes`, also show the Collector configuration it produces, for readers who don't use the chart.
- **Update snippets with their source.** Don't add comments about the guides to the source files. Run these commands in `guides/kubernetes/configuration/opentelemetry-kube-stack/`:
  - Before changing a source file, list the snippets that quote it with `make doc-snippets-for FILE=<file>`, for example `FILE=values.yaml.tmpl`.
  - After changing it, run `make check-doc-snippets`. CI runs the same check, which fails when a snippet no longer matches its source, and when a quoted node changed since the last review of its snippet. Review the reported snippets, update them in the same change, then store the new hashes with `make check-doc-snippets ARGS=--update-hashes`.

### Writing rules for coding agents

In the files that coding agents read:

- **Spell out exact names and values.** Write environment variables, resource attributes, and configuration keys in full, in code format. When a setting accepts a fixed set of values, list the other supported values next to the example value, for example "`DD_DBM_PROPAGATION_MODE=service` (other supported values: `full`, `disabled`)".
- **State version requirements as minimums,** for example "`v2.12.0` or later". Agents take the pinned image versions from `values.yaml` and `datadog-agent.yaml`, which change more often than the guides.
- **Use placeholders such as `<CLUSTER_NAME>`** for values the reader must provide. Never show real keys or secrets.
- **Link to files of this repository with absolute URLs,** such as `https://raw.githubusercontent.com/DataDog/opentelemetry-examples/main/...`, so that an agent that only fetched the guide can open them.
- **Give a way to verify each rule,** such as a `kubectl` command or what to look for in Datadog.

## Skills that read the guide

The `dd-apm` skills of [datadog-labs/agent-skills](https://github.com/datadog-labs/agent-skills), in `dd-apm/k8s-otel/`,
read `ddot/ADAPT-EXISTING-CONFIG.md` and `ddot/INSTALL.md` at a pinned revision, `GUIDE_REV`. They extract sections by
their exact `##` and `###` headings, and cite rules by ID, such as `C-14`. When you change these files:

- Keep the rule IDs stable. Give a new rule the next free ID of its section, and leave the ID of a removed rule unused.
- Keep the headings stable. When you rename or remove one, say so in the pull request description, so that the skills'
  maintainers update their references at the next `GUIDE_REV` bump.
- Skill content that waits on a pull request of this repository names it, for example "remove when `GUIDE_REV`
  includes DataDog/opentelemetry-examples#592". `tools/check-k8s-otel-guide.sh` in datadog-labs/agent-skills checks
  the headings and rule IDs that the skills cite at a revision, and lists the pull requests that the revision includes.

## Terminology

- **DDOT SDK:** write "DDOT SDK", for example "the DDOT SDK for Java". Never write "Datadog OpenTelemetry SDK", which readers can confuse with the upstream OpenTelemetry SDKs or with the Datadog SDKs. At the first mention in a file, describe the DDOT SDKs as "Datadog's version of the OpenTelemetry APM SDKs".
- **Version and distribution:** describe the DDOT SDKs as Datadog's "version" of the OpenTelemetry APM SDKs, never as a "distribution". Keep "distribution" for the Datadog host profiler, Datadog's distribution of the OpenTelemetry eBPF profiler.
- **OpenTelemetry SDK and OpenTelemetry Collector:** always say which version you mean, because the guidance sometimes differs between them:
  - the upstream version, from the OpenTelemetry project: "upstream OpenTelemetry SDK", for example "the upstream OpenTelemetry SDK for Go", or "upstream OpenTelemetry Collector";
  - the DDOT version: "DDOT SDK" or "DDOT Collector";
  - either of them: say so, for example "any OpenTelemetry SDK, upstream or DDOT".

  When a text uses "OpenTelemetry SDK" or "OpenTelemetry Collector" without a qualifier, read it as the upstream version.
- **Datadog SDK:** "Datadog SDK" means the `dd-trace-*` libraries used without the DDOT SDK configuration. Write "Datadog SDK", never "Datadog APM SDK". Name the three kinds of SDK as "Datadog SDK", "DDOT SDK", and "upstream OpenTelemetry SDK", and don't describe them as modes, such as "default mode" or "OpenTelemetry mode".
- **OpenTelemetry Kube Stack Helm chart:** write "OpenTelemetry Kube Stack Helm chart", or `opentelemetry-kube-stack` in code format, at least at the first mention in a section. Never write "kube-stack chart" or "kube-stack preset", which readers can confuse with the Prometheus Community [`kube-prometheus-stack`](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack) chart. After the full name, "the chart" is fine. Directory and file names such as `opentelemetry-kube-stack/` stay as they are.
- **Java agents:** never write "agent" alone for a Java agent loaded with `-javaagent`, which readers can confuse with the Datadog Agent. Say which one, for example "DDOT SDK Java agent", "Datadog `dd-trace-java` agent" or `dd-java-agent`, and "upstream OpenTelemetry SDK Java agent". The `-javaagent` JVM option and file names such as `dd-java-agent.jar` stay as they are.

# Generated files

Some files in this repository are generated. Edit their source, then regenerate them. CI fails when a generated file
differs from its source.

- `upstream/values.yaml` and `ddot/values.yaml` in `guides/kubernetes/configuration/opentelemetry-kube-stack/` are
  generated from `values.yaml.tmpl` in the same folder. Edit `values.yaml.tmpl`, then run `make generate` in that
  folder. It regenerates both values files and the rendered examples under `upstream/examples/` and `ddot/examples/`.
