"""Editable stick-layout projections from the existing authored scene TOON.

SSIS spatial_paths resolves named anchors and DRAW renders the paths. Coordinates
are schematic units, not anatomy, field-of-view measurements, or real-world data.
"""
from __future__ import annotations

import copy
import math

SCHEMA = "stick-layout/1"
POSES = ("standing", "sitting")


def _number(value, name, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError(f"{name} must be finite in [{low}, {high}]")
    return float(value)


def _label(value, name):
    if (not isinstance(value, str) or not value.strip() or len(value) > 64
            or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value)):
        raise ValueError(f"{name} must be nonempty printable text")
    return value


def _frames(replay):
    preview = replay["preview"]
    if preview["revision"] != "stick-scene/1" or len(preview["frames"]) != 5:
        raise ValueError("unsupported stick replay")
    return preview["frames"]


def pose_templates(replay):
    """Project the first frame's body/chair paths without reauthoring vertices."""
    spatial = _frames(replay)[0]["screen"]["spatial"]
    result = {}
    for pose, indices, ray, mirror in (
        ("standing", (0, 1), spatial["elements"][-2], 1),
        ("sitting", (2, 3, 4), spatial["elements"][-1], -1),
    ):
        eye = ray["points"][0]
        def offset(point):
            return [(point[0] - eye[0]) * mirror, point[1]]
        glyph = []
        for i in indices:
            el = copy.deepcopy(spatial["elements"][i])
            if el["type"] == "circle":
                el["center"] = offset(el["center"])
            elif el["type"] == "polyline":
                el["points"] = [offset(p) for p in el["points"]]
            else:
                raise ValueError("unsupported stick body template")
            glyph.append(el)
        result[pose] = (glyph, eye[1])
    return result


def _angle(a, b):
    return None if a == b else math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))


def default_layout(replay, preset=0):
    """Derive four two-person presets from the existing five-scene replay."""
    if type(preset) is not int or not 0 <= preset < 4:
        raise ValueError("preset must select a two-person scene")
    frame = _frames(replay)[preset]
    rays = frame["screen"]["spatial"]["elements"][-2:]
    starts = [r["points"][0] for r in rays]
    templates = pose_templates(replay)
    poses = ("standing", "sitting") if preset < 2 else ("sitting", "standing")
    faces = ("right", "left") if preset < 3 else ("right", "right")
    actors = []
    for i, ray in enumerate(rays):
        a, b = ray["points"]
        angle = _angle(a, b)
        target_angle = _angle(a, starts[1-i])
        target = (target_angle is not None and angle is not None
                  and abs((angle-target_angle+180) % 360-180) < 1e-8)
        actor = {"id": f"p{i+1}", "label": ray["name"].split("→", 1)[0],
                 "pose": poses[i], "x": a[0], "y": a[1]-templates[poses[i]][1],
                 "facing": faces[i], "color": ray["color"]}
        actor["gaze"] = {"target": f"p{2-i}"} if target else {"angle_deg": angle}
        actors.append(actor)
    return {"schema": SCHEMA, "title": frame["label"], "actors": actors}


def _layout(record):
    if (not isinstance(record, dict) or set(record) != {"schema", "title", "actors"}
            or record["schema"] != SCHEMA or not isinstance(record["actors"], list)
            or not 1 <= len(record["actors"]) <= 8):
        raise ValueError("expected stick-layout/1 with one to eight actors")
    title = _label(record["title"], "title")
    actors, seen = [], set()
    keys = {"id", "label", "pose", "x", "y", "facing", "color", "gaze"}
    for actor in record["actors"]:
        if not isinstance(actor, dict) or set(actor) != keys:
            raise ValueError("unsupported actor fields")
        identifier = _label(actor["id"], "id")
        if identifier in seen:
            raise ValueError("actor ids must be unique")
        seen.add(identifier)
        if actor["pose"] not in POSES or actor["facing"] not in ("left", "right"):
            raise ValueError("unsupported pose or facing")
        color = actor["color"]
        if (not isinstance(color, str) or len(color) != 7 or color[0] != "#"
                or any(c not in "0123456789abcdefABCDEF" for c in color[1:])):
            raise ValueError("color must be #RRGGBB")
        gaze = actor["gaze"]
        if not isinstance(gaze, dict) or set(gaze) not in ({"target"}, {"angle_deg"}):
            raise ValueError("gaze requires a person target or absolute angle")
        if "target" in gaze:
            gaze = {"target": _label(gaze["target"], "target")}
            if gaze["target"] == identifier:
                raise ValueError("self gaze target is not allowed")
        else:
            gaze = {"angle_deg": _number(gaze["angle_deg"], "angle", -180, 180)}
        actors.append({**actor, "label": _label(actor["label"], "label"),
                       "x": _number(actor["x"], "x", -20, 20),
                       "y": _number(actor["y"], "y", 0, 8), "gaze": gaze})
    if any("target" in a["gaze"] and a["gaze"]["target"] not in seen for a in actors):
        raise ValueError("unknown gaze target")
    return {"schema": SCHEMA, "title": title, "actors": actors}


def project_layout(record, replay):
    """Return normalized actors, exact gaze observations and one spatial spec.

    A coincident target has an undefined direction, not a false zero angle.
    """
    layout = _layout(record)
    templates = pose_templates(replay)
    actors = layout["actors"]
    anchors = {a["id"]: [a["x"], a["y"]] for a in actors}
    eyes = {a["id"]: [a["x"], a["y"] + templates[a["pose"]][1]] for a in actors}
    labels = {a["id"]: a["label"] for a in actors}
    elements, observations = [], []
    for actor in actors:
        aid, name = actor["id"], actor["label"]
        glyph, _ = templates[actor["pose"]]
        mirror = 1 if actor["facing"] == "right" else -1
        def ref(point):
            return {"anchor": aid, "offset": [mirror*point[0], point[1]]}
        for el in copy.deepcopy(glyph):
            chair = el["name"].startswith("椅子")
            el["name"] = name + ("（椅子）" if chair else "（頭）" if el["type"] == "circle" else "（体・手足）")
            if not chair:
                el["color"] = actor["color"]
            if el["type"] == "circle":
                el["center"] = ref(el["center"])
            else:
                el["points"] = [ref(p) for p in el["points"]]
            elements.append(el)
        origin = eyes[aid]
        gaze = actor["gaze"]
        target = gaze.get("target")
        if target is None:
            angle = gaze["angle_deg"]
            rad = math.radians(angle)
            end = [origin[0]+2*math.cos(rad), origin[1]+2*math.sin(rad)]
            target_name, distance = "指定方向", None
        else:
            location = eyes[target]
            angle = _angle(origin, location)
            distance = math.dist(origin, location)
            end = [(a+b)/2 for a,b in zip(origin, location)]
            target_name = labels[target]
        observations.append({"actor": aid, "target": target, "origin": origin,
                             "angle_deg": angle, "distance": distance,
                             "status": "undefined" if angle is None else "ok"})
        if angle is not None:
            elements.append({"type": "line", "name": f"{name}→{target_name} {angle:.1f}°",
                             "points": [origin, end], "color": actor["color"], "width": 3, "dash": "dash"})
    elements.insert(0, {"type": "line", "name": "床（模式）",
                       "points": [[min(a["x"] for a in actors)-1, 0], [max(a["x"] for a in actors)+1, 0]],
                       "color": "#8795a2", "width": 2, "dash": "solid"})
    return {"layout": layout, "gazes": observations, "spatial": {
        "title": layout["title"], "x_title": "横の位置（模式座標）",
        "y_title": "高さ（模式座標）", "show_anchors": False, "legend_orientation": "h",
        "anchors": anchors, "elements": elements}}


def experience_state(value):
    """Validate the single authored scenario or its edited runtime state."""
    if (not isinstance(value, dict) or set(value) != {"schema", "title", "stage", "senses", "actors", "steps", "selected", "step"}
            or value["schema"] != "stick-experience/1"):
        raise ValueError("expected stick-experience/1")
    title = _label(value["title"], "title")
    stage, senses = value["stage"], value["senses"]
    if not isinstance(stage, dict) or set(stage) != {"width_m", "height_m"}:
        raise ValueError("stage dimensions required")
    width = _number(stage["width_m"], "width", 1, 30)
    height = _number(stage["height_m"], "height", 1, 30)
    if not isinstance(senses, dict) or set(senses) != {"fov_deg", "range_m", "near_sound_m"}:
        raise ValueError("one shared sensory model required")
    fov = _number(senses["fov_deg"], "field of view", 10, 180)
    reach = _number(senses["range_m"], "view distance", .5, 30)
    near = _number(senses["near_sound_m"], "minimum sound distance", .1, 2)
    if not isinstance(value["actors"], list) or not 2 <= len(value["actors"]) <= 8:
        raise ValueError("two to eight actors required")
    actors, seen = [], set()
    for a in value["actors"]:
        if not isinstance(a, dict) or set(a) != {"id", "role", "x_m", "y_m", "heading_deg"}:
            raise ValueError("actor position and role required; sensory specs are shared")
        aid = _label(a["id"], "actor id")
        if aid in seen:
            raise ValueError("duplicate actor id")
        seen.add(aid)
        actors.append({"id": aid, "role": _label(a["role"], "role"),
                       "x_m": _number(a["x_m"], "x", 0, width),
                       "y_m": _number(a["y_m"], "y", 0, height),
                       "heading_deg": _number(a["heading_deg"], "heading", -180, 180)})
    if not isinstance(value["steps"], list) or not 1 <= len(value["steps"]) <= 32:
        raise ValueError("one to 32 rehearsal steps required")
    steps = []
    for step in value["steps"]:
        if (not isinstance(step, dict) or set(step) != {"speaker", "focus", "kind", "cue", "reply", "power_w"}
                or not isinstance(step["focus"], str) or step["focus"] not in seen
                or step["kind"] not in ("voice", "action", "spotlight")):
            raise ValueError("rehearsal step requires a cue kind and known focus")
        if step["kind"] == "voice":
            if not isinstance(step["speaker"], str) or step["speaker"] not in seen:
                raise ValueError("voice requires a known speaker")
            power = _number(step["power_w"], "sound power", 1e-12, .01)
        else:
            if step["speaker"] is not None or step["power_w"] is not None:
                raise ValueError("visual cue has no modelled sound source")
            power = None
        steps.append({**step, "cue": _label(step["cue"], "cue"), "reply": _label(step["reply"], "reply"),
                      "power_w": power})
    if not isinstance(value["selected"], str) or value["selected"] not in seen or type(value["step"]) is not int or not 0 <= value["step"] < len(steps):
        raise ValueError("choose an existing role and rehearsal step")
    return {"schema": value["schema"], "title": title,
            "stage": {"width_m": width, "height_m": height},
            "senses": {"fov_deg": fov, "range_m": reach, "near_sound_m": near},
            "actors": actors, "steps": steps, "selected": value["selected"], "step": value["step"]}


def move_experience(value, dx_m=0, dy_m=0, turn_deg=0):
    """Move only the currently selected actor; reject moves through the room bounds."""
    state = experience_state(value)
    displacement = [_number(dx_m, "dx", -30, 30), _number(dy_m, "dy", -30, 30)]
    turn = _number(turn_deg, "turn", -360, 360)
    a = next(a for a in state["actors"] if a["id"] == state["selected"])
    a["x_m"] += displacement[0]
    a["y_m"] += displacement[1]
    a["heading_deg"] = (a["heading_deg"] + turn + 180) % 360 - 180
    return experience_state(state)


def _relative(angle, heading):
    return (angle-heading+180) % 360-180


def _xy(actor):
    return [actor["x_m"], actor["y_m"]]


def _fov_points(origin, heading, half, radius, width, height):
    """Sample a sector bounded by the room for the illustration, not the test."""
    points = [origin]
    for i in range(41):
        angle = math.radians(heading-half+2*half*i/40)
        dx, dy = math.cos(angle), math.sin(angle)
        limits = [radius]
        for coordinate, direction, bound in ((origin[0], dx, width), (origin[1], dy, height)):
            if direction > 1e-12:
                limits.append((bound-coordinate)/direction)
            elif direction < -1e-12:
                limits.append(-coordinate/direction)
        length = min(limits)
        points.append([min(width, max(0.0, origin[0]+length*dx)),
                       min(height, max(0.0, origin[1]+length*dy))])
    return points


def project_experience(value):
    """Role-dependent visibility and ideal free-field dB from one scenario record."""
    from ssislib.sound_intensity_reference import spherical_sound_intensity, sound_intensity_level

    state = experience_state(value)
    actors = {a["id"]: a for a in state["actors"]}
    selected, step = actors[state["selected"]], state["steps"][state["step"]]
    speaker = actors.get(step["speaker"])
    focus = actors[step["focus"]]
    origin = _xy(selected)
    senses, stage = state["senses"], state["stage"]
    half, reach = senses["fov_deg"]/2, senses["range_m"]
    rows = []
    for actor in state["actors"]:
        if actor["id"] == selected["id"]:
            continue
        point = _xy(actor)
        distance = math.dist(origin, point)
        bearing = _angle(origin, point)
        relative = None if bearing is None else _relative(bearing, selected["heading_deg"])
        visible = None if relative is None else distance <= reach and abs(relative) <= half + 1e-10
        rows.append({"actor": actor["id"], "role": actor["role"], "distance_m": distance,
                     "bearing_deg": bearing, "relative_deg": relative, "in_view": visible})
    sound = {"speaker": step["speaker"], "distance_m": None, "intensity_w_m2": None,
             "level_db": None, "status": "no_source"}
    if speaker is not None:
        source = _xy(speaker)
        distance = math.dist(origin, source)
        sound.update(distance_m=distance, status="self" if speaker["id"] == selected["id"] else "too_near")
        if speaker["id"] != selected["id"] and distance >= senses["near_sound_m"]:
            intensity = spherical_sound_intensity(step["power_w"], distance)
            sound.update(intensity_w_m2=intensity, level_db=sound_intensity_level(intensity), status="estimated")
    candidate = next((row for row in rows if row["actor"] == focus["id"]), None)
    attention = {"focus": focus["id"], "role": focus["role"], "kind": step["kind"],
                 "in_view": candidate["in_view"] if candidate else None,
                 "can_turn": candidate is not None and candidate["bearing_deg"] is not None}
    w, h = stage["width_m"], stage["height_m"]
    elements = [{"type": "polygon", "name": "会場", "points": [[0,0],[w,0],[w,h],[0,h]], "color": "#8795a2"},
                {"type": "polygon", "name": "選択人物の仮定した視野", "points": _fov_points(origin, selected["heading_deg"], half, reach, w, h),
                 "color": "#287bdb", "fill": True, "fillcolor": "#287bdb", "opacity": .20}]
    for actor in state["actors"]:
        point = _xy(actor)
        color = "#287bdb" if actor["id"] == selected["id"] else "#d94f3d" if speaker is not None and actor["id"] == speaker["id"] else "#2c9e6b"
        heading = math.radians(actor["heading_deg"])
        elements.extend([{"type": "circle", "name": actor["role"]+("（自分）" if actor["id"] == selected["id"] else ""),
                          "center": point, "rx": .20, "color": color, "width": 3},
                         {"type": "line", "name": actor["role"]+"の向き",
                          "points": [point, [point[0]+.45*math.cos(heading), point[1]+.45*math.sin(heading)]],
                          "color": color, "width": 3}])
    if step["kind"] in ("action","spotlight"):
        elements.append({"type": "circle", "name": "スポットライト（模式）" if step["kind"] == "spotlight" else "動きの合図（模式）",
                         "center": _xy(focus), "rx": .48, "color": "#b87920", "dash": "dash", "width": 3})
    if sound["status"] == "estimated":
        elements.append({"type": "line", "name": f"音の距離 {distance:.2f} m / {sound['level_db']:.1f} dB",
                         "points": [source, origin], "color": "#d94f3d", "dash": "dash", "width": 2})
    return {"state": state, "step": step, "view": rows, "sound": sound, "attention": attention, "spatial": {
        "title": selected["role"] + "の立場 — " + state["title"],
        "x_title": "会場の横 [m]", "y_title": "会場の奥行 [m]",
        "show_anchors": False, "legend_orientation": "h", "elements": elements}}


def apply_experience(value, action):
    """Reversible UI actions; no autonomous attention prediction or stored history."""
    state = experience_state(value)
    if not isinstance(action, dict):
        raise ValueError("expected an action record")
    kind = action.get("kind")
    if kind == "select" and set(action) == {"kind", "id"}:
        state["selected"] = action["id"]
    elif kind == "step" and set(action) == {"kind", "index"}:
        state["step"] = action["index"]
    elif kind == "move" and set(action) == {"kind", "dx_m", "dy_m", "turn_deg"}:
        return move_experience(state, action["dx_m"], action["dy_m"], action["turn_deg"])
    elif kind == "focus" and set(action) == {"kind"}:
        actors = {a["id"]: a for a in state["actors"]}
        current = actors[state["selected"]]
        target = actors[state["steps"][state["step"]]["focus"]]
        angle = _angle(_xy(current), _xy(target))
        if angle is None:
            raise ValueError("cue direction is undefined")
        current["heading_deg"] = angle
    else:
        raise ValueError("unsupported rehearsal action")
    return experience_state(state)


def render_experience(value, action=None):
    """DRAW is the one renderer; browser and desktop can consume the same result."""
    import dragowing
    state = experience_state(value) if action is None else apply_experience(value, action)
    result = project_experience(state)
    result["svg"] = dragowing.figure_svg(dragowing.spatial_figure(**result["spatial"])).decode("utf-8")
    return result
