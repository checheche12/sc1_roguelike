"""Validate paired six-lane mining measurements, independently of game access."""


def evaluate(events, fixture):
    """Compare original and adjusted lanes from one identified fixture run."""
    errors = []
    comparisons = []
    result = {"passed": False, "errors": errors, "comparisons": comparisons}
    if not isinstance(events, (list, tuple)) or not events or not all(isinstance(e, dict) for e in events):
        errors.append("Missing or malformed event log")
        return result
    if (events[0].get("event") != "fixture_initialized" or events[-1].get("event") != "fixture_complete"
            or any(e.get("event") in ("fixture_initialized", "fixture_complete") for e in events[1:-1])):
        errors.append("Expected one initialized and completed run")
        return result
    if (not isinstance(fixture, dict) or not fixture.get("input_sha256") or fixture.get("map_fnv") is None
            or events[0].get("layout_evidence_sha256") != fixture["input_sha256"]
            or events[0].get("map_fnv") != fixture["map_fnv"]):
        errors.append("Layout or map does not match the fixture")
        return result
    lanes = {}
    for event in events[1:-1]:
        if event.get("event") != "lane_result":
            if event.get("event") != "heartbeat":
                errors.append("Unexpected fixture event")
            continue
        phase, lane = event.get("phase"), event.get("lane")
        if type(phase) is not int or phase not in (0, 1) or type(lane) is not int or lane not in range(6):
            errors.append("Invalid phase or lane")
            continue
        if (phase, lane) in lanes:
            errors.append(f"Duplicate measurement in phase {phase}, lane {lane}")
            continue
        if (type(event.get("mission")) is not int or event.get("race") not in ("terran", "zerg", "protoss")
                or any(type(event.get(k)) is not int or event[k] < 0
                       for k in ("mineral_deposit", "returned_patches"))
                or any(type(event.get(k)) is not bool
                       for k in ("all_patches_harvested", "all_patches_returned", "deposit_reconciled"))):
            errors.append(f"Invalid measurement in phase {phase}, lane {lane}")
            continue
        lanes[phase, lane] = event
    for lane in range(6):
        before, after = lanes.get((0, lane)), lanes.get((1, lane))
        if not before or not after:
            errors.append(f"Missing lane {lane}")
            continue
        if any(before[key] != after[key] for key in ("mission", "race")):
            errors.append(f"Unpaired mission or race for lane {lane}")
            continue
        # The baseline may exhibit the very defect being measured.
        if not (after["all_patches_harvested"] and after["all_patches_returned"] and after["deposit_reconciled"]
                and after["mineral_deposit"] and after["returned_patches"]):
            errors.append(f"Adjusted lane {lane} failed the mining or deposit check")
        baseline = before["mineral_deposit"]
        comparisons.append({"lane": lane, "mission": before["mission"], "race": before["race"],
                            "before": baseline, "after": after["mineral_deposit"],
                            "deposit_ratio": after["mineral_deposit"] / baseline if baseline else None})
    result["passed"] = not errors
    return result
