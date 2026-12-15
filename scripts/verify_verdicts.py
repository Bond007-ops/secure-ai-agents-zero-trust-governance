"""Find recent positive screening and de-identification decisions without printing the data."""
from control import Cloud, cli


def expressions(region):
    result = "jsonPayload.sanitizationResult"
    base = ('resource.type="modelarmor.googleapis.com/SanitizeOperation" '
            f'AND resource.labels.location="{region}" '
            'AND resource.labels.template_id="agw-request-template" '
            'AND jsonPayload.operationType="SANITIZE_USER_PROMPT" '
            f'AND {result}.invocationResult="SUCCESS" '
            f'AND {result}.filterMatchState="MATCH_FOUND"')
    for label, path in (("instruction screening", "pi_and_jailbreak.piAndJailbreakFilterResult"),
                        ("de-identification", "sdp.sdpFilterResult.deidentifyResult")):
        field = result + ".filterResults." + path
        yield label, (f'{base} AND {field}.executionState="EXECUTION_SUCCESS" '
                      f'AND {field}.matchState="MATCH_FOUND"')


def main():
    cloud = Cloud()
    for label, condition in expressions(cloud.region):
        timestamp = cli("logging", "read", condition, "--project=" + cloud.project, "--freshness=30m",
                        "--limit=1", "--format=value(timestamp)")
        if not timestamp:
            raise RuntimeError(f"No recent {label} match. Review the test and log delivery.")
        print("Verified", label, "match at", timestamp)


if __name__ == "__main__":
    main()
