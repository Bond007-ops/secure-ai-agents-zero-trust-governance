"""Stage the selected gateway's public CA chain in an isolated build context."""
from pathlib import Path
import re
import ssl
import sys

from control import Cloud


def validated_roots(certs):
    if not certs or not isinstance(certs, list):
        raise ValueError("No gateway certificate authority found")
    bundle = []
    for cert in certs:
        if not isinstance(cert, str) or not re.fullmatch(
                r"-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----\s*", cert):
            raise ValueError("Expected exactly one PEM certificate per entry")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cadata=cert)
        if not ctx.get_ca_certs():
            raise ValueError("Expected a certificate authority")
        bundle.append(cert.strip() + "\n")
    return bundle


def stage(c, directory):
    record = c.request(c.network + c.parent + "/agentGateways/gateway-egress")
    if record["googleManaged"]["governedAccessPath"] != "AGENT_TO_ANYWHERE":
        raise ValueError("Unexpected gateway mode")
    chain = validated_roots(record["agentGatewayCard"]["rootCertificates"])
    directory.mkdir(exist_ok=False)
    for index, cert in enumerate(chain):
        path = directory / f"gateway-{index}.crt"
        path.write_text(cert)
        path.chmod(0o644)
    print("Validated and staged gateway trust roots:", len(chain))


if __name__ == "__main__":
    stage(Cloud(), Path(sys.argv[1]) / "gateway-trust")
