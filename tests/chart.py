import json
from pathlib import Path
import subprocess
import sys

import yaml


chart = sys.argv[1] if len(sys.argv) > 1 else "charts/pi-roam"
plugin_dir = "/home/roam/.config/pi/server/default/plugins"
digest = "sha256:" + "a" * 64
plugins = [
    {"name": name, "image": f"registry.example/test/{name}@{digest}"}
    for name in ("sample.one", "sample-two")
]
proxy = {"enabled": True, "image": f"registry.example/proxy@{digest}", "configMapName": "sample-config"}


def render(values):
    data = json.dumps(values)
    subprocess.run(["helm", "lint", "--strict", chart, "-f", "-"], text=True, input=data, check=True)
    output = subprocess.check_output(["helm", "template", "sample", chart, "-f", "-"], text=True, input=data)
    docs = list(yaml.safe_load_all(output))
    deployment = docs.pop()
    assert deployment["kind"] == "Deployment"
    spec = deployment["spec"]
    assert spec["strategy"] == {"type": "Recreate"} and spec["replicas"] == 1
    pod = spec["template"]["spec"]
    assert pod["enableServiceLinks"] is pod["automountServiceAccountToken"] is False
    assert pod["securityContext"] == {
        "runAsNonRoot": True, "runAsUser": 1000, "runAsGroup": 1000, "fsGroup": 1000,
        "fsGroupChangePolicy": "OnRootMismatch", "seccompProfile": {"type": "RuntimeDefault"},
    }
    for container in pod["containers"] + pod.get("initContainers", []):
        assert container["securityContext"] == {
            "allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]},
        }
    roam = pod["containers"][0]
    assert roam["name"] == "roam"
    assert not {"command", "args", "ports"}.intersection(roam)
    for probe in ("startupProbe", "readinessProbe"):
        assert roam[probe]["exec"]["command"] == ["pi-roam", "status"]
    volumes = {volume["name"]: volume for volume in pod["volumes"]}
    assert len(volumes) == len(pod["volumes"])
    if "existingClaim" in values.get("storage", {}):
        assert not docs
        claim = values["storage"]["existingClaim"]
    else:
        claim = "sample-roam-home"
        pvc, = docs
        assert pvc["kind"] == "PersistentVolumeClaim" and pvc["metadata"]["name"] == claim
        assert pvc["metadata"]["annotations"]["helm.sh/resource-policy"] == "keep"
    assert volumes["home"]["persistentVolumeClaim"] == {"claimName": claim}
    return deployment, pod, volumes


def defaults():
    deployment, pod, volumes = render({})
    labels = {"app.kubernetes.io/name": "pi-roam", "app.kubernetes.io/instance": "sample"}
    assert deployment["metadata"]["name"] == "sample-roam"
    assert deployment["spec"]["selector"] == {"matchLabels": labels}
    assert deployment["spec"]["template"]["metadata"]["labels"] == labels
    roam, = pod["containers"]
    assert "initContainers" not in pod and "env" not in roam
    assert set(volumes) == {"home", "tmp"}
    assert roam["volumeMounts"] == [{"name": "home", "mountPath": "/home/roam"}, {"name": "tmp", "mountPath": "/tmp"}]
    version = yaml.safe_load(Path("charts/pi-roam/Chart.yaml").read_text())["appVersion"]
    assert roam["image"].endswith(":" + version)
    reused, _, _ = render(dict.fromkeys(("deploymentName", "selectorLabels", "podLabels", "extraEnv", "plugins", "initResources", "proxy")))
    assert reused == deployment


def migration():
    values = {
        "deploymentName": "existing", "storage": {"existingClaim": "original-home"},
        "selectorLabels": {"app": "sample", "component": "server"}, "podLabels": {"tier": "test"},
        "extraEnv": [{"name": "MODE", "value": "test"},
                     {"name": "SAMPLE", "valueFrom": {"secretKeyRef": {"name": "sample", "key": "value"}}}],
        "image": {"repository": "registry.example/roam", "tag": "ignored", "digest": digest},
        "resources": {"requests": {"cpu": "100m"}}, "plugins": plugins,
        "initResources": {"requests": {"cpu": "20m", "memory": "32Mi"}, "limits": {"memory": "128Mi"}},
        "proxy": {**proxy, "resources": {"limits": {"memory": "128Mi"}}},
    }
    deployment, pod, volumes = render(values)
    assert deployment["metadata"]["name"] == "existing"
    assert deployment["spec"]["selector"] == {"matchLabels": values["selectorLabels"]}
    assert deployment["spec"]["template"]["metadata"]["labels"] == values["selectorLabels"] | values["podLabels"]
    roam, sidecar = pod["containers"]
    assert roam["image"] == "registry.example/roam@" + digest
    assert roam["resources"] == values["resources"] and roam["env"] == values["extraEnv"]
    mounts = {m["mountPath"]: m for m in roam["volumeMounts"]}
    assert len(mounts) == len(roam["volumeMounts"]) == len(plugins) + 3
    assert mounts["/home/roam"]["name"] == "home" and mounts["/tmp"]["name"] == "tmp"
    overlay = mounts[plugin_dir]
    assert overlay["readOnly"] and overlay["subPath"] == "plugins" and volumes[overlay["name"]]["emptyDir"] == {}
    setup, *installers = pod["initContainers"]
    assert all(c["resources"] == values["initResources"] for c in pod["initContainers"])
    assert setup["image"] == roam["image"] and not {"env", "envFrom"}.intersection(setup)
    assert setup["command"] == ["mkdir", "-p", "-m", "0700"]
    expected_args = ["/layout/plugins"]
    expected_mounts = [{"name": overlay["name"], "mountPath": "/layout"}]
    outputs = set()
    for i, (plugin, init) in enumerate(zip(plugins, installers, strict=True)):
        assert init["image"] == plugin["image"]
        assert not {"command", "args", "env", "envFrom"}.intersection(init)
        out, = init["volumeMounts"]
        name = out["name"]
        assert out == {"name": name, "mountPath": "/out", "subPath": "plugin"}
        expected_args.extend(["/layout/plugins/" + plugin["name"], f"/outputs/{i}/plugin"])
        expected_mounts.append({"name": name, "mountPath": f"/outputs/{i}"})
        assert volumes[name]["emptyDir"] == {} and name not in outputs | {overlay["name"], "tmp"}
        outputs.add(name)
        path = plugin_dir + "/" + plugin["name"]
        assert mounts[path] == {"name": name, "mountPath": path, "readOnly": True, "subPath": "plugin"}
    assert setup["args"] == expected_args and setup["volumeMounts"] == expected_mounts
    assert sidecar["image"] == proxy["image"] and sidecar["resources"] == values["proxy"]["resources"]
    assert sidecar["ports"] == [{"name": "access", "containerPort": 8081}]
    assert sidecar["readinessProbe"] == {"tcpSocket": {"port": "access"}}
    assert "envFrom" not in sidecar
    assert sidecar["env"] == [{"name": "XDG_CONFIG_HOME", "value": "/config"}, {"name": "XDG_DATA_HOME", "value": "/data"}]
    assert "/etc/caddy/Caddyfile" in sidecar["args"]
    config, *scratch = sidecar["volumeMounts"]
    assert config["mountPath"] == "/etc/caddy" and config["readOnly"]
    assert volumes[config["name"]]["configMap"] == {
        "name": "sample-config", "items": [{"key": "Caddyfile", "path": "Caddyfile"}],
    }
    for mount in scratch:
        assert volumes[mount["name"]]["emptyDir"] == {} and mount["name"] not in {m["name"] for m in mounts.values()}


def independent_options():
    _, pod, _ = render({"plugins": plugins})
    assert len(pod["initContainers"]) == 3 and len(pod["containers"]) == 1
    setup, *installers = pod["initContainers"]
    assert setup["image"] == pod["containers"][0]["image"]
    assert plugin_dir in setup["args"]
    assert {"name": "home", "mountPath": "/home/roam"} in setup["volumeMounts"]
    assert all(m["name"] != "home" for init in installers for m in init["volumeMounts"])
    _, pod, _ = render({"proxy": {**proxy, "portName": "web", "port": 8082}})
    assert "initContainers" not in pod and len(pod["containers"][0]["volumeMounts"]) == 2
    assert pod["containers"][1]["ports"] == [{"name": "web", "containerPort": 8082}]


def invalid_inputs():
    invalid = [
        {"deploymentName": "bad/name"}, {"storage": {"existingClaim": "../home"}},
        {"selectorLabels": {"app": "a"}, "podLabels": {"app": "b"}}, {"podLabels": {"app": 42}},
        {"selectorLabels": {"bad/key/name": "value"}}, {"podLabels": {"": "empty"}},
        {"image": {"digest": "sha256:abcd"}}, {"extraEnv": [{"name": "HOME", "value": "/tmp"}]},
        {"extraEnv": [{"name": "XDG_CONFIG_HOME", "value": "/tmp"}]},
        {"extraEnv": [{"name": "PI_ROAM_PI_DIRS", "value": "/tmp"}]},
        {"extraEnv": [{"name": "TEST", "value": "a"}, {"name": "TEST", "value": "b"}]},
        {"plugins": [plugins[0], plugins[0]]}, {"plugins": [{"name": "sample"}]},
        {"plugins": [{**plugins[0], "mountPath": "/tmp"}]},
        {"proxy": {"enabled": True}}, {"proxy": {**proxy, "configMapName": ""}},
        {"proxy": {**proxy, "configMapName": "../config"}}, {"proxy": {**proxy, "image": ""}},
        {"proxy": {**proxy, "portName": "123"}}, {"proxy": {**proxy, "enabled": "false"}},
    ]
    for name in ("", ".", "..", "../a", "a/../b", "/tmp", "a..b", "a\nb"):
        invalid.append({"plugins": [{**plugins[0], "name": name}]})
    for image in ("registry.example/a:latest", "registry.example/a@sha256:abcd", digest, "../x@" + digest):
        invalid.extend([{"plugins": [{**plugins[0], "image": image}]}, {"proxy": {**proxy, "image": image}}])
    for port in (80, 8799, 65536):
        invalid.append({"proxy": {**proxy, "port": port}})
    for values in invalid:
        result = subprocess.run(["helm", "template", "sample", chart, "-f", "-"],
                                text=True, input=json.dumps(values), capture_output=True)
        assert result.returncode != 0 and "Error:" in result.stderr, values
    print(f"Rejected {len(invalid)} invalid configurations")


defaults()
migration()
independent_options()
invalid_inputs()
