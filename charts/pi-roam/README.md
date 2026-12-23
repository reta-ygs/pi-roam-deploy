# Pi Roam Helm chart

The default release runs one Roam server on pod loopback at `127.0.0.1:8799`
with a retained home PVC. Updates use `Recreate` and interrupt sessions. There
is no Service, Ingress, proxy or plugin installer by default.

## OCI dependency

A wrapper chart (including one managed by Fleet) can declare this dependency
in `Chart.yaml` and put the values below under `pi-roam:` in its values file:

```yaml
dependencies:
  - name: pi-roam
    version: "0.2.0"
    repository: oci://ghcr.io/reta-ygs/charts
```

After a push to `main`, CI tests the packaged chart and publishes missing
versions at `ghcr.io/reta-ygs/charts/pi-roam:<version>`. It does not overwrite
an existing version. Increment `Chart.yaml`'s version for chart changes, even
when the Roam build is unchanged. Check that the consumer can pull the chart
and images separately; a public repository does not make GHCR packages public.

## Existing installations

Stop the previous writer and reconcile release ownership before switching
controllers. Back up the entire home securely and test restoration first.
Compare the rendered Deployment name, immutable selector, pod labels, image
and claim with the current workload. Matching names alone does not transfer
Helm ownership. Never let two servers use the same home.

```yaml
deploymentName: existing-server
selectorLabels:
  app: example
podLabels:
  component: server
storage:
  existingClaim: existing-home
image:
  digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
resources:
  requests:
    cpu: 100m
extraEnv:
  - name: SAMPLE_SETTING
    valueFrom:
      secretKeyRef:
        name: example-settings
        key: setting
```

- `deploymentName` is exact; the default is `<release>-roam`. A nonempty
  `selectorLabels` replaces the default match labels. The pod gets every
  selector label plus `podLabels`; conflicting values fail rendering.
- `storage.existingClaim` suppresses PVC creation. Otherwise the chart creates
  `<release>-roam-home` with `storage.size` (default `10Gi`) and optional
  `storage.storageClassName`. Use a home writable by UID/GID 1000. Prepare
  restored roots with GID 1000 and mode 2770 so `OnRootMismatch` can avoid
  recursive permission changes. Verify the storage driver preserves private
  vault modes and ownership before rollout.
- Replace all example digests with verified SHA-256 digests. `image.digest`
  overrides `image.tag` for `image.repository`; without either, the chart
  uses its appVersion as the tag.
- `resources` and `extraEnv` apply only to Roam. Use unique environment names
  with string `value` or `valueFrom`. The chart reserves `HOME`, `XDG_CONFIG_HOME`
  and `PI_ROAM_PI_DIRS`. Keep credentials out of values. Service links and
  automatic service account token mounting are disabled for the whole pod.

## Plugins

**Before enabling any plugin, inspect the entire per-instance plugins directory.**
A nonempty `plugins` list masks **all** entries at
`/home/roam/.config/pi/server/default/plugins`, including dangling links and
plugins not listed here. Ensure the directory and its ancestors are real
directories, not symlinks, and the instance configuration directory is writable
by UID 1000. For `storage.existingClaim`, prepare those directories before use;
no init container mounts that claim. For a chart-managed home only, the trusted
Roam image creates the directory hierarchy as UID 1000 before the first plugin
mount. Plugin installers never mount the home, edit its links or copy files into it.
The overlay does not hide sibling configuration, persistent data or the shared
`~/.config/pi/plugins` directory. Returning to `plugins: []` reveals the old
entries again, including any broken links.

`initResources` sets the Kubernetes resource requests and limits on both the
directory setup container and every plugin installer, separately from Roam.

```yaml
initResources:
  requests:
    cpu: 20m
    memory: 32Mi
  limits:
    memory: 128Mi
plugins:
  - name: example.notes
    image: registry.example/plugins/notes@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
```

Use unique, dot-separated kebab-case names, not paths. A non-root setup
container uses the unchanged Roam image's `mkdir` to create private directories
on temporary volumes; Roam rejects world-writable plugin roots. Each installer
then runs its image's default entrypoint as UID/GID 1000 with a read-only root
and only its own `emptyDir` subdirectory mounted writable at `/out`. Write
`/out/plugin.json` and the other installable files **directly** there, not
under an extra directory. Include dependencies, keep files self-contained
and not world-writable, and tolerate retries. Roam sees the result read-only
as `plugins/<name>/plugin.json` and its siblings. Only use trusted images:
although installers do not receive Roam's environment, loaded plugins run as
trusted application code. Check Roam's plugin policy and loading results
separately from server readiness.

## Optional proxy

```yaml
proxy:
  enabled: true
  image: registry.example/proxy@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc
  configMapName: example-proxy
  port: 8081
  portName: access
  resources:
    limits:
      memory: 128Mi
```

Supply a Caddy-compatible image with `caddy` on PATH and an existing ConfigMap
with a `Caddyfile` key. Configure the listener in that file to match `port`
(default 8081, unprivileged and distinct from 8799) and forward to loopback.
The named TCP readiness probe checks the pod port, not a hostname or access
policy. The chart does not generate routing or access controls. Secure the
listener and restrict network access **before** enabling it: a pod IP can be
reachable even without a Service. Roll the pod when changing the ConfigMap.

The proxy runs as UID/GID 1000 with a read-only root, its own ephemeral
`/config` and `/data` as `XDG_CONFIG_HOME` and `XDG_DATA_HOME`, and a read-only
`/etc/caddy/Caddyfile`. It shares the
pod network, not Roam's home, temporary directory or environment. Use a
trusted proxy image and configuration and never put credentials in a ConfigMap.
