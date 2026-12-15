"""Independent live checks for data handling and the platform floor."""
EXPECTED_TYPES = {"US_SOCIAL_SECURITY_NUMBER", "CREDIT_CARD_NUMBER", "PHONE_NUMBER", "EMAIL_ADDRESS"}


def validate_templates(inspector, redaction):
    inspect = inspector["inspectConfig"]
    types = {t["name"] for t in inspect["infoTypes"]}
    if types != EXPECTED_TYPES or inspect["minLikelihood"] != "POSSIBLE":
        raise ValueError("Review the regional identification rules")
    rules = redaction["deidentifyConfig"]["infoTypeTransformations"]["transformations"]
    if len(rules) != 1 or {t["name"] for t in rules[0]["infoTypes"]} != types:
        raise ValueError("Detection and transformation types differ")
    if "replaceWithInfoTypeConfig" not in rules[0]["primitiveTransformation"]:
        raise ValueError("Expected each sensitive value to be replaced by its type label")


def validate_floor(floor):
    vertex = floor.get("aiPlatformFloorSetting", {})
    if not (floor.get("enableFloorSettingEnforcement") and "AI_PLATFORM" in floor.get("integratedServices", [])
            and vertex.get("inspectAndBlock") and vertex.get("enableCloudLogging")):
        raise ValueError("The platform floor must inspect, block and log")
    if floor["filterConfig"]["piAndJailbreakFilterSettings"]["filterEnforcement"] != "ENABLED":
        raise ValueError("Instruction screening is missing from the platform floor")


def check_data(c):
    root = c.dlp + c.parent
    inspector = c.request(root + "/inspectTemplates/agw-ssn-inspect-template")
    redaction = c.request(root + "/deidentifyTemplates/agw-ssn-redaction-template")
    validate_templates(inspector, redaction)
    print("Verified the four inspection types and their replacement rules.")
    validate_floor(c.request(c.floor + "projects/" + c.project + "/locations/global/floorSetting"))
    print("Verified the project-wide Vertex AI inspection and blocking settings.")
