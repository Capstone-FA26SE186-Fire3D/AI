"""ScenarioDraft anchored to the BE-pinned BIM revision; produces fet3d.editor/1 state BE accepts."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from jsonschema import Draft202012Validator

from app.answering.pipeline import (
    NO_SOURCE, Grounded, PipelineDeps, _terminal, ground, parse_grounded, vet_text,
)
from app.answering.prompts import (
    DOOR_STATES, DRAFT_SCHEMA, SITUATION_AUDIENCES, SITUATION_EQUIPMENT, WORKING_HOURS, bim_summary,
    usable_capabilities,
)
from app.answering.safety import normalize
from app.answering.usage import to_usage
from app.answering.validate import clean_list, to_plain_text
from app.sources.resolver import PreparedSources
from app.v2.errors import refuse
from app.v2.schemas import (
    AdapterRequest, AdapterResponse, BimAnchor, BimPin, RuleResult, ScenarioDraftOut,
)

_SCHEMA = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts" / "scenario-state.schema.json").read_text(encoding="utf-8")
)
_VALIDATOR = Draft202012Validator(_SCHEMA)
_KINDS = ("Spawn", "Hazard", "Goal", "Npc", "BlockedElement", "Equipment")
_NEEDS_CAPABILITY = ("Hazard", "Npc", "Equipment")
_MODES = ("Learn", "Guided", "Assessment")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_DRAFT_REQUIRED = ("status", "answer", "citations", "assumptions", "limitations", "notes", "bim_anchor_ids", "state")


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _build_object(raw: object, bim: BimPin, caps: dict[str, tuple[str, list[str]]]) -> tuple[dict | None, str | None]:
    """Return (object, None) or (None, reason)."""
    if not isinstance(raw, dict):
        return None, "không phải đối tượng hợp lệ"
    kind = raw.get("kind")
    if kind not in _KINDS:
        return None, "loại đối tượng không hợp lệ"
    situation = bim.infrastructure is not None
    if situation and kind == "Goal":
        return None, "lối thoát và điểm tập kết thuộc hạ tầng PCCC đã khoá, không thuộc tình huống"
    if situation and kind == "Equipment" and (raw.get("capabilityId") or None) not in SITUATION_EQUIPMENT:
        return None, "thiết bị cố định thuộc hạ tầng PCCC đã khoá, tình huống chỉ thêm khăn, đồ đạc hoặc trạng thái cửa"
    floor_id = raw.get("floorId")
    if floor_id not in {f.id for f in bim.floors}:
        return None, "tầng không thuộc bản BIM đã ghim"
    anchor_id = raw.get("anchorId") or None
    if anchor_id is not None:
        if not any(a.ifc_global_id == anchor_id and a.floor_id == floor_id for a in bim.anchors):
            return None, "anchor không thuộc bản BIM đã ghim trên cùng tầng"
    elif kind == "BlockedElement":
        return None, "phần tử bị chặn thiếu anchor"
    if (raw.get("capabilityId") or None) in DOOR_STATES and not any(
        a.ifc_global_id == anchor_id and a.floor_id == floor_id and a.semantic_type == "IfcDoor" for a in bim.anchors
    ):
        return None, "trạng thái cửa phải gắn với một cửa của mô hình trên cùng tầng"
    cap_id = raw.get("capabilityId") or None
    capability = None
    if cap_id is not None:
        if cap_id not in caps:
            return None, "capability không có hợp đồng hợp lệ trong runtime đã ghim"
        version, kinds = caps[cap_id]
        if kind not in kinds:
            return None, "capability không hỗ trợ loại đối tượng này"
        capability = {"id": cap_id, "version": version}
    elif kind in _NEEDS_CAPABILITY:
        return None, "thiếu capability bắt buộc"
    pos = raw.get("position")
    if not isinstance(pos, dict) or not all(_num(pos.get(k)) for k in "xyz"):
        return None, "vị trí không hợp lệ"
    obj: dict = {
        "id": raw.get("id"),
        "kind": kind,
        "placement": {
            "floorId": floor_id,
            "position": {k: pos[k] for k in "xyz"},
            "rotation": {"x": 0, "y": 0, "z": 0, "w": 1},
        },
    }
    label = to_plain_text(raw.get("label"), 255)
    if label:
        obj["label"] = label
    if anchor_id is not None:
        obj["anchorId"] = anchor_id
    if capability is not None:
        obj["capability"] = capability
        params: object = {}
        if isinstance(raw.get("parameters"), str):
            try:
                params = json.loads(raw["parameters"])
            except ValueError:
                params = {}
        obj["parameters"] = params if isinstance(params, dict) else {}
    return obj, None


def _object_invalid(obj: dict) -> bool:
    return any(True for _ in _VALIDATOR.iter_errors({"schemaVersion": "fet3d.editor/1", "objects": [obj]}))


def build_state(model_state: dict, bim: BimPin, *, selected: dict | None = None) -> tuple[dict, list[str]]:
    limitations: list[str] = []
    ms = model_state if isinstance(model_state, dict) else {}
    state: dict = {
        "schemaVersion": "fet3d.editor/1",
        "geometry": {"artifactId": bim.geometry.artifact_id, "sha256Hash": bim.geometry.sha256_hash},
    }
    if bim.runtime and bim.runtime.runtime_version:
        state["runtimeVersion"] = bim.runtime.runtime_version

    name = to_plain_text(ms.get("name"), 255)
    if name:
        state["name"] = name
    seconds = ms.get("timeLimitSeconds")
    if isinstance(seconds, int) and not isinstance(seconds, bool):
        state["timeLimitSeconds"] = seconds
    if isinstance(ms.get("learningObjectives"), list):
        objectives = list(dict.fromkeys(clean_list(ms["learningObjectives"])))
        if objectives:
            state["learningObjectives"] = objectives
    instructions = to_plain_text(ms.get("learnerInstructions"), 10000)
    if instructions:
        state["learnerInstructions"] = instructions
    policy = ms.get("modePolicy")
    if isinstance(policy, dict) and isinstance(policy.get("allowedModes"), list):
        modes = [m for m in dict.fromkeys(m for m in policy["allowedModes"] if isinstance(m, str)) if m in _MODES]
        if modes:
            state["modePolicy"] = {"allowedModes": modes}

    if bim.infrastructure is not None:
        limitations.extend(_situation_fields(ms, state, selected or {}))

    caps = usable_capabilities(bim.runtime)
    objects: list[dict] = []
    seen: set[str] = set()
    for raw in ms.get("objects") if isinstance(ms.get("objects"), list) else []:
        oid = raw.get("id") if isinstance(raw, dict) else None
        label = to_plain_text(oid, 64) or "?" if isinstance(oid, str) else "?"
        obj, reason = _build_object(raw, bim, caps)
        if obj is not None and not (isinstance(oid, str) and _ID.match(oid)):
            obj, reason = None, "mã đối tượng không hợp lệ"
        if obj is not None and oid in seen:
            obj, reason = None, "mã đối tượng bị trùng"
        if obj is not None and _object_invalid(obj):
            obj, reason = None, "không đúng định dạng kịch bản"
        if obj is None:
            limitations.append(f"Đã loại đối tượng {label}: {reason}.")
            continue
        seen.add(oid)
        objects.append(obj)
    if objects:
        state["objects"] = objects

    for _ in range(len(state) + 1):
        errors = [e for e in _VALIDATOR.iter_errors(state) if e.path]
        if not errors:
            break
        for field in {e.path[0] for e in errors}:
            if field in state:
                del state[field]
                limitations.append(f"Đã bỏ trường {field} vì không đúng định dạng kịch bản.")
    return state, limitations


_ASSUMPTION_LIMITS = {"time": 100, "location": 500, "cause": 500}
_SITUATION_FIELD_NAMES = {"audience": "đối tượng luyện tập", "workingHours": "trong giờ hay ngoài giờ", "assumption": "giả định tình huống"}


def _situation_fields(ms: dict, state: dict, selected: dict) -> list[str]:
    """Copies the PC06 fields the model filled correctly into state; one limitation per field the user still has to fill."""
    missing: list[str] = []
    if ms.get("audience") in SITUATION_AUDIENCES:
        state["audience"] = ms["audience"]
    else:
        missing.append("audience")
    if ms.get("workingHours") in WORKING_HOURS:
        state["workingHours"] = ms["workingHours"]
    else:
        missing.append("workingHours")
    raw = ms.get("assumption") if isinstance(ms.get("assumption"), dict) else {}
    assumption: dict = {}
    for key, limit in _ASSUMPTION_LIMITS.items():
        # Validated editor values are plain text. The Markdown cleaner is for model output only.
        text = selected.get(f"assumption.{key}") or to_plain_text(raw.get(key), limit)
        if text:
            assumption[key] = text
    people = raw.get("peoplePresent")
    if isinstance(people, int) and not isinstance(people, bool) and 0 <= people <= 100_000:
        assumption["peoplePresent"] = people
    if len(assumption) == 4:
        state["assumption"] = assumption
    else:
        missing.append("assumption")
    return [
        f"Chưa đề xuất được {_SITUATION_FIELD_NAMES[field]}; hãy điền trước khi gửi thẩm định." for field in missing
    ]


def build_bim_anchors(ids: list[str], bim: BimPin) -> list[BimAnchor]:
    anchors = {a.ifc_global_id: a.semantic_type for a in bim.anchors}
    floors = {f.ifc_global_id for f in bim.floors if f.ifc_global_id}
    out: list[BimAnchor] = []
    seen: set[str] = set()
    for gid in ids if isinstance(ids, list) else []:
        if not isinstance(gid, str) or gid in seen:
            continue
        if gid in anchors:
            entity = anchors[gid]
        elif gid in floors:
            entity = "IfcBuildingStorey"
        else:
            continue
        seen.add(gid)
        out.append(BimAnchor(ifc_global_id=gid, entity_type=entity, revision_id=bim.revision_id))
    return out


_FLAG_RULES = {
    "EXIT_MAPPING_MISSING": ("exit-mapping", "Mô hình chưa xác định được lối thoát (cửa, cầu thang, dốc); cần kiểm tra thủ công."),
    "FLOOR_MAPPING_INCOMPLETE": ("floor-mapping", "Ánh xạ tầng của mô hình chưa đầy đủ; một số phần tử có thể thiếu tầng."),
    "SEMANTIC_MAPPING_EMPTY": ("semantic-mapping", "Mô hình không có ánh xạ ngữ nghĩa; không có anchor để gắn đối tượng."),
    "RUNTIME_CATALOG_EMPTY": ("runtime-catalog", "Danh mục runtime trống; không thể dùng capability cho Hazard, Npc, Equipment."),
    "ANCHORS_TRUNCATED": ("anchors-truncated", "Danh sách anchor bị cắt bớt; có thể thiếu phần tử của mô hình."),
    "IFC_EXIT_UNKNOWN": ("ifc-exit", "Không rõ lối thoát trong dữ liệu IFC; cần kiểm tra thủ công."),
}
_EXIT_FLAGS = ("EXIT_MAPPING_MISSING", "IFC_EXIT_UNKNOWN")


def rule_results_from_flags(bim: BimPin) -> list[RuleResult]:
    codes = {q.code for q in bim.quality_flags}
    results = [
        RuleResult(rule_id=_FLAG_RULES[c][0], outcome="flag", reason=_FLAG_RULES[c][1]) for c in _FLAG_RULES if c in codes
    ]
    if not any(c in codes for c in _EXIT_FLAGS) and any(a.semantic_type == "IfcDoor" for a in bim.anchors):
        results.append(RuleResult(
            rule_id="exit-mapping", outcome="pass",
            reason="Mô hình có cửa được ánh xạ; đây chỉ là quan sát, không phải kết luận tuân thủ.",
        ))
    return results


_SELECTED_FIELDS = {
    "audience": "đối tượng luyện tập", "workingHours": "khung giờ",
    "assumption.time": "thời gian", "assumption.location": "vị trí",
    "assumption.cause": "nguyên nhân", "assumption.peoplePresent": "số người",
}


def apply_selected(raw: dict, selected: dict) -> tuple[dict, list[str]]:
    """Only typed PC06 fields may override a draft. Never mutate the model response."""
    out = dict(raw) if isinstance(raw, dict) else {}
    assumption = out.get("assumption")
    if any(key.startswith("assumption.") for key in selected):
        out["assumption"] = dict(assumption) if isinstance(assumption, dict) else {}
    changed = []
    for key in _SELECTED_FIELDS:
        if key not in selected:
            continue
        value = selected[key]
        parent, dot, child = key.partition(".")
        target, field = (out["assumption"], child) if dot else (out, parent)
        if type(target.get(field)) is not type(value) or target[field] != value:
            changed.append(key)
        target[field] = value
    return out, changed


_PEOPLE = re.compile(
    r"\b(?:(?:so nguoi|people present)\s*(?:la|is|:|=)?\s*(\d{1,6})|"
    r"(\d{1,6})\s*(?:nguoi|hoc vien|hoc sinh|sinh vien|cu dan|nhan vien|people|persons|occupants))\b"
)
_GROUP_BEFORE = re.compile(r"\b(?:nhom|to|doi|group|team)(?: (?:co|gom|la|of))?\s*[:=]?\s*$")
_GROUP_AFTER = re.compile(r"\s*(?:/|moi |mot |per )\s*(?:nhom|to|doi|group|team)\b")


def _wrong_headcount(text: str, total: int) -> bool:
    for match in _PEOPLE.finditer(text):
        count = int(match[1] or match[2])
        if count == total:
            continue
        # A group may be smaller than the total. It cannot exceed it, even for a zero-person draft.
        if count < total and (
            _GROUP_BEFORE.search(text, 0, match.start()) or _GROUP_AFTER.match(text, match.end())
        ):
            continue
        return True
    return False


def _remove_stale_prose(state: dict, selected: dict, plan: dict, model: dict, narrative: list[str]) -> list[str]:
    """Drop conflicting titles and labels. Report fields that require the caller to replace the narrative."""
    previous = model.get("assumption") if isinstance(model, dict) else None
    patterns: list[tuple[str, re.Pattern]] = []
    for field in _ASSUMPTION_LIMITS:
        key = f"assumption.{field}"
        if key not in selected:
            continue
        # Either the saved plan or the model may still be cited after a structured override.
        old_values = [plan.get(key), previous.get(field) if isinstance(previous, dict) else None]
        for value in old_values:
            if not isinstance(value, str) or not value.strip():
                continue
            pattern = re.compile(r"(?<!\w)" + re.escape(normalize(value)) + r"(?!\w)")
            if not pattern.search(normalize(selected[key])):
                patterns.append((key, pattern))

    stale = set()

    def conflict(text: str) -> bool:
        text = normalize(text)
        hits = {key for key, pattern in patterns if pattern.search(text)}
        people = "assumption.peoplePresent"
        if people in selected and _wrong_headcount(text, selected[people]):
            hits.add(people)
        stale.update(hits)
        return bool(hits)

    for text in narrative:
        conflict(text)
    if conflict(state.get("name", "")):
        del state["name"]
    for obj in state.get("objects", []):
        if conflict(obj.get("label", "")):
            del obj["label"]
    return [key for key in _SELECTED_FIELDS if key in stale]


def _selection_note(changes: list[str], selected: dict) -> str:
    names = [
        f"số người là {selected[key]}" if key == "assumption.peoplePresent" else _SELECTED_FIELDS[key]
        for key in changes
    ]
    return "Đã giữ " + ", ".join(names) + " theo lựa chọn của bạn. Hãy kiểm tra lại bố trí trước khi lưu."


def run_scenario_draft(
    req: AdapterRequest, prepared: PreparedSources, deps: PipelineDeps, budget: int | None
) -> AdapterResponse:
    bim = req.bim
    if bim is None:
        raise refuse("AI_REVISION_NOT_PINNED", "ScenarioDraft requires a pinned BIM revision")
    rules = rule_results_from_flags(bim)

    def done(resp: AdapterResponse) -> AdapterResponse:
        resp.rule_results = rules
        return resp

    g = ground(req, prepared, deps, budget, DRAFT_SCHEMA, {"bim": bim_summary(bim)})
    if not isinstance(g, Grounded):
        return done(g)
    p = parse_grounded(req, g, _DRAFT_REQUIRED)
    if isinstance(p, AdapterResponse):
        return done(p)

    notes_raw = p.raw["notes"] if isinstance(p.raw["notes"], str) and p.raw["notes"].strip() else p.raw["answer"]
    notes, terminal = vet_text(req, notes_raw, p)
    if terminal:
        return done(terminal)

    anchors = build_bim_anchors(p.raw["bim_anchor_ids"], bim)
    if not anchors:
        return done(_terminal(
            req, "InsufficientEvidence", NO_SOURCE,
            p.limitations + ["Bản nháp không dựa trên anchor nào của BIM đã ghim."], g.llm, p.assumptions,
        ))

    facts = req.supplement.context if req.supplement else None
    selected = (facts.selected_changes.model_dump(by_alias=True, exclude_none=True)
                if facts and facts.selected_changes else {})
    raw = p.raw["state"]
    changes = []
    if selected and bim.infrastructure is not None:
        raw, changes = apply_selected(raw, selected)
    state, state_limits = build_state(raw, bim, selected=selected)
    if selected and bim.infrastructure is not None:
        # build_state may discard an entire incomplete assumption or strip invalid text.
        _, lost = apply_selected(state, selected)
        if lost:
            assumption = raw.get("assumption")
            missing = [
                label for key, label in _SELECTED_FIELDS.items()
                if key.startswith("assumption.") and isinstance(assumption, dict)
                and not str(assumption.get(key.split(".")[1], "")).strip()
            ]
            reason = "Bản nháp chưa giữ được " + ", ".join(_SELECTED_FIELDS[k] for k in lost) + "."
            if missing:
                reason += " Hãy bổ sung " + ", ".join(missing) + "."
            return done(_terminal(req, "InsufficientEvidence", reason, [reason], g.llm))
        prose = [notes, *p.assumptions, *p.limitations, state.get("learnerInstructions", ""),
                 *state.get("learningObjectives", [])]
        plan = facts.plan.model_dump(by_alias=True, exclude_none=True)
        stale = _remove_stale_prose(state, selected, plan, p.raw["state"], prose)
        changes.extend(key for key in stale if key not in changes)
    if changes or (selected and bim.infrastructure is None):
        # Do not return prose written for conflicting values, even in the learner instructions.
        notes = (_selection_note(changes, selected) if changes else
                 "Chưa áp dụng lựa chọn vì bản nháp chưa gắn với hạ tầng PCCC đã khóa.")
        state_limits.insert(0, notes)
        p.assumptions = []
        p.limitations = []
        state.pop("learnerInstructions", None)
        state.pop("learningObjectives", None)
    return done(AdapterResponse(
        request_id=req.request_id, response_type=req.response_type, status="NeedsUserEdit",
        recommendation=notes, scenario_draft=ScenarioDraftOut(state=state, notes=notes), bim_anchors=anchors,
        citations=p.citations, rule_results=rules, confidence="medium", assumptions=p.assumptions,
        limitations=clean_list(state_limits + p.limitations), usage=to_usage(g.llm, req.limits),
    ))
