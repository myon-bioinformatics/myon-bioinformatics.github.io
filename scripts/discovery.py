"""Search projection of the site's canonical graph and public PDF reference report."""
from collections import defaultdict
from hashlib import sha256
import re
import unicodedata
from urllib.parse import urlsplit


SITE = "https://myon-bioinformatics.github.io/"
A0 = "https://github.com/myon-bioinformatics/Aoi/blob/"
PDF_REPORT = "research/tokyo_pdf_text_layer.md"
SCHEMA = "portfolio-discovery/1"
PDF_SCHEMA = "portfolio-pdf-references/2"
PDF_REPORT_MAX_BYTES = 2 * 1024 * 1024
PDF_REPORT_MAX_LINES = PDF_REPORT_MAX_BYTES + 1
PDF_SOURCE_SCHEMAS = ("tokyo-pdf-source-intake-v1", "tokyo-pdf-benchmark-v1")
CATALOG_PATH = "docs/discovery.json"
VECTOR_FLOOR = .25

def _clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""

def _search_text(value):
    return unicodedata.normalize("NFKC", value).casefold()

def _https(url):
    if not isinstance(url, str) or not url or not url.startswith("https://"):
        return False
    if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F or unicodedata.category(ch) == "Cc" for ch in url):
        return False
    try:
        p = urlsplit(url)
        _ = p.port
        return (
            p.scheme == "https"
            and bool(p.netloc)
            and bool(p.hostname)
            and p.username is None
            and p.password is None
        )
    except ValueError:
        return False

def _pdf_source_lines(raw, forms, parse_toon, start, end):
    """Use a verified single TOON table row when available; otherwise cite its whole source fence."""
    lines = raw.split("\n")
    for index, line in enumerate(lines):
        match = re.fullmatch(r"forms\[(\d+)\](\{[^{}\n]+\}):[ \t]*", line)
        if match is None:
            continue
        if int(match[1]) != len(forms):
            raise ValueError("PDF source table row count mismatch")
        for offset, form in enumerate(forms, 1):
            at = index + offset
            if at >= len(lines) or not lines[at].startswith("  "):
                raise ValueError("missing PDF source table row")
            # The registered forms parser—not a CSV parser—must recover the same row.
            single = parse_toon("forms[1]" + match[2] + ":\n" + lines[at] + "\n")
            if single.get("forms") != [form]:
                raise ValueError("PDF source table row identity mismatch")
        return [(start + index + offset, start + index + offset) for offset in range(1, len(forms)+1)]
    return [(start-1, end)] * len(forms)


def _pdf_source_href(evidence, start, end):
    return evidence + f"#L{start}" + (f"-L{end}" if start != end else "")


def _pdf_source_href_valid(href, evidence, max_lines=PDF_REPORT_MAX_LINES):
    match = re.fullmatch(re.escape(evidence) + r"#L([1-9][0-9]{0,6})(?:-L([1-9][0-9]{0,6}))?", href) if isinstance(href, str) else None
    if not match:
        return False
    start = int(match[1])
    end = int(match[2]) if match[2] is not None else start
    return start <= end <= max_lines and (match[2] is None or start < end)


def pdf_rows(report, commit, parse_toon):
    """Read source intake TOON only; cite exact source rows, never publish extracted PDF text."""
    if not report:
        return []
    if not isinstance(report,str) or len(report.encode("utf-8")) > PDF_REPORT_MAX_BYTES or not re.fullmatch(r"[a-f0-9]{40}",commit or ""):
        raise ValueError("PDF source receipt must be pinned")
    result=[]; seen=set(); groups={}
    evidence = A0+commit+"/"+PDF_REPORT
    heading=""
    report_title = next((_clean(line[2:]) for line in report.splitlines() if line.startswith("# ")), "")
    # Keep each block bound to its actual section; a heading inside a fenced block is not seen.
    for hit in re.finditer(r"^##[ \t]+([^\n]+)$|^```toon[ \t]*\n(.*?)^```[ \t]*$",report,re.M|re.S):
        if hit[1] is not None:
            heading=_clean(hit[1]); continue
        raw=hit[2]
        # Inspect only the first schema field using the same fixed TOON codec.
        # A valid quoted scalar has the same identity as an unquoted scalar.
        # Other TOON blocks in the research report are not source records.
        header = raw.split("\n", 1)[0]
        if not header.startswith("schema:"):
            continue
        schema = parse_toon(header).get("schema")
        if schema not in PDF_SOURCE_SCHEMAS:
            continue
        # Once the schema is recognized, malformed or incomplete source data
        # must fail the receipt rather than silently dropping a set of forms.
        data = parse_toon(raw)
        if data.get("schema") != schema or not isinstance(data.get("forms"), list) or not data["forms"]:
            raise ValueError("invalid PDF source forms")
        start = report.count("\n", 0, hit.start(2)) + 1
        end = report.count("\n", 0, hit.end()) + 1
        block_href = _pdf_source_href(evidence, start - 1, end)
        form_lines = _pdf_source_lines(raw, data["forms"], parse_toon, start, end)
        source_index = data.get("source_index")
        if source_index and not _https(source_index):
            raise ValueError("malformed reference source index")
        topic_id = "PdfSource:" + sha256((source_index or "initial-benchmark").encode()).hexdigest()[:20]
        title = (heading if source_index else report_title) or topic_id
        # A source index can span multiple intake batches. The authoritative
        # source title is a group label, not the heading of its first batch.
        source_title = _clean(data.get("source_title"))
        if "source_title" in data and (not source_index or not source_title):
            raise ValueError("invalid PDF source title")
        if topic_id not in groups:
            topic = dict(id=topic_id, kind="topic", label=source_title or title,
                         about="東京都 PDF 申請様式", parent="Tool:pdf-studio",
                         href=block_href, workshop=SITE+"tools/#pdf-studio", reference_only=True)
            result.append(topic)
            groups[topic_id] = (topic, source_title)
        elif source_title:
            topic, previous_title = groups[topic_id]
            if previous_title and previous_title != source_title:
                raise ValueError("conflicting PDF source titles")
            topic["label"] = source_title
            if not previous_title:
                topic["href"] = block_href
            groups[topic_id] = (topic, source_title)
        for row, (first, last) in zip(data["forms"], form_lines, strict=True):
            ident=row["id"]; digest=row.get("source_sha256") or row.get("sha256")
            if not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", ident) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest) or not _https(row["url"]):
                raise ValueError("malformed reference identity")
            key=(ident,digest)
            if key in seen:continue
            seen.add(key)
            result.append(dict(id="PdfReference:"+ident+":"+digest,kind="form",label=_clean(row.get("name")) or ident,
                about=title, parent=topic_id, href=_pdf_source_href(evidence, first, last),workshop=SITE+"tools/#pdf-studio",source_sha256=digest,
                reference_only=True,reference_id=ident))
    return result

def _procedure_href(ident, parent):
    """Only the canonical procedure identity can select a guide card."""
    if parent != "Tool:pdf-studio":
        return None
    match = re.fullmatch(r"pdf-studio/procedure/([a-z0-9-]+)", ident)
    # The detailed medical rule has its own Aoi node; the guide owns its card.
    program = match[1] if match else "iryohi-kojo" if ident == "pdf-studio/jp-medical-expense-deduction-ordinary" else None
    return SITE + "tools/#pdf-studio?procedure=" + program if program else None


def catalog(graph, tool_ids, report="", aoi_commit="", *, parse_toon=None, features=None, active_repos=None):
    nodes={n["id"]:n for n in graph["nodes"]}
    by=defaultdict(list)
    for e in graph["edges"]:by[e["source"],e["relation"]].append(e["target"])
    tools={"Tool:"+ident for ident in tool_ids}
    if not tools <= nodes.keys():raise ValueError("unknown published tool route")
    result=[]
    for ident in nodes:
        n=nodes[ident]; typ=n["type"]
        # A parent group maps to the first actual routed child, rather than an invented hash.
        route=ident if ident in tools else next((i for i in nodes if i in tools and ident in by[i,"partOf"]),None) if typ=="Tool" else next((i for i in by[ident,"partOf"] if i in tools),None)
        if route and typ in ("Tool","Document","Topic","Sample","Procedure"):
            label=_clean(n.get("name") or n.get("case") or ident)
            if typ=="Sample": label=_clean(n.get("note")) or label
            parent=nodes[route]
            about=_clean(" ".join(_clean(n.get(f)) for f in ("text","text_en","note","case")))
            if typ=="Procedure":about=_clean(about+" "+" ".join(n.get("keywords", [])))
            if typ!="Tool":about=_clean(about+" "+parent["name"])
            result.append(dict(id=ident,kind="workshop" if typ=="Tool" else "topic",label=label,about=about,
                               parent=route,href=(_procedure_href(ident, route) if typ=="Procedure" else None) or SITE+"tools/#"+route.split(":",1)[1]))
        elif typ=="Repository" and (active_repos is None or n["name"] in active_repos) and _https(n.get("url") or ""):
            topics=[{"id": i, "label": nodes[i]["name"]} for i in by[ident,"about"] if i in nodes and nodes[i]["type"]=="Keyword"]
            result.append(dict(id=ident,kind="repository",label=n["name"],
                about=_clean(" ".join(_clean(n.get(f)) for f in ("label","desc","description"))),topics=topics,href=n["url"]))
    for tool, labels in (features or {}).items():
        route="Tool:"+tool
        if route not in tools:raise ValueError("feature for unknown tool")
        for label in sorted(set(labels)):
            label=_clean(label)
            if not label:continue
            result.append(dict(id="Feature:"+tool+":"+sha256(label.encode()).hexdigest()[:20],kind="topic",
                label=label,about=nodes[route]["name"],parent=route,href=SITE+"tools/#"+tool))
    result+=pdf_rows(report,aoi_commit,parse_toon)
    if len({r["id"] for r in result})!=len(result):raise ValueError("duplicate discovery id")
    return {"schema":SCHEMA,"rows":result}

def _fields(row):
    return [row["label"], row.get("reference_id") or row["id"].split(":",1)[-1],row.get("about",""),*(tag["label"] for tag in row.get("topics",()))]

def _topic_ids(row):
    return {tag["id"] for tag in row.get("topics", ())}


def _known_link(row):
    href = row.get("href")
    if row.get("reference_only"):
        return (isinstance(href, str)
                and (match := re.fullmatch(re.escape(A0)+r"([0-9a-f]{40})/"+re.escape(PDF_REPORT)+r"#.*", href))
                and _pdf_source_href_valid(href, A0+match[1]+"/"+PDF_REPORT)
                and row.get("workshop") == SITE+"tools/#pdf-studio")
    if row.get("kind") == "repository":
        return (isinstance(href, str)
                and re.fullmatch(r"https://github\.com/myon-bioinformatics/[A-Za-z0-9_.-]+", href))
    selected = _procedure_href(row["id"], row.get("parent")) if row["kind"] == "topic" else None
    if selected:
        return href == selected
    return isinstance(href, str) and re.fullmatch(re.escape(SITE)+r"tools/#[a-z0-9-]+", href)


def validate_catalog(data):
    """Reject missing/unsafe identity and targets before rendering any result."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("rows"), list):
        raise ValueError("invalid discovery schema")
    rows = {}
    for row in data["rows"]:
        if (not isinstance(row, dict) or set(row) - {"id", "kind", "label", "about", "parent", "href", "topics",
                "workshop", "reference_only", "reference_id", "source_sha256"}
                or not all(isinstance(row.get(key), str) and row[key] for key in ("id", "kind", "label", "href"))
                or row["kind"] not in ("workshop", "topic", "form", "repository")
                or not isinstance(row.get("about", ""), str)
                or ("parent" in row and not isinstance(row["parent"], str))
                or not _known_link(row)):
            raise ValueError("invalid discovery row")
        if row["id"] in rows:
            raise ValueError("duplicate search identity")
        if "topics" in row:
            if (not isinstance(row["topics"], list) or any(not isinstance(tag, dict) or set(tag) != {"id", "label"}
                    or not isinstance(tag["id"], str) or not tag["id"].startswith("Keyword:")
                    or not isinstance(tag["label"], str) or not tag["label"] for tag in row["topics"])):
                raise ValueError("invalid recorded topics")
        if row["kind"] == "form":
            digest = row.get("source_sha256")
            ident = row.get("reference_id")
            if (row.get("reference_only") is not True or not isinstance(ident, str)
                    or not re.fullmatch(r"[A-Za-z0-9_-]+", ident)
                    or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    or row["id"] != f"PdfReference:{ident}:{digest}"):
                raise ValueError("invalid reference-only form")
        rows[row["id"]] = row
    for row in rows.values():
        parent = row.get("parent")
        if parent and parent not in rows:
            raise ValueError("unknown discovery parent")
        # Cycles other than the self-parent of an actual tool are invalid.
        if parent == row["id"] and not (
            row["kind"] == "workshop" and row["id"].startswith("Tool:")
            and row["href"] == SITE + "tools/#" + row["id"].split(":", 1)[1]
        ):
            raise ValueError("invalid discovery self-parent")
        seen = {row["id"]}
        while parent and parent != row["id"]:
            if parent in seen:
                raise ValueError("cyclic discovery parent")
            seen.add(parent)
            row = rows[parent]
            parent = row.get("parent")
    return rows


def pdf_receipt(report, commit, parse_toon):
    """The deploy-time Aoi observation; only metadata enters the chat index."""
    if not isinstance(report, bytes) or not report or len(report) > PDF_REPORT_MAX_BYTES:
        raise ValueError("missing or unbounded source report")
    rows = pdf_rows(report.decode("utf-8"), commit, parse_toon)
    if not rows:
        raise ValueError("missing PDF reference records")
    return {"schema": PDF_SCHEMA, "source_commit": commit, "source_sha256": sha256(report).hexdigest(),
            "source_lines": report.count(b"\n") + int(not report.endswith(b"\n")), "rows": rows}


def with_pdf_receipt(data, receipt, commit):
    """A reference receipt must name the Aoi revision recorded in this build."""
    validate_catalog(data)
    if (not isinstance(receipt, dict) or receipt.get("schema") != PDF_SCHEMA
            or not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit)
            or receipt.get("source_commit") != commit
            or not isinstance(receipt.get("source_sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", receipt["source_sha256"])
            or type(receipt.get("source_lines")) is not int
            or not 1 <= receipt["source_lines"] <= PDF_REPORT_MAX_LINES
            or not isinstance(receipt.get("rows"), list) or not receipt["rows"]):
        return data, False
    evidence = A0 + commit + "/" + PDF_REPORT
    rows = receipt["rows"]
    if any(not isinstance(row, dict) or not _pdf_source_href_valid(row.get("href"), evidence, receipt["source_lines"]) or row.get("reference_only") is not True
           or not isinstance(row.get("id"), str) or not row["id"].startswith(("PdfSource:", "PdfReference:")) for row in rows):
        return data, False
    merged = {"schema": SCHEMA, "rows": [*data["rows"], *rows]}
    try:
        validate_catalog(merged)
    except (TypeError, ValueError):
        return data, False
    return merged, True


class Discovery:
    """A single in-memory vector projection for all queries against one catalog revision."""
    def __init__(self, data, kg, exact_match):
        self.rows = validate_catalog(data)
        self.texts = {ident:_search_text(" ".join(_fields(row))) for ident,row in self.rows.items()}
        self.index=kg.vector_index(self.texts,keep=64,doc_tf_cap=2)
        self.hybrid=kg.hybrid_search
        self.exact_match=exact_match

    def _in_topic(self,row,topic):
        held=set()
        while row.get("parent") and row["parent"]!=row["id"]:
            parent=row["parent"]
            if parent==topic:return True
            if parent in held or parent not in self.rows:return False
            held.add(parent);row=self.rows[parent]
        return False

    def scope_choices(self):
        """Existing parents and recorded repository topics, not inferred relations."""
        parents = {row["parent"] for row in self.rows.values() if row.get("parent")}
        choices = {ident: self.rows[ident]["label"] for ident in parents if ident in self.rows}
        for row in self.rows.values():
            choices.update({tag["id"]: tag["label"] for tag in row.get("topics", ())})
        return [{"id": ident, "label": choices[ident]}
                for ident in sorted(choices, key=lambda ident: (choices[ident].casefold(), ident))]

    def search(self,query,*,kind="",topic="",k=12,floor=VECTOR_FLOOR):
        if not isinstance(topic, str) or kind not in ("","workshop","topic","form","repository"):
            raise ValueError("invalid discovery scope")
        if topic and topic not in self.rows and not any(topic in _topic_ids(row) for row in self.rows.values()):
            raise ValueError("unknown topic")
        if not isinstance(query, str) or len(query) > 160:
            raise ValueError("query must contain at most 160 characters")
        if type(k) is not int or not 0 <= k <= 50:
            raise ValueError("k must be between 0 and 50")
        query = _search_text(query).strip()
        scope=[ident for ident,row in self.rows.items() if (not kind or row["kind"]==kind)
               and (not topic or ident==topic or self._in_topic(row,topic) or topic in _topic_ids(row))]
        if not query:return []
        def exact(text,word):
            return bool(self.exact_match(text,word,max_matches=1,multiline=True))
        terms=query.split()
        keyword=[]
        match_kind={}
        for ident in scope:
            row=self.rows[ident]; title=_search_text(row["label"])
            if all(exact(self.texts[ident],term) for term in terms):
                direct=all(exact(title,term) for term in terms)
                priority=(not exact(title,query),not direct,not exact(self.texts[ident],query),len(title),ident)
                keyword.append((priority,ident))
                match_kind[ident]="label" if direct else "metadata"
        hits=self.hybrid(self.index,query,keyword_ids=[i for _,i in sorted(keyword)],eligible_ids=scope,k=k,vector_floor=floor)
        return [{**self.rows[h["id"]],"keyword_match":h["keyword_match"],"vector_score":h["vector_score"],
                 "match_scope":match_kind.get(h["id"],"vector")} for h in hits]
