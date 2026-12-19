"""Full source inventory, independent of the bounded runtime metadata lists."""
from collections import Counter
import re

from worker.pipeline.extract import IfcModelInfo
from worker.pipeline.qa import MAX_IDS, QaIssue

LIST_LIMIT = 20_000
_GLOBAL_ID = re.compile(r"[0-9A-Za-z_$]{22}")
_CLASSES = {"doors": ("IfcDoor", "IfcDoorStandardCase"), "stairs": ("IfcStair",),
            "stairFlights": ("IfcStairFlight",), "ramps": ("IfcRamp",), "rampFlights": ("IfcRampFlight",)}


def inventory_issues(info: IfcModelInfo, *, space_count: int, portal_count: int,
                     emitted_spaces: int, emitted_portals: int, node_map: dict | None,
                     semantic_ids: set[str] | None = None, geometry_ids: set[str] | None = None) -> list[QaIssue]:
    classes = Counter(e.ifc_class for e in info.elements)
    counts = {"storeys": len(info.storeys), "spaces": len(info.spaces)}
    counts.update({key: sum(classes[c] for c in names) for key, names in _CLASSES.items()})
    grouped = {g for flights in info.stair_flights.values() for g in flights}
    ungrouped = [e.global_id for e in info.elements if e.ifc_class == "IfcStairFlight" and e.global_id not in grouped]
    safe_ungrouped = [g for g in ungrouped if _GLOBAL_ID.fullmatch(g or "")]
    groups = []
    groups_complete = True
    for gid, flights in info.stair_flights.items():
        if not _GLOBAL_ID.fullmatch(gid or ""):
            groups_complete = False
            continue
        safe_flights = [g for g in flights if _GLOBAL_ID.fullmatch(g or "")]
        groups.append({"ifcGlobalId": gid, "flightGlobalIds": safe_flights[:MAX_IDS],
                       "flightCount": len(flights),
                       "flightsComplete": len(flights) <= MAX_IDS and len(safe_flights) == len(flights)})
    lists = {name: {"sourceCount": source, "emittedCount": emitted, "limit": LIST_LIMIT,
                    "complete": source == emitted}
             for name, source, emitted in (("spaces", space_count, emitted_spaces),
                                           ("portals", portal_count, emitted_portals))}
    source_ids = {e.global_id for e in info.elements} | {s.global_id for s in info.spaces}
    missing_geometry = sorted(source_ids - (geometry_ids if geometry_ids is not None else set(node_map or {}))) if node_map is not None else []
    missing_semantic = sorted(source_ids - semantic_ids) if semantic_ids is not None else []
    evidence = {"schemaVersion": "fet3d.ifc-inventory/1", "source": "worker", "step": "inventory", "counts": counts,
                "stairGrouping": {"method": "explicit-IfcRelAggregates", "groups": groups[:MAX_IDS],
                    "groupCount": len(info.stair_flights), "groupsComplete": groups_complete and len(groups) <= MAX_IDS,
                    "ungroupedFlightGlobalIds": safe_ungrouped[:MAX_IDS], "ungroupedFlightCount": len(ungrouped),
                    "ungroupedFlightsComplete": len(ungrouped) <= MAX_IDS and len(safe_ungrouped) == len(ungrouped), "limit": MAX_IDS},
                "lists": lists,
                "mapping": {"missingGeometryCount": len(missing_geometry) if node_map is not None else None,
                            "missingSemanticCount": len(missing_semantic) if semantic_ids is not None else None}}
    issues = [QaIssue("IFC_INVENTORY_SUMMARY", "Info", "Full source IFC entity inventory; doors are candidates, not confirmed exits.", evidence=evidence)]
    if any(not entry["complete"] for entry in lists.values()):
        issues.append(QaIssue("IFC_METADATA_LIST_TRUNCATED", "Warning",
                              "Metadata lists are incomplete; use the source inventory counts.", evidence={"step": "metadata", "lists": lists}))
    if missing_geometry or missing_semantic:
        issues.append(QaIssue("IFC_MAPPING_INCOMPLETE", "Warning", "Some source entities have no geometry or semantic mapping.",
                              [g for g in sorted(set(missing_geometry + missing_semantic)) if _GLOBAL_ID.fullmatch(g or "")][:MAX_IDS],
                              {"step": "mapping", **evidence["mapping"]}))
    if ungrouped:
        issues.append(QaIssue("IFC_STAIR_GROUPING_INCOMPLETE", "Warning", "Stair flights without an explicit stair aggregate remain ungrouped.", safe_ungrouped[:MAX_IDS], {"step": "inventory", "ungroupedFlightCount": len(ungrouped)}))
    return issues
