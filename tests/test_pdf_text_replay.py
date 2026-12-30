"""Portable, self-authored PDF geometry/text fixture: no original PDF, model or network."""
import hashlib
import runpy
import zlib
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/pdf-text-replay.toon.zlib"
RICH = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))
RAW_SHA = "c31d6b74858bef698fdc27acc675e9a69b1a3e5d19818a7945c413d75fb734b0"
PACKET_SHA = "c16a0d9823a56355044e30d18a8992ef13e580c80ce9b0a99114d34b25c9b352"


def test_pdf_text_replay_is_exact_and_uses_existing_renderer():
    packet = FIXTURE.read_bytes()
    raw = zlib.decompress(packet)
    assert (len(raw), len(packet)) == (907, 475)
    assert hashlib.sha256(packet).hexdigest() == PACKET_SHA
    assert hashlib.sha256(raw).hexdigest() == RAW_SHA
    doc = RICH["_toon"]().parse_toon(raw)
    assert RICH["_toon"]().dump_toon(doc).encode() == raw
    assert doc["source"] == "synthetic-no-personal-data"
    assert doc["field"] == {"name": "applicantName", "label": "氏名", "value": "", "placeholder": "氏名"}
    svg = ElementTree.fromstring(RICH["pdf_geometry_svg"](doc["geometry"], "合成検査"))
    ns = {"s": "http://www.w3.org/2000/svg"}
    texts = svg.findall(".//s:g[@data-pdf-text='true']/s:text", ns)
    assert [node.text for node in texts] == ["漢字", "ひらがな", "カタカナ", "Latin ABC", "0123456789", "全角Ａ９", "<訂正>&"]
    assert [node.attrib["data-pdf-text-id"] for node in texts] == [f"p1-t{n:03d}" for n in range(1, 8)]
    assert [int(node.attrib["y"]) for node in texts] == list(range(4000, 16001, 2000))
    assert all(node.attrib["x"] == "2400" for node in texts)
    assert svg.attrib["viewBox"] == "0 0 59500 84200"
    assert svg.find(".//s:line", ns).attrib["stroke-dasharray"] == "200 100"


def test_pdf_text_replay_detects_corrupt_packet():
    packet = FIXTURE.read_bytes()
    broken = packet[:-1] + bytes([packet[-1] ^ 1])
    try:
        zlib.decompress(broken)
    except zlib.error:
        pass
    else:
        raise AssertionError("corrupted zlib checksum accepted")


def test_local_pdf_review_uses_original_revision_and_actual_output_text():
    """Exact generated browser helpers + existing Aoi receipt + Ironmate final SVG."""
    import json
    import shutil
    import subprocess
    import pytest

    if not shutil.which("node"):
        pytest.skip("generated browser helper check needs Node")
    script = r"""
const assert=(b,m)=>{if(!b)throw Error(m)};
const dim={width:59532,height:84204};
const viewport={width:595.32,height:842.04,transform:[1,0,0,-1,0,842.04]};
const Util={transform:(a,b)=>[a[0]*b[0]+a[2]*b[1],a[1]*b[0]+a[3]*b[1],a[0]*b[2]+a[2]*b[3],a[1]*b[2]+a[3]*b[3],a[0]*b[4]+a[2]*b[5]+a[4],a[1]*b[4]+a[3]*b[5]+a[5]]};
const native={str:"MISSING NOTE <&>",transform:[12,0,0,12,20,750],width:105};
const position=pdfReviewPosition(native,viewport,dim,Util);
assert(position&&position.x===2000&&position.y===9204&&position.size===1200&&position.width===10500,"native geometry");
assert(pdfReviewPosition({...native,transform:[0,12,-12,0,20,750]},viewport,dim,Util)===null,"rotation rejected");
assert(pdfReviewPosition({...native,width:10000},viewport,dim,Util)===null,"bounds rejected");
assert(pdfReviewPosition(native,{...viewport,width:600},dim,Util)===null,"wrong page size");
assert(JSON.stringify(pdfReviewManualPosition(["20","92.04","12","105"],dim))===JSON.stringify(position),"explicit manual geometry");
for(const values of [["","92.04","12","105"],["20","2","12","105"],["20","92.04","12","600"],["-1","92.04","12","105"]])assert(pdfReviewManualPosition(values,dim)===null,"bad explicit geometry");
const supplement={id:"p2-t1000",text:native.str,...position,source:"edited"};
assert(pdfLocalSupplementValid(supplement,2,dim),"valid reviewed supplement");
for(const bad of [{id:"p1-t1000"},{id:"p2-t001"},{text:"x".repeat(201)},{x:-1},{width:999999},{source:"guess"},{payload:"x"}]){
  assert(!pdfLocalSupplementValid({...supplement,...bad},2,dim),"invalid row accepted "+JSON.stringify(bad));
}
const make=(id,text)=>({id,kind:"other",native:text,expected:text,ocr:[],reviewed:null,mappedId:null,position:null});
const p={number:1,inventoryVerified:true,outputChecked:true,regions:[make("p1-r1","A"),make("p1-r2","repeat"),make("p1-r3","repeat")]};
pdfReviewAutoMap(p,new Map([["p1-t001","A"],["p1-t002","repeat"],["p1-t003","repeat"]]));
assert(p.regions.map(r=>r.mappedId).join(",")==="p1-t001,,","only unique match");
const p2={number:2,inventoryVerified:true,outputChecked:true,regions:[{...make("p2-r1",native.str),reviewed:native.str,mappedId:supplement.id,kind:"instruction"}]};
const item={official:{sha256:"a".repeat(64)}};
const review={pages:[{...p,regions:[p.regions[0]]},p2]};
const outputs=new Map([[1,new Map([["p1-t001","A"]])],[2,new Map([[supplement.id,native.str]])]]);
const complete=pdfReviewInputs(item,review,outputs);
outputs.get(2).delete(supplement.id);
const missing=pdfReviewInputs(item,review,outputs);
outputs.get(2).set(supplement.id,native.str);outputs.get(2).set("p2-t001","EXTRA");
const extra=pdfReviewInputs(item,review,outputs);
console.log(JSON.stringify({supplement,complete,missing,extra}));
"""
    result = json.loads(subprocess.check_output(
        ["node", "-e", RICH["PDF_LOCAL_REVIEW_HELPERS_JS"] + script], text=True))
    gate = runpy.run_path(str(ROOT / "vendor/aoi_pdf_text_coverage.py"))["audit_text_coverage"]
    assert gate(**result["complete"])["coverage_complete"]
    assert not gate(**result["missing"])["coverage_complete"]
    assert not gate(**result["extra"])["coverage_complete"]

    # The same accepted supplement is a normal edited TOON row. Test the actual
    # provider's serializer, rather than allowing a synthetic source match to
    # stand in for text read from the final result.
    row = result["supplement"]
    geometry = {"unit": "0.01pt", "page": {"width": 59532, "height": 84204},
                "x": [0, 59532], "y": [0, 84204], "rects": [], "strokes": [], "texts": [row]}
    toon = RICH["_toon"]().dump_toon(geometry)
    assert RICH["_toon"]().parse_toon(toon) == geometry
    svg = RICH["pdf_geometry_svg"](geometry, "合成追記検査")
    ns = {"s": "http://www.w3.org/2000/svg"}
    tree = ElementTree.fromstring(svg)
    printed = tree.find(".//s:text[@data-pdf-text-id='p2-t1000']", ns)
    assert printed.text == row["text"] and not tree.findall(".//s:script", ns)
    result["complete"]["observed"]["pages"][1]["regions"][0]["rendered"] = printed.text
    assert gate(**result["complete"])["coverage_complete"]
    assert "&lt;&amp;&gt;" in svg


def test_local_review_case_metadata_retains_all_original_pages_and_source_revision():
    cases = RICH["pdf_form_cases"]()
    assert len(cases) == 7
    assert [len(case["official"]["pages"]) for case in cases] == [2, 2, 2, 2, 1, 1, 2]
    assert [[p["texts"] for p in case["official"]["pages"]] for case in cases] == [
        [66, 0], [190, 0], [196, 0], [270, 0], [36], [36], [44, 0]]
    for case in cases:
        doc = RICH["_toon"]().parse_toon(case["toon"])
        assert case["official"]["sha256"] == doc["source_sha256"]
        assert case["official"]["href"] == doc["href"]
        assert all(field["value"] == "" for field in doc["fields"])
    import pysaiyanweboo as ui
    page = RICH["pdf_panel"](ui)
    assert 'id="pdf-studio-review" data-chrome-private hidden' in page
    assert 'id="pdf-review-file" type="file"' in page
    assert "原本PDFはこの端末から送信しません" in page


def test_pdf_coverage_bridge_accepts_only_pdf_panel_and_uses_fixed_provider():
    import shutil
    import subprocess
    import pytest
    import ast

    if not shutil.which("node"):
        pytest.skip("bridge check needs Node")
    # Exercise the actual handler without booting Pyodide or accepting outside-scope calls.
    source = ast.parse((ROOT / "scripts/project_pages.py").read_text(encoding="utf-8"))
    save_js = next(ast.literal_eval(node.value) for node in source.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "SAVE_JS" for target in node.targets))
    handler = save_js.split("const toon = event => {", 1)[1].split("const heard = new WeakSet()", 1)[0]
    code = r"""
const calls=[];const doc={};const panel={matches:s=>s==="#pdf-studio-panel",ownerDocument:doc};
const ironmate=(...args)=>{calls.push(args);return Promise.resolve({coverage_complete:true});};
const assert=(b,m)=>{if(!b)throw Error(m);};
const make=(target,currentTarget=doc)=>({target,currentTarget,detail:{op:"pdf-coverage",input:{expected:{test:1},observed:{test:2}},resolve(){},reject(){throw Error("unexpected reject");}},preventDefault(){this.claimed=true;}});
""" + "const toon = event => {" + handler + r"""
const bad=make({matches:()=>false,ownerDocument:doc});toon(bad);assert(!bad.claimed&&!calls.length,"outside PDF scope");
const wrongDoc=make(panel,{});toon(wrongDoc);assert(!wrongDoc.claimed&&!calls.length,"wrong document");
const good=make(panel);toon(good);assert(good.claimed&&calls.length===1,"PDF scope not routed");
assert(JSON.stringify(calls[0])===JSON.stringify(["aoi_pdf_text_coverage","audit_text_coverage",[{test:1},{test:2}]]),"wrong module or args");
"""
    subprocess.run(["node", "-e", code], check=True)
