"""🧭 行政手続き候補ナビ: from everyday words and the facts at hand back to the procedures that may fit.

The procedures, their conditions, estimates, papers, official links and sources are the manuscript's (``docs/procedures.md``, Markdown
＋TOON); this file holds no rule of any procedure. PythDRagoras decides (``vendor/pythdragoras_conditions.py`` compares one condition,
``vendor/pythdragoras_observable_choice.py`` says true / unknown / false of a procedure): here its answers are only put in order --
what cannot apply is taken away first, the rest is split into 見込みあり and 要確認, and the next question is the one that decides the most
of them for the least trouble. The page's Python room runs ``act``; nothing typed leaves the device, and the answers are kept only in a file the person saves.
"""
import ast
import html
import itertools
import json
import operator
import re
import unicodedata
from pathlib import Path
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TOOL = "procedure-guide"
ROOM = "tools/procedure-guide/python.json"
SOURCE_RECHECK_DAYS, SOURCE_BATCH_LIMIT = 7, 150
SOURCE_SCHEDULE_GRACE_DAYS = 1
FRESHNESS_WORD_FALLBACK = {
  "held_stale": "⏸ Source receipt expired (estimate on hold)",
  "stale": "⚠️ The previous matching receipt is older than the refresh allowance; this is not evidence of a rule change.",
  "matched": "Last successful match",
  "copy_refreshed": "Source receipt dates refreshed. Please try the operation again.",
  "receipt_date_unknown": "⚠️ The automated observation date is unknown or invalid; freshness is unconfirmed."
}
OPEN = 10 ** 12            # ♾️ the far end of「◯円以上」; an estimate that reaches it is shown open-ended
KINDS = {"money": "💰", "tax": "🧾", "relief": "🪶", "service": "🤝", "duty": "⏰"}

_ATOM = re.compile(r"(\w+) (=|!=|<=|>=|<|>|in) (\S+)")
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
        ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Eq: operator.eq}


def validate_https_url(url: object, *, label: str = "url") -> str:
    """Allow only absolute ``https://`` URLs without whitespace, control chars, or userinfo."""
    if not isinstance(url, str) or not url or not url.startswith("https://"):
        raise ValueError(f"🧭 許可されない外部リンクURL ({label}): {url!r}")
    if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F or unicodedata.category(ch) == "Cc" for ch in url):
        raise ValueError(f"🧭 許可されない外部リンクURL ({label}): {url!r}")
    try:
        parsed = urlsplit(url)
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"🧭 許可されない外部リンクURL ({label}): {url!r}") from exc
    if parsed.scheme != "https" or not parsed.netloc or not parsed.hostname or parsed.username is not None or parsed.password is not None:
        raise ValueError(f"🧭 許可されない外部リンクURL ({label}): {url!r}")
    return url


def validate_program_urls(programs, *, allow_source_receipt=False) -> list[str]:
    """Validate external URLs; only an explicit source-only receipt may omit the required form."""
    checked: list[str] = []
    for row in programs:
        pid = row.get("id", "<unknown>")
        if not (allow_source_receipt and set(row) == {"id", "sources"}):
            form = row.get("form")
            if not isinstance(form, dict) or "url" not in form:
                raise ValueError(f"🧭 許可されない外部リンクURL ({pid}.form): missing form URL")
            checked.append(validate_https_url(form["url"], label=f"{pid}.form"))
        if row.get("online"):
            checked.append(validate_https_url(row["online"]["url"], label=f"{pid}.online"))
        for idx, source in enumerate(row.get("sources", ())):
            checked.append(validate_https_url(source["url"], label=f"{pid}.sources[{idx}]"))
        for p_idx, place in enumerate(row.get("places", ())):
            place_id = place.get("id", p_idx)
            if place.get("form"):
                checked.append(validate_https_url(place["form"]["url"], label=f"{pid}.places[{place_id}].form"))
            if place.get("online"):
                checked.append(validate_https_url(place["online"]["url"], label=f"{pid}.places[{place_id}].online"))
            for s_idx, source in enumerate(place.get("sources", ())):
                checked.append(validate_https_url(source["url"], label=f"{pid}.places[{place_id}].sources[{s_idx}]"))
    return checked


# ── 🧮 facts, conditions and estimates; a number may be a range (low, high) ──────────────────────────────────────────

def condition(text: str) -> tuple[str, str, object]:
    """「事実 演算子 値」 as (fact, operator, value); ``in`` takes a|b|c."""
    hit = _ATOM.fullmatch(text)
    if not hit:
        raise ValueError(f"🧭 条件の書き方: {text}")
    fact, op, value = hit.groups()
    if op == "in":
        return fact, op, tuple(value.split("|"))
    number = re.fullmatch(r"-?\d+(\.\d+)?", value)
    return fact, {"=": "=="}.get(op, op), (float(value) if number[1] else int(value)) if number else value


def holds(text: str, facts: dict):
    """True / False, or None while the fact is not known or its range lies on both sides of the line (PythDRagoras says which)."""
    from pythdragoras_conditions import compare_condition, disjunction
    fact, op, value = condition(text)
    known = facts.get(fact)
    seen = {fact: {"min": known[0], "max": known[1]} if isinstance(known, (list, tuple)) else known}
    return disjunction(compare_condition(seen, {"col": fact, "op": "==" if op == "in" else op, "value": one}) for one in (value if op == "in" else (value,)))


def names_in(expression: str) -> set[str]:
    return {node.id for node in ast.walk(ast.parse(expression, mode="eval")) if isinstance(node, ast.Name)} - {"min", "max"}


def value_of(expression: str, facts: dict):
    """The manuscript's arithmetic only: numbers, facts, + - * / //, min, max, one comparison and ``A if 条件 else B``."""
    def go(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Name):
            return facts[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -go(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](go(node.left), go(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _OPS:
            return _OPS[type(node.ops[0])](go(node.left), go(node.comparators[0]))
        if isinstance(node, ast.IfExp):
            return go(node.body) if go(node.test) else go(node.orelse)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("min", "max") and not node.keywords:
            return (min if node.func.id == "min" else max)(*map(go, node.args))
        raise ValueError(f"🧭 概算の式に使えない書き方: {ast.unparse(node)}")
    return go(ast.parse(expression, mode="eval").body)


def estimate(expression: str, facts: dict, cuts: dict):
    """((lowest, highest), []) of an estimate, or (None, the facts it lacks): a branch not taken lacks nothing. A range is tried at its
    ends and at every line drawn inside it, so a step in the rule between the two ends is not missed."""
    names = sorted(names_in(expression) & {name for name, known in facts.items() if known is not None})
    lines = {node.value for node in ast.walk(ast.parse(expression, mode="eval")) if isinstance(node, ast.Constant)}
    tried = []
    for name in names:
        known = facts[name]
        if isinstance(known, (list, tuple)):
            low, high = known
            inside = {at for line in (*lines, *cuts.get(name, ())) for at in (line - 1, line) if low < at < high}
            tried.append(sorted({low, high, *inside}))
        else:
            tried.append([known])
    found, lacks = [], {}
    for row in itertools.islice(itertools.product(*tried), 4096):
        try:
            found.append(value_of(expression, dict(zip(names, row))))
        except KeyError as missing:
            lacks[missing.args[0]] = True
    return (None, list(lacks)) if lacks else ((min(found), max(found)), [])


# ── 🧭 the guide ─────────────────────────────────────────────────────────────────────────────────────────────────────

class Guide:
    """The manuscript's tables, ready to ask. ``events``, ``facts``, ``says`` and ``programs`` are its rows as written."""

    def __init__(self, data: dict):
        from pythdragoras_observable_choice import ObservableChoice, Prototype
        self.events = {row["id"]: row for row in data["events"]}
        self.facts = {row["id"]: {**row, "options": self._options(row)} for row in data["facts"]}
        self.says, self.programs = data["says"], {row["id"]: row for row in data["programs"]}
        validate_program_urls(data["programs"])
        self.freshness_days = data.get("source_freshness_days")
        self.cuts = {name: self._cuts(row) for name, row in self.facts.items()}
        self.atoms = list(dict.fromkeys(atom for row in data["programs"] for need in row["needs"] for atom in self._atoms(need)))
        known = {**self.events, **self.facts}
        for atom in self.atoms:
            if condition(atom)[0] not in known:
                raise ValueError(f"🧭 facts に無い事実: {atom}")
        soft = dict.fromkeys(atom for row in data["programs"] for need in row["needs"] if self._soft(need) for atom in self._atoms(need))
        bits = {atom: 1 << at for at, atom in enumerate(self.atoms)}
        self.soft = {atom: 1 << at for at, atom in enumerate(soft, len(self.atoms))}     # ❗ said only when it fits: a miss leaves the need open
        self.of = {}                                        # fact → its conditions
        for atom in self.atoms:
            self.of.setdefault(condition(atom)[0], []).append(atom)
        self.choice = ObservableChoice([Prototype(row["id"], must=sum(bits[need] for need in row["needs"] if isinstance(need, str)),
                                                  clauses=tuple(sum((self.soft if self._soft(need) else bits)[atom] for atom in need["any"]) for need in row["needs"] if not isinstance(need, str)))
                                        for row in data["programs"]], max(1, len(self.atoms) + len(soft)), node_budget=1)
        self.bits = bits

    @staticmethod
    def _atoms(need):
        return [need] if isinstance(need, str) else need["any"]

    @staticmethod
    def _soft(need) -> bool:
        """A need with ``else``: nobody is taken away for missing it, because there are exceptions the questions do not cover."""
        return not isinstance(need, str) and "else" in need

    @staticmethod
    def _cuts(row):
        return [int(cut) for cut in str(row["cuts"]).split("|") if cut]

    def _options(self, row) -> list[list]:
        """What a person can press: [label, value]; a number is offered as ranges between its ``cuts`` (whole numbers, so 10万円以上 and
        10万円未満 do not touch)."""
        if row["kind"] == "yesno":
            return [["はい", "yes"], ["いいえ", "no"]]
        if row["kind"] == "choice":
            return [[label, value] for value, _, label in (part.partition(":") for part in row["choices"].split("|"))]
        cuts, unit = self._cuts(row), row["unit"]
        edges = [cut for cut in cuts if cut > 0]
        said = [[f"{shown(edges[0], unit)}未満", [0, edges[0] - 1]]]
        for low, high in zip(edges, edges[1:]):
            said.append([shown(low, unit) if high == low + 1 else f"{shown(low, unit)}〜{shown(high, unit)}未満", low if high == low + 1 else [low, high - 1]])
        said.append([f"{shown(edges[-1], unit)}以上", [edges[-1], OPEN if unit == "円" else max(200, edges[-1] * 4)]])
        if edges[0] == 1:
            said[0] = [shown(0, unit), 0]
        return said

    def masks(self, facts: dict, atoms=None) -> tuple[int, int]:
        active = observed = 0
        for atom in self.atoms if atoms is None else atoms:
            verdict = holds(atom, facts)
            if verdict is not None:
                observed |= self.bits[atom]
                active |= self.bits[atom] if verdict else 0
                if verdict and atom in self.soft:
                    active, observed = active | self.soft[atom], observed | self.soft[atom]
        return active, observed

    def truth(self, facts: dict) -> dict[str, str]:
        active, observed = self.masks(facts)
        return {proto.name: self.choice.evaluate(proto, active, observed) for proto in self.choice.prototypes}

    def open_facts(self, program: dict, facts: dict) -> list[str]:
        """The facts still needed to decide a procedure, in the order its manuscript asks them; a range that straddles the line counts."""
        found = []
        for need in program["needs"]:
            verdicts = [holds(atom, facts) for atom in self._atoms(need)]
            if True not in verdicts:
                found += [condition(atom)[0] for atom, verdict in zip(self._atoms(need), verdicts) if verdict is None]
        return list(dict.fromkeys(found))

    def exceptions(self, program: dict, facts: dict) -> list[str]:
        """❗ What may still let a person in though the usual line says no."""
        return list(dict.fromkeys(need["else"] for need in program["needs"] if self._soft(need) and all(holds(atom, facts) is False for atom in self._atoms(need))))

    def amounts(self, program: dict, facts: dict) -> list[dict]:
        """The estimates that are this person's: ``when`` must all hold, and none of ``unless``."""
        said = lambda text: [holds(atom, facts) for atom in text.split(" & ")] if text else []
        return [row for row in program["amounts"] if all(one is True for one in said(row.get("when"))) and True not in said(row.get("unless"))]

    def started(self, program: dict, facts: dict) -> bool:
        """Whether what happened (the first need) already fits; a procedure nobody hinted at waits behind the list of events."""
        return any(holds(atom, facts) is True for atom in self._atoms(program["needs"][0]))

    def next_question(self, facts: dict, skipped, truth=None, *, today=None):
        """The question whose answer decides the most undecided procedures on average, less the trouble of answering it. With nothing left
        to decide, the facts an estimate of a likely procedure still lacks. None when neither is left to ask."""
        truth = truth or self.truth(facts)
        undecided = [name for name, said in truth.items() if said == "unknown" and self.started(self.programs[name], facts)]
        missing = {name: self.open_facts(self.programs[name], facts) for name in undecided}
        protos = {proto.name: proto for proto in self.choice.prototypes}
        active, observed = self.masks(facts)
        best = None
        for fact in dict.fromkeys(itertools.chain.from_iterable(missing.values())):
            if fact in skipped or fact in facts or fact not in self.facts:
                continue
            row, touched = self.facts[fact], [name for name in undecided if fact in missing[name]]
            decided = 0
            for _, value in row["options"]:
                more, seen = self.masks({fact: value}, self.of[fact])
                decided += sum(self.choice.evaluate(protos[name], active | more, observed | seen) != "unknown" for name in touched)
            gain = decided / len(row["options"]) * 4 + len(touched) - row["cost"]
            if best is None or gain > best[0]:
                best = gain, fact, len(touched)
        if best:
            return {"fact": best[1], "for": "decide", "count": best[2]}
        wanted = {}
        for name, said in truth.items():
            if said == "true":
                for row in [] if source_hold(self, self.programs[name], facts, today or jst_day()) else self.amounts(self.programs[name], facts)[:1]:
                    for fact in estimate(row["expr"], facts, self.cuts)[1]:
                        if fact not in skipped:
                            wanted[fact] = wanted.get(fact, 0) + 1
        if not wanted:
            return None
        fact = max(sorted(wanted), key=lambda name: wanted[name] * 4 - self.facts[name]["cost"])
        return {"fact": fact, "for": "estimate", "count": wanted[fact]}

    def read(self, text: str) -> dict:
        """Everyday words → facts. A row of ``says`` sets what it names; a procedure's own ``words`` only turn its event on. Numbers are
        taken where their unit and a word beside them say what they are."""
        said = unicodedata.normalize("NFKC", text).lower().replace(",", "")
        got = {}
        for row in self.says:
            hit = re.search(row["pattern"], said)
            if hit:
                for pair in row["sets"].split("|"):
                    fact, _, value = pair.partition("=")
                    if value.startswith("$"):
                        value = int(float(hit[1]) * int(value[1:]))
                    elif self.facts.get(fact, {}).get("kind") == "number":
                        value = int(value)
                    got.setdefault(fact, value)
        if not any(name in got for name in self.events):
            for program in self.programs.values():
                if any(len(word) > 1 and unicodedata.normalize("NFKC", word).lower() in said for word in program["words"]):
                    got.setdefault(condition(self._atoms(program["needs"][0])[0])[0], "yes")
        return got


def shown(number, unit="円") -> str:
    """1234567 円 → 約123万円. A round 万 keeps its exact figure."""
    if number >= OPEN / 10:
        return "上限なし"
    number = round(number)
    if unit != "円" or abs(number) < 10_000:
        return f"{number:,}{unit}"
    man = number / 10_000
    return f"{number // 10_000:,}万円" if number % 10_000 == 0 else f"{man:,.1f}".removesuffix(".0") + "万円"


def amount_text(got, unit="円") -> str:
    low, high = got
    if high >= OPEN / 100:
        return f"{shown(low, unit)}以上"
    low, high = shown(low, unit), shown(high, unit)
    return low if low == high else f"{low}〜{high}"


# ── 🖼️ one state → what the page shows; the page's script only puts these pieces in place ──────────────────────────────

def start() -> dict:
    return {"facts": {}, "skipped": [], "asked": None}


def step(guide: Guide, state: dict, action: dict | None) -> dict:
    """One press. ``consult``: words and ticked events; ``answer``: a fact's value; ``skip``: わからない; ``drop``: take an answer back;
    ``ask``: a question picked on a card."""
    state = {"facts": dict(state["facts"]), "skipped": list(state["skipped"]), "asked": None}
    kind = (action or {}).get("kind")
    if kind == "consult":
        read = guide.read(str(action.get("text", ""))[:2000])
        ticked = [name for name in action.get("events", []) if name in guide.events]
        kept = {name: value for name, value in state["facts"].items() if name not in guide.events}      # ☑️ an unticked event is taken back
        state["facts"] = kept | read | {name: "yes" for name in ticked}
    elif kind in ("answer", "skip", "drop", "ask"):
        fact = action["fact"]
        if fact not in guide.facts and fact not in guide.events:
            raise ValueError("🧭 知らない質問")
        state["facts"].pop(fact, None) if kind != "skip" else None
        state["skipped"] = [name for name in state["skipped"] if name != fact]
        if kind == "answer":
            row, value = guide.facts[fact], action["value"]
            if row["kind"] == "number" and isinstance(value, (int, float)):
                value = max(0, min(int(value), OPEN))
            elif value not in [option[1] for option in row["options"]]:
                raise ValueError("🧭 選べない答え")
            state["facts"][fact] = value
        elif kind == "skip":
            state["skipped"].append(fact)
        elif kind == "ask":
            state["asked"] = fact
    return state


def said_value(guide: Guide, fact: str, value) -> str:
    if fact in guide.events:
        return "あり" if value == "yes" else "なし"
    row = guide.facts[fact]
    for label, option in row["options"]:
        if option == value or (isinstance(option, list) and isinstance(value, (list, tuple)) and list(value) == option):
            return label
    return shown(value, row["unit"]) if isinstance(value, (int, float)) else str(value)


def jst_day():
    return datetime.now(timezone(timedelta(hours=9))).date()


def receipt_day(value):
    try:
        day = date.fromisoformat(value)
        return day if day.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def source_rows_for(program, facts):
    place = next((one for one in program.get("places", ()) if one["id"] == facts.get("city")), None)
    return [*program["sources"], *(place["sources"] if place else [])]


def valid_receipt(value, today):
    day = receipt_day(value)
    return day if day and day <= today else None


def source_is_stale(source, days, today):
    matched = valid_receipt(source.get("matched_on"), today)
    return bool(matched and days is not None and (today - matched).days > days)


def source_hold(guide, program, facts, today):
    rows = source_rows_for(program, facts)
    if program.get("held") or any(row.get("changed") for row in rows):
        return "changed"
    if any(source_is_stale(row, guide.freshness_days, today) for row in rows) and (program.get("amount_owner") or guide.amounts(program, facts)):
        return "stale"
    return ""


def results(guide: Guide, state: dict, *, today=None) -> dict:
    """The answer as data: the likely ones, the ones to confirm, the ones taken away with why, and the next question."""
    today = today or jst_day()
    facts, truth = state["facts"], guide.truth(state["facts"])
    likely, confirm, away = [], [], []
    for name, said in truth.items():
        program = guide.programs[name]
        if said == "false":
            why = next(need for need in program["needs"] if not guide._soft(need) and all(holds(atom, facts) is False for atom in guide._atoms(need)))
            away.append({"id": name, "fact": condition(guide._atoms(why)[0])[0]})
            continue
        hold = source_hold(guide, program, facts, today)
        held = bool(hold)
        amounts = [] if held or program.get("estimate_review") else [{**row, **dict(zip(("range", "lacks"), estimate(row["expr"], facts, guide.cuts)))} for row in guide.amounts(program, facts)]
        zero = bool(amounts) and all(one["range"] is not None and one["range"][1] <= 0 for one in amounts)
        row = {"id": name, "amounts": amounts, "zero": zero, "open": guide.open_facts(program, facts), "exceptions": guide.exceptions(program, facts), "held": held, "hold": hold}
        started = guide.started(program, facts)
        if said == "true" and not program.get("places") and not program.get("estimate_review"):
            likely.append(row)
        elif started:
            confirm.append(row)
    likely.sort(key=lambda row: (row["held"], row["zero"], guide.programs[row["id"]]["kind"] != "duty", -(row["amounts"][0]["range"] or (0,))[0] if row["amounts"] else 0))
    confirm.sort(key=lambda row: (len(row["exceptions"]), len(row["open"]), row["zero"]))
    asked = state["asked"]
    question = {"fact": asked, "for": "picked", "count": 0} if asked in guide.facts else guide.next_question(facts, state["skipped"], truth, today=today)
    if not any(facts.get(name) for name in guide.events):
        question = None
    return {"likely": likely, "confirm": confirm, "away": away, "question": question,
            "waiting": sum(said == "unknown" for said in truth.values()) - sum(truth[row["id"]] == "unknown" for row in confirm)}


def source_warning_states(source_rows, days=None, today=None):
    """Unverified observations shown beside a candidate, not a detected amendment."""
    today = today or jst_day()
    states = {source.get("observation", "unverified") for source in source_rows} - {"same", "changed"}
    if any(source_is_stale(source, days, today) for source in source_rows):
        states.add("stale")
    if any((source.get("observation") == "same" or source.get("matched_on")) and not valid_receipt(source.get("matched_on"), today) or source.get("observed_on") and not valid_receipt(source.get("observed_on"), today) for source in source_rows):
        states.add("receipt_date_unknown")
    return sorted(states)


def view(guide: Guide, state: dict, words: dict, *, preview: str | None = None, today=None) -> dict:
    """The page's pieces by element: the question, the cards, what was taken away and what was understood."""
    words = FRESHNESS_WORD_FALLBACK | words
    today = today or jst_day()
    e = lambda value: html.escape(str(value), quote=True)
    link = lambda row, mark: f'<a class="ui-button" target="_blank" rel="noopener noreferrer" href="{e(validate_https_url(row["url"], label="link"))}">{mark} {e(row["label"])} ↗</a>'
    act = lambda label, **action: f'<button type="button" class="ui-button" data-guide="{e(json.dumps(action, ensure_ascii=False))}">{e(label)}</button>'

    def card(row, sure):
        program = guide.programs[row["id"]]
        money = "".join(f'<p class="guide-amount"><small>{e(one["label"])}</small> <strong>{e(amount_text(one["range"], one["unit"]))}</strong></p>'
                        for one in row["amounts"] if one["range"] is not None and (sure or one["range"][1] > 0))
        ask = [fact for fact in (row["open"] or (row["amounts"][0]["lacks"] if row["amounts"] else [])) if fact in guide.facts][:3]
        mark = words["held_stale"] if row.get("hold") == "stale" else words["held"] if row["held"] else words["zero"] if row["zero"] else words["likely"] if sure else words["confirm"]
        related = "".join(f'<li>{e({"either": words["either"], "first": words["first"]}[one["kind"]])}: {e(guide.programs[one["with"]]["name"])}。{e(one["note"])}</li>'
                          for one in program["relations"] if one["with"] in guide.programs)
        place = next((one for one in program.get("places", ()) if one["id"] == state["facts"].get("city")), None)
        there = (f'<p class="guide-mark">📍 {e(said_value(guide, "city", place["id"]))}</p><ul>'
                 + "".join(f"<li>{e(words[key])}: {e(place[key])}</li>" for key in ("until", "copay", "limit", "apply", "change") if place[key]) + "</ul>") if place else ""
        if program.get("places"):
            there += f'<p class="guide-mark">{e(words["local_confirm"])}</p>'
        source_rows = [*program["sources"], *(place["sources"] if place else [])]
        sources = "".join(f'<li><a target="_blank" rel="noopener noreferrer" href="{e(validate_https_url(one["url"], label="source"))}">{e(one["title"])}</a><br><small>'
                          + f'{e(words["as_of"])}: {e(one["as_of"] or words["as_of_unknown"])}・{e(words["checked"])}: {e(one["seen"] if valid_receipt(one.get("seen"), today) else one["checked"])}'
                          + (f'・{e(words[one.get("observation", "unverified")])}' if one.get("observation", "unverified") != "same" else "")
                          + (f'・{e(words["matched"])}: {e(one["matched_on"])}' if valid_receipt(one.get("matched_on"), today) and not valid_receipt(one.get("seen"), today) else "")
                          + (f'・{e(words["observed"])}: {e(one["observed_on"])}' if valid_receipt(one.get("observed_on"), today) and not valid_receipt(one.get("seen"), today) else "")
                          + "</small></li>" for one in source_rows)
        return (f'<article class="ui-card guide-card" data-program="{e(row["id"])}" data-truth="{"true" if sure else "unknown"}"><p class="guide-mark">{e(mark)}</p>'
                f'<h3>{e(program["emoji"])} {e(program["name"])}</h3><p>{KINDS[program["kind"]]} {e(program["plain"])}</p>'
                 + "".join(f'<p class="guide-exception">❗ {e(one)}</p>' for one in row["exceptions"]) + f'{there}{money}'
                + ("".join(f'<p class="guide-mark" data-guide-source-state="{e(status)}">{e(words[status])}</p>'
                           for status in source_warning_states(source_rows, guide.freshness_days, today)))
                + (f'<p class="guide-mark">{e(program["estimate_review"])}</p>' if program.get("estimate_review") else "")
                + (f'<button type="button" class="ui-button" data-guide-detail>{e(words["medical_detail"])}</button>'
                   if program.get("amount_owner") == "application-assistance" and not row["held"] else "")
                + f'<p><small>⏰ {e(program["deadline"])}</small></p>'
                + (f'<p class="guide-ask"><small>{e(words["ask_open"] if row["open"] else words["ask_amount"])}</small> '
                   + "".join(act(guide.facts[fact]["ask"], kind="ask", fact=fact) for fact in ask) + "</p>" if ask else "")
                + f'<p class="guide-links">{link((place or program)["form"], "📄")}' + (link(program["online"], "💻") if program.get("online") else "") + "</p>"
                f'<details><summary>{e(words["docs"])}</summary><ul>{"".join(f"<li>{e(doc)}</li>" for doc in program["docs"])}</ul><p>🏛️ {e(program["where"])}</p></details>'
                f'<details><summary>{e(words["check"])}</summary><ul>{"".join(f"<li>{e(one)}</li>" for one in program["check"])}{related}'
                + "".join(f'<li>🧮 {e(one["label"])}: {e(one["note"])}</li>' for one in row["amounts"]) + "</ul></details>"
                f'<details><summary>{e(words["sources"])}</summary><ul>{sources}</ul></details></article>')

    if preview is not None:
        # Looking at a search result is not an answer or a finding of eligibility.
        program = guide.programs.get(preview)
        if program is None:
            return {"selected": ""}
        hold = source_hold(guide, program, state["facts"], today)
        return {"selected": card({"id": preview, "amounts": [], "open": [], "exceptions": [],
                                  "held": bool(hold), "hold": hold, "zero": False}, False)}

    got = results(guide, state, today=today)
    question = got["question"]
    if question:
        row = guide.facts[question["fact"]]
        why = words["why_" + question["for"]].replace("{0}", str(question["count"]))
        exact = (f'<form data-guide-number="{e(row["id"])}"><label>{e(words["exact"])} <input class="ui-input" name="value" type="number" inputmode="numeric" min="0" '
                 f'step="1" placeholder="{e(words["exact_example"])}" autocomplete="off" required></label> {e(row["unit"])} <button type="submit" class="ui-button">OK</button></form>') if row["kind"] == "number" else ""
        asked = (f'<p class="guide-mark">{e(why)}</p><h2>{e(row["ask"])}</h2><div class="guide-options">'
                 + "".join(act(label, kind="answer", fact=row["id"], value=value) for label, value in row["options"])
                 + act(words["unknown"], kind="skip", fact=row["id"]) + f"</div>{exact}" + (f'<p><small>🔎 {e(row["note"])}</small></p>' if row["note"] else ""))
    else:
        asked = f'<p>{e(words["done"] if got["likely"] or got["confirm"] else words["start"])}</p>'
    marks = [(name, value) for name, value in state["facts"].items() if name not in guide.events or value == "yes"]
    label = lambda name: guide.events[name]["emoji"] + " " + guide.events[name]["label"] if name in guide.events else guide.facts[name]["ask"]
    chips = "".join(act(f"{label(name)}" + ("" if name in guide.events else f" {said_value(guide, name, value)}") + " ✕", kind="drop", fact=name) for name, value in marks)
    chips += "".join(act(f"{label(name)} {words['unknown']} ✕", kind="drop", fact=name) for name in state["skipped"])
    reasons = {}
    for row in got["away"]:
        reasons.setdefault(row["fact"], []).append(guide.programs[row["id"]]["name"])
    gone = "".join(f'<li>{e(label(fact))} → {e(said_value(guide, fact, state["facts"][fact]))}<br><small>{e("、".join(names))}</small></li>' for fact, names in reasons.items())
    return {"question": asked, "cards": "".join([card(row, True) for row in got["likely"]] + [card(row, False) for row in got["confirm"]]),
            "answers": chips, "away": f"<ul>{gone}</ul>" if gone else "",
            "count": e(words["count"].replace("{likely}", str(len(got["likely"]))).replace("{confirm}", str(len(got["confirm"]))).replace("{away}", str(len(got["away"])))
                       + (words["waiting"].replace("{0}", str(got["waiting"])) if got["waiting"] else ""))}


_GUIDES: dict = {}


def _toon():
    try:
        from scripts.cli_support import toon
    except ModuleNotFoundError:
        from ironlib import json_structure as toon
    return toon


def kept(state: dict) -> str:
    """💾 The answers as a TOON file of the person's own; the page itself keeps nothing."""
    return _toon().dump_toon({TOOL: {"facts": state["facts"], "skipped": state["skipped"]}})


def opened(guide: Guide, text: str) -> dict:
    """📂 A kept file back as a state. An answer the tables no longer ask for, or no longer take, is left out and asked again."""
    held = _toon().parse_toon(text[:100000])
    held = held.get(TOOL) if isinstance(held, dict) else None
    if not isinstance(held, dict) or not isinstance(held.get("facts"), dict):
        raise ValueError("🧭 行政手続きナビの答えのファイルではありません")
    def fits(fact, value):
        if fact in guide.events:
            return value == "yes"
        row = guide.facts.get(fact)
        if row is None:
            return False
        number = lambda one: type(one) is int and 0 <= one <= OPEN
        return value in [option[1] for option in row["options"]] or row["kind"] == "number" and number(value)
    skipped = held.get("skipped") if isinstance(held.get("skipped"), list) else []
    return {**start(), "facts": {fact: value for fact, value in held["facts"].items() if fits(fact, value)},
            "skipped": [fact for fact in skipped if isinstance(fact, str) and fact in guide.facts and fact not in held["facts"]]}


def act(state: dict, action: dict | None, words: dict, *, today=None) -> dict:
    """🧭 One press, in the page's Python room (the tables stand beside this file as procedures.json)."""
    if "guide" not in _GUIDES:
        _GUIDES["guide"] = Guide(json.loads((Path(__file__).parent / "procedures.json").read_text(encoding="utf-8")))
    guide = _GUIDES["guide"]
    today = today or jst_day()
    if (action or {}).get("kind") == "preview":
        return {**view(guide, start(), words, preview=str(action.get("id", "")), today=today), "review_day": today.isoformat()}
    said = ""
    if (action or {}).get("kind") == "open":
        try:
            state, said = opened(guide, str(action.get("text", ""))), words["answers_opened"]
        except ValueError:                                                  # not such a file: what is on the page stays
            said = words["answers_not_opened"]
    else:
        state = step(guide, state, action)
    events = [name for name in guide.events if state["facts"].get(name) == "yes"]
    lost = (action or {}).get("kind") == "consult" and not events
    return {"state": state, "shown": view(guide, state, words, today=today), "summary": summary(guide, state, words, today=today), "review_day": today.isoformat(), "said": words["not_read"] if lost else said, "events": events}


def summary(guide: Guide, state: dict, words: dict, *, today=None) -> str:
    """📋 The likely and the open ones as plain text, to take to the counter; no answer is written in it."""
    words = FRESHNESS_WORD_FALLBACK | words
    today = today or jst_day()
    got, lines = results(guide, state, today=today), []
    for mark, rows in ((words["likely"], got["likely"]), (words["confirm"], got["confirm"])):
        for row in rows:
            program = guide.programs[row["id"]]
            place = next((one for one in program.get("places", ()) if one["id"] == state["facts"].get("city")), None)
            details = [program["estimate_review"]] if program.get("estimate_review") else []
            source_rows = [*program["sources"], *(place["sources"] if place else [])]
            details.extend(words[status] for status in source_warning_states(source_rows, guide.freshness_days, today))
            if program.get("places"):
                details.append(words["local_confirm"])
            if place:
                details.append(f'📍 {said_value(guide, "city", place["id"])}')
            lines += [f'{words["held_stale"] if row.get("hold") == "stale" else words["held"] if row["held"] else mark} {program["name"]}', *(f'  ❗ {one}' for one in (*row["exceptions"], *details)), *(f'  {one["label"]}: {amount_text(one["range"], one["unit"])}' for one in row["amounts"] if one["range"] is not None and (mark == words["likely"] or one["range"][1] > 0)),
                      f'  ⏰ {program["deadline"]}', f'  🏛️ {program["where"]}', f'  📎 {"、".join(program["docs"])}', f'  📄 {(place or program)["form"]["url"]}']
    return "\n".join([*lines, words["premise"]])


# ── 🧰 the tool's page (build time) ────────────────────────────────────────────────────────────────────────────────

SCRIPT = r"""import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {copyText} from "./vendor/pswb/js/ui.js";
import {downloadText} from "./vendor/pswb/js/records.js";
const root = document.getElementById("procedure-guide-panel");
const cfg = JSON.parse(document.getElementById("procedure-guide-config").textContent);
const $ = id => root.querySelector("#procedure-guide-" + id);
let state = cfg.initial, past = [], room, booting, turn = 0, summary = "", summaryDay = "", previewDay = "";
const dayFormat = new Intl.DateTimeFormat("en-CA", {timeZone:"Asia/Tokyo",year:"numeric",month:"2-digit",day:"2-digit"});
const todayJST = () => {const p = Object.fromEntries(dayFormat.formatToParts(new Date()).map(p=>[p.type,p.value])); return `${p.year}-${p.month}-${p.day}`;};
const say = text => { $("status").textContent = text; };
let previewTurn = 0, lastRoute, routeOpened = false;
const boot = () => {                                   // 🐍 warmed by the first touch, before the first question is sent
  room ??= pythonRoom({runtime: cfg.pyodide, sources: cfg.sources, module: "makimono_pyodide"});
  return booting ??= Promise.resolve(room.ready || room.boot()).catch(error => { room = booting = undefined; throw error; });
};
const draw = (got, focus) => {
  state = got.state; summary = got.summary; summaryDay = got.review_day;
  for (const [id, shown] of Object.entries(got.shown)) $(id).innerHTML = shown;
  for (const box of root.querySelectorAll("[data-guide-event]")) box.checked = got.events.includes(box.value);
  root.dataset.started = String(got.events.length > 0);
  $("back").disabled = !past.length;
  $("keep").disabled = !got.events.length;
  if (focus) { $("question").focus({preventScroll: true}); $("question").scrollIntoView({block: "nearest"}); }
};
const clearPreview = () => { ++previewTurn; previewDay = ""; $("selected").replaceChildren(); $("selection").hidden = true; };
const act = async (action, {from = state, keep = true, focus = true} = {}) => {
  clearPreview();
  const mine = ++turn;
  root.setAttribute("aria-busy", "true");
  try {
    if (!room?.ready) { say(cfg.words.booting); await boot(); }
    const got = JSON.parse(await room.call("invoke_json", ["procedure_guide", "act", JSON.stringify({args: [from, action, cfg.words]})]));
    if (mine !== turn) return;
    if (keep) past.push(state);
    draw(got, focus);
    say(got.said);
    return got;
  } catch (error) {
    if (mine === turn) say(cfg.words.failed);
  } finally {
    if (mine === turn) root.removeAttribute("aria-busy");
  }
};
// The existing view router owns the hash. Read only its explicit, known procedure target.
let reviewPending;
const ensureFreshReview = (preview=false, notify=true) => {
  const day = preview ? previewDay : summaryDay;
  if (!day || day === todayJST()) return true;
  if (!reviewPending) {
    if (preview) lastRoute = undefined;
    const pending = preview ? route({quiet:true}) : act(null, {keep:false, focus:false}), mine = turn, selection = previewTurn;
    reviewPending = pending.then(got => {
      if (got && notify && mine === turn && selection === previewTurn) say(cfg.words.copy_refreshed);
    }).finally(() => { reviewPending = undefined; });
  }
  return false;
};
const routeWindow = window.parent;
const route = async (options={}) => {
  if (!root.isConnected || lastRoute === routeWindow.location.hash) return;
  lastRoute = routeWindow.location.hash;
  clearPreview();
  const id = /^#pdf-studio\?procedure=([a-z0-9-]+)$/.exec(lastRoute)?.[1];
  const fold = root.closest("details");
  if (!cfg.programs.includes(id)) {
    if (routeOpened) fold.open = false;
    routeOpened = false;
    return;
  }
  routeOpened = true;
  fold.open = true;
  $("selection").hidden = false;
  $("selected").textContent = cfg.words.booting;
  const mine = previewTurn;
  try {
    await boot();
    const got = JSON.parse(await room.call("invoke_json", ["procedure_guide", "act", JSON.stringify({args: [cfg.initial, {kind: "preview", id}, cfg.words]})]));
    if (mine !== previewTurn) return;
    $("selected").innerHTML = got.selected; previewDay = got.review_day;
    if (!options.quiet) $("selection").scrollIntoView({block: "nearest"});
    return got;
  } catch (error) {
    if (mine === previewTurn) $("selected").textContent = cfg.words.failed;
  }
};
routeWindow.addEventListener("hashchange", route);
routeWindow.document.addEventListener("ui-chrome-view", route);
const refreshVisible = () => {
  if (!root.isConnected || !root.getClientRects().length || document.visibilityState === "hidden" || !/^#pdf-studio(?:\?|$)/.test(routeWindow.location.hash) || root.hasAttribute("aria-busy")) return;
  if (!$("selection").hidden && previewDay) ensureFreshReview(true, false);
  else if (summaryDay) ensureFreshReview(false, false);
};
window.addEventListener("focus", refreshVisible);
document.addEventListener("visibilitychange", refreshVisible);
root.addEventListener("focusin", refreshVisible);
addEventListener("pagehide", () => {
  routeWindow.removeEventListener("hashchange", route);
  routeWindow.document.removeEventListener("ui-chrome-view", route);
  window.removeEventListener("focus", refreshVisible);
  document.removeEventListener("visibilitychange", refreshVisible);
  root.removeEventListener("focusin", refreshVisible);
}, {once: true});
route();
for (const kind of ["focusin", "pointerdown"]) root.addEventListener(kind, () => boot().catch(() => {}), {once: true});
root.addEventListener("submit", event => {
  event.preventDefault();
  const fact = event.target.dataset.guideNumber;
  if (fact) return act({kind: "answer", fact, value: Number(new FormData(event.target).get("value"))});
  const events = [...root.querySelectorAll("[data-guide-event]:checked")].map(box => box.value);
  act({kind: "consult", text: $("text").value, events});
});
root.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.hasAttribute("data-guide-detail")) {
    if (!ensureFreshReview($("selection").contains(button))) return;
    const detail = document.getElementById("application-assistance");
    if (detail) {detail.open = true; detail.querySelector("summary")?.focus({preventScroll: true}); detail.scrollIntoView({block: "start"});}
    return;
  }
  if (button.dataset.guide) return act(JSON.parse(button.dataset.guide));
  if (button.dataset.guideSample !== undefined) { $("text").value = button.textContent; return $("form").requestSubmit(); }
  if (button === $("back") && past.length) return act(null, {from: past.pop(), keep: false});
  if (button === $("reset")) { past = []; $("text").value = ""; return act(null, {from: cfg.initial, keep: false}); }
  if (button === $("keep")) return room.call("invoke_json", ["procedure_guide", "kept", JSON.stringify({args: [state]})])
    .then(text => { downloadText("procedure-guide.toon", JSON.parse(text), "text/plain;charset=utf-8"); say(cfg.words.answers_kept); }, () => say(cfg.words.failed));
  if (button === $("copy") && ensureFreshReview()) copyText(summary).then(() => say(cfg.words.copied), () => say(cfg.words.not_copied));
});
$("open").addEventListener("change", async ({target}) => {      // 📂 only a file the person chose; it is read here and sent nowhere
  const [file] = target.files;
  if (file) await act({kind: "open", text: await file.text()});
  target.value = "";
});
"""

CSS = """#procedure-guide-panel{min-width:0}
#procedure-guide-selected>.guide-card{width:auto;max-width:100%;box-sizing:border-box}
#procedure-guide-panel :is(.ui-button,.ui-input){min-height:44px;max-width:100%}
#procedure-guide-panel :is(h2,h3,p){margin:0 0 8px}
#procedure-guide-panel h2{font-size:1.25rem}#procedure-guide-panel h3{font-size:1.125rem}
#procedure-guide-text{width:100%;box-sizing:border-box}
.guide-row,.guide-options,#procedure-guide-answers{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
#procedure-guide-panel :is(form,section,fieldset){min-width:0;max-width:100%}
#procedure-guide-form>fieldset{margin:0 0 8px;padding:0;border:0}
.guide-events{display:grid;grid-auto-flow:column;grid-template-rows:repeat(3,auto);grid-auto-columns:max-content;gap:8px;overflow-x:auto;padding:0 0 8px}
@media(min-width:901px){.guide-events{display:flex;flex-wrap:wrap}}
.guide-events label{display:flex;align-items:center;gap:8px;min-height:44px;padding:0 8px;border:1px solid var(--ui-border);border-radius:8px}
#procedure-guide-question{padding:16px;border:2px solid var(--ui-accent);border-radius:8px;margin:0 0 16px}
#procedure-guide-question:focus{outline:none}
[data-started=false] :is(#procedure-guide-question,#procedure-guide-found){display:none}
.guide-mark{font-weight:700;color:var(--ui-muted)}
.guide-amount strong{font-size:1.25rem}
#procedure-guide-cards{display:grid;grid-auto-flow:column;grid-auto-columns:min(88%,320px);align-items:start;gap:16px;overflow-x:auto;padding:0 0 8px;scroll-snap-type:x proximity}
.guide-card{scroll-snap-align:start;min-width:0;overflow-wrap:anywhere}
.guide-card[data-truth=true]{border-inline-start:8px solid var(--ui-accent)}
.guide-card ul,#procedure-guide-away ul{margin:0;padding-inline-start:24px}
.guide-card .ui-button{display:inline-flex;align-items:center;white-space:normal;text-align:start;margin:0 0 8px}
[data-started=true] .guide-events{display:flex;flex-wrap:nowrap;overflow-x:auto}.guide-events label{flex:none}
[data-started=true] [data-guide-samples]{display:none}
"""


def tables(root: Path = ROOT) -> dict:
    """The manuscript's tables (docs/procedures.md), each written once across its toon fences."""
    from scripts.cli_support import rich_markdown, toon
    data = {}
    text = rich_markdown.manuscript_source("docs/procedures.md", root)
    for fence in rich_markdown.TOON_FENCE.findall(rich_markdown._outside_examples(text)):
        for name, rows in toon.parse_toon(fence).items():
            data.setdefault(name, []).extend(rows)
    if set(data) != {"events", "facts", "says", "programs"} or any(len({row["id"] for row in data[name]}) != len(data[name]) for name in ("events", "facts", "programs")):
        raise ValueError("🧭 docs/procedures.md は events・facts・says・programs を、id を重ねずに書く")
    validate_program_urls(data["programs"])
    return data


def published(data: dict, observed: dict) -> dict:
    """What the page needs of the tables: the samples and the sentences to look for in the sources stay in the repository. ``observed``
    (api/procedures.json) dates each source, and a procedure whose rule may have changed since is ``held``: its estimate waits."""
    def source(one):
        seen = observed.get(address(one), {})
        state = seen.get("state", "unverified")
        if state == "same" and not set(one.get("quotes", ())) <= set(seen.get("found", ())):
            state = "unverified"
        matched = seen.get("on", "") if state == "same" else seen.get("matched_on", "") if set(one.get("quotes", ())) <= set(seen.get("found", ())) else ""
        return {**{key: value for key, value in one.items() if key != "quotes"},
                "matched_on": matched, "seen": seen.get("on", "") if state == "same" else "", "observed_on": seen.get("on", ""),
                "observation": state, "changed": state == "changed"}
    rows = [{**{key: value for key, value in row.items() if key != "tests"}, "sources": list(map(source, row["sources"])),
             **({"places": [{**place, "sources": list(map(source, place["sources"]))} for place in row["places"]]} if row.get("places") else {})} for row in data["programs"]]
    # The nearby Aoi panel is the only published detailed medical deduction calculator.
    for row in rows:
        if row.get("estimate_review"):
            row["amounts"] = []
        if row["id"] == "iryohi-kojo":
            row["amounts"] = []
            row["amount_owner"] = "application-assistance"
    validate_program_urls(rows, allow_source_receipt=set(data) == {"programs"})
    count = len({address(one) for row in rows for one in source_rows_for(row, {})} | {address(one) for row in rows for place in row.get("places", ()) for one in place["sources"]})
    freshness = SOURCE_RECHECK_DAYS + max(0, (count - 1) // SOURCE_BATCH_LIMIT) + SOURCE_SCHEDULE_GRACE_DAYS
    return {**data, "source_freshness_days": freshness, "programs": [{**row, "held": any(one["changed"] for one in row["sources"])} for row in rows]}


# ── 🔁 is the rule still the one that was read? (the daily "Update repos API" run) ─────────────────────────────────────

def address(source: dict) -> str:
    return source["url"].partition("#")[0]


def plain(text: str) -> str:
    """Text to look a sentence up in: full and half width, spaces and line breaks do not count."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))


class SourceMaintenanceError(ValueError):
    """The official site explicitly reports maintenance, not a rule change."""


class SourceUnreadableTextError(ValueError):
    """No readable text was available to compare with the source quotation."""


def page_text(raw: bytes, content_type: str = "") -> str:
    if raw.startswith(b"%PDF"):
        import io
        from pypdf import PdfReader
        text = plain("".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(raw)).pages))
        if not re.search(r"[\u3041-\u309f\u30a1-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]", text):
            raise SourceUnreadableTextError("📄 文字を読み取れないPDF")                    # no readable Japanese script; a scan or a broken font map says nothing about the rule
        return text
    named = re.search(r"charset=[\"']?([\w-]+)", content_type + raw[:2048].decode("ascii", "ignore"), re.I)
    try:
        text = raw.decode(named[1] if named else "utf-8", "replace" if named else "strict")
    except UnicodeDecodeError:                                              # no charset said, and not UTF-8
        text = raw.decode("cp932", "replace")
    text = re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", "", text)
    title = re.search(r"(?is)<title\b[^>]*>(.*?)</title\s*>", text)
    if title and re.match(r"^(?:ただ今|ただいま|現在)?(?:システム)?メンテナンス中(?:です)?(?:[。|]|$)", plain(html.unescape(title[1]))):
        raise SourceMaintenanceError("メンテナンス中")
    visible = plain(html.unescape(re.sub(r"<[^>]*>", "", text)))
    if not any(char.isalnum() for char in visible):
        raise SourceUnreadableTextError("文字を読み取れないページ")
    return visible


def observe(data: dict, before: dict, fetch, today: str, limit: int = SOURCE_BATCH_LIMIT, days: int = SOURCE_RECHECK_DAYS) -> dict:
    """Read each official page again and look for the sentences the rules rest on. ``same``: all are there. ``changed``: one that a run had
    found before is gone, so the rule may have been amended. ``unmatched``: one was never found (the wording or the page's form, not an
    amendment). ``unread``: the page did not answer, which keeps what the last run found. ``now`` is what the page says where a missing sentence
    began (or how the page begins), so the next reader sees the amendment or the misreading. The oldest are read first, ``limit`` at a time, and a
    page read within ``days`` waits (one that did not answer or match, only until the next day), so the file changes only where there is
    something to say."""
    today_day = date.fromisoformat(today)
    wanted = {}
    for row in data["programs"]:
        for one in [*row["sources"], *(source for place in row.get("places", ()) for source in place["sources"])]:
            wanted.setdefault(address(one), set()).update(one["quotes"])
    after = {url: before[url] for url in wanted if url in before}
    def due_for(url):
        row = after.get(url, {})
        observed_day = valid_receipt(row.get("on"), today_day)
        matched_day = valid_receipt(row.get("matched_on"), today_day)
        if (set(row.get("found", ())) | set(row.get("missing", ())) != wanted[url]
                or observed_day is None or ("matched_on" in row and matched_day is None)
                or (today_day - observed_day).days >= (days if row.get("state") == "same" else 1)):
            return (observed_day.isoformat() if observed_day else "", url)
        return None
    due = sorted(item for url in wanted if (item := due_for(url)) is not None)
    for _, url in due[:limit]:
        had = after.get(url, {})
        try:
            text = fetch(url)
        except Exception as error:   # a page that does not answer today says nothing about the rule
            after[url] = {"state": "changed" if had.get("state") == "changed" else "unread", "on": today, "found": sorted(set(had.get("found", [])) & wanted[url]),
                          "missing": sorted(wanted[url] - set(had.get("found", []))), "error": type(error).__name__}
            matched = had.get("on") if had.get("state") == "same" else had.get("matched_on")
            if valid_receipt(matched, today_day) and wanted[url] <= set(had.get("found", [])):
                after[url]["matched_on"] = matched
            continue
        found = {quote for quote in wanted[url] if plain(quote) in text}
        missing = wanted[url] - found
        gone = missing & (set(had.get("found", [])) | (set(had.get("missing", [])) if had.get("state") == "changed" else set()))
        after[url] = {"state": "changed" if gone else "unmatched" if missing else "same", "on": today, "found": sorted(found), "missing": sorted(missing),
                      **({"now": {quote: beside(quote, text) for quote in sorted(missing)}} if missing else {})}
    return dict(sorted(after.items()))


def beside(quote: str, text: str) -> str:
    """The page's own words from where the longest beginning of ``quote`` (4 letters or more) stands, or the page's beginning."""
    wanted = plain(quote)
    at = next((at for size in range(len(wanted) - 1, 3, -1) if (at := text.find(wanted[:size])) >= 0), 0)
    return text[at:at + len(wanted) + 40]


def refresh_sources(output: Path) -> dict:
    """🔁 What the daily run calls: QueRyu fetches politely, ``observe`` compares, and the file is what the page reads at the next build."""
    from datetime import datetime, timedelta, timezone
    from scripts.cli_support import load_module
    fetcher = load_module("queryu", "vendor/queryu.py").PoliteFetcher(None, 2.0)
    before = json.loads(output.read_text(encoding="utf-8")) if output.is_file() else {}
    got = observe(tables(), before, lambda url: page_text(fetcher.get_bytes(url, url, "procedures", max_bytes=16 * 1024 * 1024)),
                  datetime.now(timezone(timedelta(hours=9))).date().isoformat())
    output.write_text(json.dumps(got, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return got


def python_sources(root: Path = ROOT) -> dict[str, str]:
    from scripts.cli_support import makimono_room_source, rich_markdown as rich
    return {**rich.toon_sources(root), **makimono_room_source(),
            "procedure_guide.py": Path(__file__).read_text(encoding="utf-8"),
            **{name: (root / "vendor" / name).read_text(encoding="utf-8") for name in ("pythdragoras_conditions.py", "pythdragoras_observable_choice.py")},
            "procedures.json": json.dumps(published(tables(root), json.loads((root / "api/procedures.json").read_text(encoding="utf-8"))), ensure_ascii=False, separators=(",", ":"))}


def guide_words() -> dict:
    """The questions and labels live in the single application workshop's manuscript."""
    from scripts.cli_support import rich_markdown as rich
    return FRESHNESS_WORD_FALLBACK | rich.app_words(rich.read("docs/site.md#pdf-studio"), "pdf-studio")[1]


def guide_parts() -> tuple[str, str, dict]:
    """The reusable private navigation region and its lazy room, not another tool page."""
    from pswlib import shared as _psw_shared
    from scripts.cli_support import rich_markdown as rich
    title, words = "🧭 行政手続きナビ", guide_words()
    data = tables()
    e = lambda value: html.escape(str(value), quote=True)
    w = lambda key: e(words[key].replace("{0}", str(len(data["programs"]))))
    button = lambda name, more="": f'<button type="button" class="ui-button" id="{TOOL}-{name}"{more}>{w(name)}</button>'
    events = "".join(f'<label><input type="checkbox" data-guide-event data-chrome-private value="{e(row["id"])}"> {e(row["emoji"])} {e(row["label"])}</label>' for row in data["events"])
    samples = "".join(f'<button type="button" class="ui-button" data-guide-sample>{e(one)}</button>' for one in words["samples"].split(" / "))
    body = (f'<section class="ui-panel" id="{TOOL}-panel" data-started="false" data-chrome-private><h2>{e(title)}</h2>'
            f'<section id="{TOOL}-selection" hidden><h3>{w("selected")}</h3><div id="{TOOL}-selected" aria-live="polite"></div></section>'
            f'<form id="{TOOL}-form"><label for="{TOOL}-text">{w("consult")}</label>'
            f'<textarea class="ui-input" id="{TOOL}-text" rows="2" maxlength="2000" autocomplete="off" data-chrome-private placeholder="{w("placeholder")}"></textarea>'
            f'<div class="guide-row" data-guide-samples role="group" aria-label="{w("samples_label")}">{samples}</div>'
            f'<fieldset><legend>{w("events")}</legend><div class="guide-events" tabindex="0" role="region" aria-label="{w("events")}">{events}</div></fieldset>'
            f'<div class="guide-row"><button type="submit" class="ui-button" id="{TOOL}-go">{w("go")}</button>{button("back", " disabled")}{button("reset")}</div></form>'
            f'<p id="{TOOL}-status" class="ui-muted" role="status"></p>'
            f'<section id="{TOOL}-question" tabindex="-1" aria-label="{w("next")}"></section>'
            f'<section id="{TOOL}-found" aria-label="{w("found")}"><p id="{TOOL}-count" class="guide-mark"></p>'
            f'<div id="{TOOL}-cards" role="region" tabindex="0" aria-label="{w("found")}"></div>'
            f'<div class="guide-row">{button("copy")}<button type="button" class="ui-button" id="{TOOL}-keep" data-chrome-io="{w("keep_answers")}" disabled>{w("keep_answers")}</button>'
            f'<label class="ui-button">{w("open_answers")}<input type="file" id="{TOOL}-open" accept=".toon,text/plain" data-chrome-io="{w("open_answers")}" hidden></label></div>'
            f'<details><summary>{w("answered")}</summary><div id="{TOOL}-answers"></div></details>'
            f'<details><summary>{w("gone")}</summary><div id="{TOOL}-away"></div></details></section>'
            f'<noscript>{w("noscript")}</noscript></section>')
    rooms = rich.room_bundles(python_sources(), ROOM)
    config = _psw_shared.script_json({"initial": start(), "words": words, "programs": [row["id"] for row in data["programs"]], "sources": ["./" + path.removeprefix("tools/") for path in rooms],
                         "pyodide": rich._module("rich_markdown_chat", ROOT / "scripts/chat.py").RUNTIME["pyodide"]})
    return (body + f'<script type="application/json" id="{TOOL}-config">{config}</script>' + _psw_shared.module_script(SCRIPT),
            CSS + "#pdf-studio-panel #procedure-guide-text{min-height:4rem}", rich.room_files(rooms))
