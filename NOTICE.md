# Distribution notices

This is independent packaging, not an official release or endorsement by Earendil Inc.
The deployment repository's license does not replace the licenses of bundled software.

- Pi Roam and pi-env: MIT, Copyright (c) 2026 Earendil Inc. The exact license from
  the upstream revision in stable.json is included at /opt/roam/notices/LICENSE.
  See also /opt/roam/notices/THIRD_PARTY_NOTICES.md for Windows daemon components.
- Node.js and its dependencies: /opt/roam/node/LICENSE. The Linux libatomic binary
  is unchanged; its copyright, GPL terms, GCC Runtime Library Exception and
  corresponding source download instructions are in /opt/roam/node/LICENSE.libatomic.
- npm modules keep their upstream files under /opt/roam/node_modules, including
  esbuild/LICENSE.md and the vendored Ghostty license in Pi Roam. For Apache-2.0
  packages including @earendil-works/elanor-icons-react and AWS SDK modules,
  see @aws-sdk/xml-builder/LICENSE there. See data-uri-to-buffer/README.md for
  its MIT license and /opt/roam/notices for the Standard Webhooks JavaScript and
  proxy-agents MIT notices.
- pi-env Rust dependency notices and the full lock file are in /opt/roam/notices.
  crates.tsv lists versions, declared licenses and exact source download URLs.
  For MPL-2.0 code (nucleo-matcher), the unmodified source is also included in
  crates/nucleo-matcher-*/ as a gzip-compressed .crate archive.
- Debian package notices (including Tini): /usr/share/doc/*/copyright.
  Corresponding Debian source: https://deb.debian.org/debian/pool/main/
  or https://snapshot.debian.org/ using the versions from dpkg-query -W.
