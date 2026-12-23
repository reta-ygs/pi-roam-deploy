set -euo pipefail
image=${1:?image}
id=$(docker run -d --read-only --cap-drop=ALL --security-opt=no-new-privileges \
  --network none --tmpfs /tmp:rw,mode=1777 --tmpfs /home/roam:rw,uid=1000,gid=1000 "$image")
trap 'docker rm -f "$id" >/dev/null' EXIT

docker exec "$id" sh -ec '
  test "$(id -u)" = 1000
  test -s /opt/roam/notices/LICENSE
  test -s /opt/roam/node/LICENSE
  test -s /opt/roam/node/LICENSE.libatomic
  test -s /opt/roam/notices/crates.tsv
  test -s /opt/roam/notices/crates/nucleo-matcher-*/*.crate
  case "$(uname -m)" in
    x86_64) cpu=x64 ;;
    aarch64) cpu=arm64 ;;
    *) exit 1 ;;
  esac
  /opt/roam/pi-env/pi-env-linux-$cpu/pi-env --version
'
for _ in {1..90}; do
  if docker exec "$id" pi-roam status >/dev/null 2>&1 &&
     docker exec "$id" node -e 'fetch("http://127.0.0.1:8799/", {signal:AbortSignal.timeout(5000)}).then(r=>process.exit(r.ok?0:1))' >/dev/null 2>&1; then
    test -z "$(docker logs "$id" 2>&1 | grep -Ei 'https?://(localhost|127[.]0[.]0[.]1):[0-9]+/[^ ]+' || true)"
    exit 0
  fi
  test "$(docker inspect -f '{{.State.Running}}' "$id")" = true
  sleep 2
done
exit 1
