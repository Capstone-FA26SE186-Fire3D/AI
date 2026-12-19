"""Independent synthetic oracle: one stair, two explicit flights, one orphan flight."""
from pathlib import Path
import json

import ifcopenshell
import pytest

from tests._helpers import make_claim
from tests.fixtures.make_ifc import build_sample_ifc
from worker.pipeline.extract import read_model
from worker.pipeline.metadata import building_metadata
from worker.pipeline.process import process_ifc


def summary(doc):
    return next(q["evidence"] for q in doc["qaIssues"] if q["code"] == "IFC_INVENTORY_SUMMARY")


def inventory_fixture(path: Path):
    ids = build_sample_ifc(path)
    f = ifcopenshell.open(str(path))
    replacements = {}
    for entity in f.by_type("IfcRoot"):
        replacements[entity.GlobalId] = ifcopenshell.guid.compress(f"{entity.id() + 1000000:032x}")
        entity.GlobalId = replacements[entity.GlobalId]
    ids = {key: replacements[value] for key, value in ids.items()}
    stair = f.by_guid(ids["stair_1"])
    flights = [f.create_entity("IfcStairFlight", GlobalId=ifcopenshell.guid.compress(f"{i:032x}"))
               for i in (101, 102, 103)]
    f.create_entity("IfcRelAggregates", GlobalId=ifcopenshell.guid.compress(f"{104:032x}"),
                    RelatingObject=stair, RelatedObjects=flights[:2])
    for i, elevation in ((105, -3000.0), (106, 9000.0)):
        f.create_entity("IfcBuildingStorey", GlobalId=ifcopenshell.guid.compress(f"{i:032x}"),
                        Name="Basement" if elevation < 0 else "Roof", Elevation=elevation)
    f.create_entity("IfcRamp", GlobalId=ifcopenshell.guid.compress(f"{107:032x}"))
    f.create_entity("IfcRampFlight", GlobalId=ifcopenshell.guid.compress(f"{108:032x}"))
    f.write(str(path))
    return ids, [x.GlobalId for x in flights]


def test_full_source_inventory_explicit_grouping_and_schema(tmp_path):
    src = tmp_path / "source.ifc"
    ids, flights = inventory_fixture(src)
    out = tmp_path / "out"
    out.mkdir()
    glb, bld = process_ifc(src, out, make_claim())
    inv = summary(bld.metadata)
    assert inv["schemaVersion"] == "fet3d.ifc-inventory/1"
    assert inv["source"] == "worker"
    oracle = json.loads((Path(__file__).parent / "fixtures/inventory-oracle.json").read_text())
    assert inv["counts"] == oracle["expectedCounts"]
    assert inv["stairGrouping"]["groups"] == [{"ifcGlobalId": ids["stair_1"], "flightGlobalIds": flights[:2],
                                              "flightCount": 2, "flightsComplete": True}]
    assert inv["stairGrouping"]["ungroupedFlightGlobalIds"] == flights[2:]
    assert inv["mapping"]["missingGeometryCount"] >= 5
    assert next(i["evidence"] for i in glb.issues if i["code"] == "IFC_INVENTORY_SUMMARY") == inv
    # The source stair remains a runtime portal; flights without geometry do not become portals.
    assert {p["ifcGlobalId"] for p in bld.metadata["portals"] if p["type"] == "stair"} == {ids["stair_1"]}
    assert any(i["code"] == "IFC_MAPPING_INCOMPLETE" for i in bld.issues)


def test_geometry_failure_reports_stable_step_without_private_tool_output(tmp_path, monkeypatch):
    from worker.errors import WorkerStepError

    src = tmp_path / "source.ifc"
    build_sample_ifc(src)

    def fail(*args):
        raise RuntimeError(r"C:\Users\private\source.ifc https://example.invalid/?sig=secret")

    monkeypatch.setattr("worker.pipeline.process.extract_meshes", fail)
    with pytest.raises(WorkerStepError) as caught:
        process_ifc(src, tmp_path, make_claim())
    assert caught.value.issue == {"code": "IFC_GEOMETRY_FAILED", "step": "geometry", "message": "IFC worker step failed."}
    assert "private" not in str(caught.value) and "secret" not in str(caught.value)


def test_semantic_cap_reports_missing_mapping_without_removing_runtime_portals(tmp_path, monkeypatch):
    src = tmp_path / "source.ifc"
    ids = build_sample_ifc(src, with_stair_parts=True)
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr("worker.pipeline.metadata.MAX_SEMANTIC", 1)
    glb, bld = process_ifc(src, out, make_claim())
    inv = summary(bld.metadata)
    assert len(glb.metadata["semanticMapping"]) == 1
    assert inv["mapping"]["missingSemanticCount"] > 0
    assert {p["ifcGlobalId"] for p in bld.metadata["portals"] if p["type"] == "stair"} == {
        ids["stair_1"], ids["stair_flight_1"], ids["ramp_1"], ids["ramp_flight_1"]}
    assert next(i for i in bld.issues if i["code"] == "IFC_MAPPING_INCOMPLETE")["evidence"]["step"] == "mapping"


@pytest.mark.parametrize("count", [19999, 20000, 20001])
def test_list_limits_report_full_ifc_source_counts(tmp_path, count):
    src = tmp_path / "limits.ifc"
    f = ifcopenshell.file(schema="IFC4")
    for i in range(count):
        f.create_entity("IfcSpace", GlobalId=ifcopenshell.guid.compress(f"{i + 1:032x}"), Name="Room")
        f.create_entity("IfcDoor", GlobalId=ifcopenshell.guid.compress(f"{i + 100000:032x}"), Name="Door")
    f.write(str(src))
    _, info = read_model(src)
    md = building_metadata(info, {}, {}, {}, [], "a" * 64)
    inv = summary(md)
    assert inv["counts"]["spaces"] == inv["counts"]["doors"] == count
    assert inv["mapping"] == {"missingGeometryCount": None, "missingSemanticCount": None}
    for name in ("spaces", "portals"):
        assert inv["lists"][name] == dict(sourceCount=count, emittedCount=min(count, 20000), limit=20000, complete=count <= 20000)
    assert ("IFC_METADATA_LIST_TRUNCATED" in {q["code"] for q in md["qaIssues"]}) == (count > 20000)


def test_group_lists_are_bounded_and_never_expose_invalid_ids():
    from worker.pipeline.extract import IfcModelInfo

    info = IfcModelInfo("IFC4", None, 1.0)
    for i in range(101):
        gid = ifcopenshell.guid.compress(f"{i + 1:032x}")
        info.stair_flights[gid] = [ifcopenshell.guid.compress(f"{j + 1000:032x}") for j in range(101)]
    info.stair_flights[r"C:\Users\private"] = ["https://private/?sig=secret"]
    md = building_metadata(info, {}, {}, {}, [], "a" * 64)
    grouping = summary(md)["stairGrouping"]
    assert len(grouping["groups"]) == 100 and grouping["groupsComplete"] is False
    assert grouping["groupCount"] == 102
    assert all(len(g["flightGlobalIds"]) == 100 and g["flightsComplete"] is False for g in grouping["groups"])
    assert "private" not in json.dumps(summary(md)) and "secret" not in json.dumps(summary(md))
