#!/usr/bin/env bash
# Use a local tag and an isolated build context from the Git index.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive "$(git write-tree):agents/hello_agent" | tar -xf - -C "$tmp"
# Stand-in CA for an offline entry-point check. The key never enters the build.
mkdir "$tmp/gateway-trust"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=loopback-test \
  -keyout /dev/null -out "$tmp/gateway-trust/gateway-0.crt" 2>/dev/null
docker build -t governed-probe:local "$tmp"
docker run -i --rm --network none -e GOOGLE_CLOUD_PROJECT=test-project -e LOCATION=us-central1 \
  governed-probe:local python -c 'import os, ssl, sys
assert os.geteuid() != 0
import app.main as m
assert m.root_agent.name == "hello_world_agent"
ctx = m.agent._ssl_ctx
assert ctx.check_hostname and ctx.verify_mode == ssl.CERT_REQUIRED
assert ssl.PEM_cert_to_DER_cert(sys.stdin.read()) in ctx.get_ca_certs(binary_form=True)
print("Non-root agent import, CA trust and hostname checks passed.")' <"$tmp/gateway-trust/gateway-0.crt"
