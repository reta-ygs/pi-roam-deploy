FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
ARG TARGETARCH
ARG REVISION
LABEL org.opencontainers.image.title="Pi Roam (unofficial)" \
      org.opencontainers.image.source="https://github.com/reta-ygs/pi-roam-deploy" \
      org.opencontainers.image.revision="${REVISION}"
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates tini libstdc++6 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 1000 roam && useradd -m -u 1000 -g 1000 roam
COPY dist/bin/ /opt/roam/bin/
COPY dist/node_modules/ /opt/roam/node_modules/
COPY dist/pi-env/ /opt/roam/pi-env/
COPY dist/linux-${TARGETARCH}/ /opt/roam/node/
COPY dist/notices/ /opt/roam/notices/
COPY LICENSE NOTICE.md /usr/share/doc/pi-roam-deploy/
ENV HOME=/home/roam PATH=/opt/roam/bin:/opt/roam/node/bin:$PATH
USER 1000:1000
WORKDIR /home/roam
RUN pi-roam --version && esbuild --version
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["sh", "-ec", "exec pi-roam server --port 8799 >/dev/null"]
