"""Project one linear Ironmate FCPXML tree onto Motion's existing media lanes."""
from fractions import Fraction
from pathlib import Path
import re
import wave


def _time(value):
    if not re.fullmatch(r"-?[0-9]{1,19}(?:/[1-9][0-9]{0,9})?s", value):
        raise ValueError(f"Invalid FCPXML time: {value}")
    return Fraction(value[:-1])


def _children(node, allowed):
    for child in node["children"]:
        if child["kind"] == "text" and not child["text"].strip():
            continue
        name = child.get("name")
        if child["kind"] != "element" or name not in allowed:
            raise ValueError(f"Unsupported FCPXML instruction: {name or child['kind']}")
        yield child


def _one(node, name):
    rows = list(_children(node, {name}))
    if len(rows) != 1:
        raise ValueError(f"Expected one FCPXML {name}")
    return rows[0]


def project(tree, bindings):
    from vendor.ironlib.xml_structure import structure_to_fcpxml

    structure_to_fcpxml(tree)  # Validate imported TOON trees with Ironmate too.
    root = _one(tree, "fcpxml")
    resources = {}
    projects = []
    for node in _children(root, {"resources", "library", "project", "event"}):
        if node["name"] == "resources":
            for item in _children(node, {"format", "asset"}):
                key = item["attributes"].get("id")
                if not key or key in resources:
                    raise ValueError("Missing or duplicate FCPXML resource id")
                resources[key] = item
            continue
        if node["name"] == "library":
            node = _one(node, "event")
        projects.append(_one(node, "project") if node["name"] == "event" else node)
    if len(projects) != 1:
        raise ValueError("Expected one FCPXML project")
    seq = _one(projects[0], "sequence")
    attrs = seq["attributes"]
    fmt = resources.get(attrs.get("format"))
    if not fmt or fmt["name"] != "format":
        raise ValueError("Unknown sequence format")
    frame = _time(fmt["attributes"].get("frameDuration", ""))
    if frame <= 0:
        raise ValueError("Invalid frameDuration")
    origin = _time(attrs.get("tcStart", "0s"))
    cursor = Fraction(0)
    meta = {"frameDuration": str(frame), "tcStart": str(origin), "edits": []}
    plan = {"schema": "portfolio-video-plan/1", "speech": [], "visuals": [], "sfx": [], "fcpxml": meta}
    paths = dict(bindings)
    if len(paths) != len(bindings):
        raise ValueError("Duplicate --asset")
    used = set()
    visuals, effects = [], []
    for clip in _children(_one(seq, "spine"), {"asset-clip", "gap"}):
        list(_children(clip, set()))
        a = clip["attributes"]
        unknown = a.keys() - {"offset", "duration", "start", "ref", "name", "uid", "format", "lane"}
        if unknown or a.get("lane", "0") != "0":
            raise ValueError(f"Unsupported FCPXML attributes: {sorted(unknown) or ['lane']}")
        start = _time(a["offset"]) - origin if "offset" in a else cursor
        end = start + _time(a.get("duration", ""))
        first, last = (round(t * 1_000_000) for t in (start, end))
        if start < cursor or last <= first or last > 2**53 - 1:
            raise ValueError("Overlapping, negative or unrepresentable FCPXML interval")
        cursor = end
        edit = {"kind": clip["name"], "start": str(start), "end": str(end)}
        meta["edits"].append(edit)
        if clip["name"] == "gap":
            continue
        ref = a.get("ref")
        asset = resources.get(ref)
        if not asset or asset["name"] != "asset" or ref not in paths:
            raise ValueError(f"Missing asset or --asset binding: {ref}")
        info = asset["attributes"]
        media = list(_children(asset, {"media-rep"}))
        edit.update(ref=ref, sources=[info["src"]] if "src" in info else
                    [m["attributes"].get("src", "") for m in media])
        if _time(a.get("start", "0s")) != _time(info.get("start", "0s")):
            raise ValueError("Unsupported FCPXML source trim")
        path = Path(paths[ref])
        used.add(ref)
        row = dict(label=path.name, start_us=first, duration_us=last-first)
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and info.get("hasAudio") != "1":
            visuals.append(path)
            plan["visuals"].append(row)
        elif path.suffix.lower() == ".wav" and info.get("hasVideo") != "1":
            try:
                with wave.open(str(path)) as wav:
                    if wav.getnframes() + 1 < (end - start) * wav.getframerate():
                        raise ValueError(f"WAV shorter than edit: {ref}")
            except (wave.Error, EOFError) as exc:
                raise ValueError(f"Invalid PCM WAV: {ref}") from exc
            effects.append((path, first / 1_000_000))
            plan["sfx"].append(row)
        else:
            raise ValueError(f"Unsupported asset {ref}: expected still image or WAV")
    if len(visuals) + len(effects) > 512:
        raise ValueError("PSWB timeline clip limit exceeded")
    total = _time(attrs["duration"]) if "duration" in attrs else cursor
    if total < cursor or not used or used != paths.keys() or total > 300:
        raise ValueError("Invalid sequence duration, empty spine or unused --asset")
    meta["duration"] = str(total)
    plan["duration_us"] = round(total * 1_000_000)
    return plan, visuals, effects
