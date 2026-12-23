# pi-roam-deploy

Unofficial packaging of [Pi Roam](https://pi.dev/roam) for Linux amd64 and arm64.
This is a single installation, not a multi-tenant service. Use a separate home
volume, execution environment and access boundary per trust domain.

## Kubernetes

From the repository root, with Helm and a default StorageClass:

```sh
helm upgrade --install demo charts/pi-roam --namespace demo --create-namespace
kubectl -n demo rollout status deploy/demo-roam
kubectl -n demo port-forward --address 127.0.0.1 deploy/demo-roam 8799:8799
```

With the port forward running, use a second, private terminal to request the
owner link from the running server:

```sh
kubectl -n demo exec deploy/demo-roam -- sh -ec 'pi-roam status >/dev/null && pi-roam'
```

Open the link on the same computer. Never paste the link into logs or tickets.
Treat pod exec and port-forward permissions as sensitive. There is no Service,
Ingress, SSO plugin or built-in external proxy. The listener is on pod loopback;
publishing a Docker port alone will not expose it. Do not share the pod's
network namespace with untrusted containers. Restrict egress and set resources
according to your environment.

The chart runs one non-root server under Tini with a read-only root, writable
home and temporary directory. Upgrading restarts the server. For production,
pin `image.digest` to the multi-platform manifest digest, including `sha256:`.
Use `storage.existingClaim` to reuse a volume writable by UID/GID 1000.
The default claim is retained at uninstall, **not** on namespace deletion.
Never attach one home to two servers. Stop writes before making a consistent
backup of the full home, including hidden vault keys. Protect backups as secrets;
test restoring to an isolated volume with the same image before upgrading.

## Build and test

Use a clean checkout with Python 3.12+, curl, Bash and Docker BuildKit on a
supported Linux host. The output directory must not already exist.

```sh
python3 prepare.py dist
docker build -t pi-roam-local .
bash test.sh pi-roam-local
```

The workflow tests the server on native runners before publishing the combined
image at `ghcr.io/reta-ygs/pi-roam-deploy` with the upstream build number,
the Git commit and `latest` tags. Tags can change. No deployment credentials or
external plugins are needed. Use only a freshly prepared build context.

## Updates and licensing

Review the [stable manifest](https://dl.earendil.com/pi-roam/stable/manifest.json)
against [upstream](https://github.com/earendil-works/pi) before replacing
`stable.json`. Review the upstream license, npm packages and pi-env Cargo.lock,
refresh the corresponding hashes in `notices.json` and update the chart version
and appVersion together. A release is not automatically approved by a new hash.
This packages the upstream application as distributed, not a fork with a
different OAuth identity. Forks must follow the upstream OAuth requirements.

See [LICENSE](LICENSE) for this repository and [NOTICE.md](NOTICE.md) for
bundled software, including source availability.
