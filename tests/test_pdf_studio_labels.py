"""📄 PDF工房: visible field labels stay Japanese, and the explanation above the app is two sentences, its details folded below (#842)."""
import html
import re
import runpy
from pathlib import Path

import pysaiyanweboo as ui

ROOT = Path(__file__).resolve().parents[1]
RICH = runpy.run_path(str(ROOT / "tools/rich_markdown.py"))


def test_pdf_studio_fields_hide_variable_names_and_urns():
    fields = [{"name": "applicantName", "label": "氏名・読み", "ontology": "urn:portfolio:document-field:applicantName", "required": False, "value": ""}]
    pdf = RICH["document_field_form"](fields, scope="pdf-studio-value-geometry", state="open", geometry=True)
    assert "<small>" not in pdf
    assert "urn:portfolio:document-field:applicantName" in pdf
    assert 'data-ontology="urn:portfolio:document-field:applicantName"' in pdf
    assert "氏名・読み" in pdf
    assert 'placeholder="氏名・読み"' in pdf and 'value=""' in pdf
    assert "概念ID" not in pdf + RICH["document_field_form"](fields, scope="pdf-studio", state="open")
    import pytest
    with pytest.raises(ValueError, match="PDF workshop"):
        RICH["document_field_form"](fields, scope="rich-markdown", state="hidden")


def test_pdf_studio_says_the_tokyo_limits_once_above_and_folds_the_details_in_its_manual():
    panel = RICH["pdf_panel"](ui)
    assert "この工房の様式は東京都版の複製です。" not in panel
    page = RICH["around_app"](ui, panel, "docs/site.md#pdf-studio", "pdf-studio")
    top = re.search(r'data-at="top">(.*?)</section>', page, re.S)[1]
    manual = re.search(r'<dialog\b[^>]*id="pdf-studio-manual".*?</dialog>', page, re.S)[0]
    assert 'data-at="bottom"' not in page
    # Above the app: two short sentences, shown (not folded), with the limit a person must know before filling anything in.
    said = re.sub(r"<[^>]+>|\s|✏️", "", top)
    assert "東京都の様式などをもとにした学習用の見本で、提出には使えません。" in said and "<details" not in top
    assert said.count("。") == 2 and len(said) <= 80
    # In ❓: the whole note, closed.
    assert page.count("この工房の様式は東京都版の複製です。") == 1 and "この工房の様式は東京都版の複製です。" in manual and "他県では書式が異なります。" in manual
    assert "銃砲刀剣類の登録は都道府県ごとに行い" in manual and "m_shinsei_11_r0404" in manual
    assert manual.count("<details") == 9 and not re.search(r"<details[^>]*\sopen", manual)
    assert "https://www.kensetsu.metro.tokyo.lg.jp/jimusho/ichiken/doro-kasen-kanri/senyo" in manual
    assert "research/tokyo_pdf_text_layer.md" in manual and "編集・印刷の対象には含みません" in manual

    # A procedure group is not a ninth printable case. The official navigation
    # contains only static, exact public links, never values from the form.
    # Isolate the actual last accordion item independently of markup around it.
    npo_item, = [item for item in re.findall(r'<details\b[^>]*>.*?</details>', manual, re.S) if "NPO法人の設立認証（公式手続き・参照のみ）" in item]
    assert "NPO法人の設立認証（公式手続き・参照のみ）" in npo_item
    prefix = "https://www.seikatubunka1.metro.tokyo.lg.jp/houjin/npo_houjin/"
    expected = [prefix + path for path in (
        "establishment/0000001148.html", "documents/form/0000001161.html",
        "documents/form/files/0000001161/011-shoshiki9-keisan.xlsx",
        "documents/form/files/0000001161/012-shoshiki10-keisan.xlsx",
    )]
    assert re.findall(r'href="([^"]+)"', npo_item) == expected
    assert "オンライン・郵送・窓口" in npo_item and "Excelの計算内容は未検証" in npo_item
    assert "工房で編集・印刷する様式には含まれません" in npo_item
    assert not re.search(r'<(?:form|input|script)\b|\son\w+=', npo_item)
    assert all(url not in panel and url not in top for url in expected)


def test_pdf_studio_opens_the_shared_casebook_before_view_script_runs():
    panel = RICH["pdf_panel"](ui)
    manuscript = RICH["read"](RICH["SITE"] + "#pdf-studio")
    rows = RICH["app_data"](manuscript, "pdf-studio")["library"]
    expected = ["library", *(item["id"] for item in RICH["pdf_form_cases"]())]
    assert [row["case"] for row in rows] == expected
    options = re.search(r'<select\b[^>]*id="pdf-studio-case"[^>]*>(.*?)</select>', panel, re.S)[1]
    assert re.findall(r'<option value="([^"]+)"', options) == expected
    assert re.findall(r'<option value="([^"]+)" selected', options) == ["library"]
    source = re.search(r'<textarea id="pdf-studio-source"[^>]*>(.*?)</textarea>', panel, re.S)[1]
    assert html.unescape(source) == RICH["read"](RICH["DOCUMENT_LIBRARY"])
    assert '<details id="pdf-studio-fields" open>' in panel
    assert '<div id="pdf-studio-mode" hidden>' in panel
    assert '<details id="pdf-studio-text" hidden>' in panel
    assert 'id="pdf-studio-original-load"' in panel and 'id="pdf-studio-original-apply"' in panel
    assert '<input id="pdf-studio-original-file" class="ui-input" type="file" accept=".md,.markdown,.toon" data-chrome-private>' in panel
    assert "better-than-word?edit=document-library" not in panel


def test_pdf_studio_puts_the_page_preview_first_on_narrow_screens():
    panel = RICH["pdf_panel"](ui)
    assert "@media(max-width:900px){#pdf-studio-workspace{display:flex;flex-direction:column}#pdf-studio-preview{max-height:480px}" in panel
    assert "#pdf-studio-workspace>[data-ui-design-region=preview]{order:-1}}" in panel
    # The authored order stays form, preview in the markup.
    assert panel.index('data-ui-design-region="form"') < panel.index('data-ui-design-region="preview"')


def test_pdf_studio_keeps_the_side_icons_while_it_loads():
    pages = runpy.run_path(str(ROOT / "scripts/project_pages.py"))
    css = pages["LIBRARY_CHROME_CSS"]
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome .ui-world-side>details[hidden]{display:block}" in css
    assert "html[data-ui-view-loading=pdf-studio] #tools-chrome[data-ui-view-loading] .ui-world-side [data-menu=tool]{visibility:visible}" in css
    assert "html[data-ui-view-loading=pdf-studio]{overflow-y:scroll}" in css

def test_application_assistance_uses_pdf_save_room_and_the_canonical_rule(tmp_path):
    import json
    import subprocess
    import sys
    from scripts import project_pages as pages, discovery
    from scripts.application_assistance_ui import definition
    from scripts.cli_support import rich_markdown as rich
    from scripts.unit_studio import unit_panel
    rule, _, link = definition()
    panel = RICH["pdf_panel"](ui)
    assert '<h1>📄 申請・PDF工房</h1>' in panel
    assert panel.index('data-application-assistance') < panel.index('id="pdf-studio-workspace"')
    assert 'data-assist-form data-chrome-private' in panel and 'data-ui-draft' not in panel.split('data-assist-form')[1].split('</form>')[0]
    assert 'data-application-assistance' not in unit_panel(ui)["tools/#unit-studio"]
    assert all(row["url"] in panel for row in rule["sources"]) and link in panel
    assert 'href="https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/r08.htm" target="_blank" rel="noopener noreferrer">令和8年分・国税庁の公式様式</a>' in panel
    assert "医療費控除の正式様式をまだ編集・出力できません" in panel
    assert "下のPDF様式を利用するか" not in panel
    assert "書き方・根拠（令和8年分の明細書記載要領）" in panel
    graph = rich._onto_graphs().table_graph(rule, scope="pdf-studio/" + rule["procedure"])
    procedure, = [node for node in graph["nodes"] if node["type"] == "Procedure"]
    graph["nodes"].append({"id":"Tool:pdf-studio","type":"Tool","name":"申請・PDF工房"})
    graph["edges"].append({"source":procedure["id"],"relation":"partOf","target":"Tool:pdf-studio"})
    index = discovery.validate_catalog(discovery.catalog(graph, {"pdf-studio"}))
    assert index[procedure["id"]]["href"].endswith("/tools/#pdf-studio?procedure=iryohi-kojo")
    assert "医療費控除" in index[procedure["id"]]["about"]
    assert '["application_assistance", "assess", [input?.rule, input?.answers]]' in pages.SAVE_JS
    sources = pages.save_sources()
    assert sources["application_assistance.py"] == (ROOT / "vendor/aoi_application_assistance.py").read_text(encoding="utf-8")
    assert sources["unitcalc.py"] == (ROOT / "vendor/unitcalc.py").read_text(encoding="utf-8")
    for name in ("makimono_pyodide.py","unitcalc.py","application_assistance.py"):
        (tmp_path / name).write_text(sources[name],encoding="utf-8")
    (tmp_path / "rule.json").write_text(json.dumps(rule),encoding="utf-8")
    code = """
import json,sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from makimono_pyodide import invoke_json
rule=json.loads((Path(sys.argv[1]) / "rule.json").read_text())
assess=lambda facts, source=rule: json.loads(invoke_json("application_assistance","assess",json.dumps({"args":[source,facts]})))
base={"tax_year":2026,"method":"ordinary","total_income_yen":{"min":1500000,"max":2000000},
      "expense_groups":[{"eligible":True,"paid_yen":120000,"reimbursement_yen":0,"reimbursement_status":"confirmed"}]}
got=assess(base)
assert got["status"]=="estimate" and (got["worksheet"]["G"]["minimum_yen"],got["worksheet"]["G"]["maximum_yen"])==(20000,45000)
groups=[{"eligible":True,"paid_yen":90000,"reimbursement_yen":100000,"reimbursement_status":"confirmed"},base["expense_groups"][0]]
exact=assess(dict(base,total_income_yen=1500000,expense_groups=groups))
assert exact["status"]=="calculated" and exact["worksheet"]["G"]["minimum_yen"]==45000
assert assess({})["next_question"]["path"]=="tax_year"
assert assess(dict(base,method="self-medication"))["status"]=="unsupported"
assert assess(base,dict(rule,source_state="changed"))["status"]=="source-needs-review"
"""
    done=subprocess.run([sys.executable,"-I","-c",code,str(tmp_path)],capture_output=True,text=True,timeout=120)
    assert done.returncode == 0, done.stderr



def test_pdf_original_file_draft_handler_reopens_without_applying_or_losing_edits():
    """Exercise the actual file handler and explicit Apply wiring, with a synthetic local File."""
    import shutil
    import subprocess
    import pytest

    if not shutil.which("node"):
        pytest.skip("Node is unavailable")
    js = RICH["PDF_STUDIO_JS"]
    handler = js[js.index("const readOriginalManuscript ="):js.index('originalApply.addEventListener("click"')]
    script = r"""
const assert=require("node:assert/strict");
const item={id:"geometry",source_note:"# Geometry\n\nRegistered note\n\n```toon\n"};
const config={source:"# Canonical library\n",geometries:[item]};
let picker={value:"library"},editRevision=0,busy=false,originalLoadTicket=0,originalDraftPending=false,originalDraftCase,originalDraftRevision;
let confirm=false,asked=0;
const panel={isConnected:true},window={confirm(){asked++;return confirm}};
let originalEdit={value:"",defaultValue:"",disabled:true},originalState={textContent:""},originalApply={disabled:true};
const originalOpen={addEventListener(event,fn){this.click=fn}}, originalFile={files:[],value:"",addEventListener(event,fn){this.change=fn}};
const geometryCase=()=>picker.value==="geometry"?item:undefined;
const editedToon=async()=> "id: geometry\ntext: original\n";
""" + handler + r"""
const open=async(name,text)=>{originalFile.files=[new File([text],name)];originalFile.value=name;await originalFile.change();
assert.equal(originalFile.value,"");};
(async()=>{
 await open("library.md","# Edited library\n");
 assert.equal(originalEdit.value,"# Edited library\n");assert.equal(originalDraftPending,true);
 assert.equal(config.source,"# Canonical library\n");assert.equal(originalApply.disabled,false);
 // An unopened file is pending even before the textarea is touched.
 await open("another.md","replace");assert.equal(asked,1);assert.equal(originalEdit.value,"# Edited library\n");
 confirm=true;
 await open("geometry.toon","id: geometry\n");assert.match(originalState.textContent,/対応する様式/);assert.equal(originalEdit.value,"# Edited library\n");
 await open("geometry.md",item.source_note+"id: geometry\n```\n");assert.match(originalState.textContent,/対応する様式/);
 picker.value="geometry";editRevision++;
 await open("geometry.toon","id: geometry\ntext: edited\n");assert.equal(originalEdit.value,"id: geometry\ntext: edited\n");
 const saved=item.source_note+originalEdit.value.trimEnd()+"\n```\n";
 await open("geometry.md",saved);assert.equal(originalEdit.value,"id: geometry\ntext: edited\n");
 await open("wrong.md","# Not the registered geometry\n");assert.match(originalState.textContent,/Markdown原稿ではありません/);
 await open("wrong.txt","bad");assert.match(originalState.textContent,/選択してください/);
 await open("invalid.toon",new Uint8Array([0xff]));assert.match(originalState.textContent,/⚠️/);
 await open("large.toon","x".repeat(256*1024+1));assert.match(originalState.textContent,/256KB/);
 assert.equal(originalEdit.value,"id: geometry\ntext: edited\n");
 // A slower file read cannot replace a newly typed draft or a changed case.
 let finish; const old=loadOriginalDraft(()=>new Promise(resolve=>{finish=resolve}),true);
 originalEdit.value="newer keystroke";finish("old file");await old;
 assert.equal(originalEdit.value,"newer keystroke");assert.match(originalState.textContent,/置き換えませんでした/);
 let finish2;const old2=loadOriginalDraft(()=>new Promise(resolve=>{finish2=resolve}),true);
 picker.value="library";editRevision++;finish2("old geometry");await old2;
 assert.equal(originalEdit.value,"newer keystroke");
 assert.equal(config.source,"# Canonical library\n");
 await originalOpen.click();assert.equal(originalEdit.value,config.source);assert.equal(originalDraftPending,false);
 console.log("local file draft checks passed");
})().catch(error=>{console.error(error);process.exitCode=1});
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert "local file draft checks passed" in done.stdout
    apply = js[js.index('originalApply.addEventListener("click"'):js.index("document.addEventListener('ui-chrome-action', async event => {", js.index('originalApply.addEventListener("click"'))]
    assert "applyGeometrySource(" in apply and "prepareManuscript(text)" in apply and "originalDraftPending=false" in apply


def test_pdf_frame_edits_round_trip_without_moving_other_fields_or_changing_page():
    """Synthetic blank geometry; the original line positions and non-frame metadata remain authoritative."""
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("Node is unavailable")
    script = "const assert=require('node:assert/strict');\n" + RICH["PDF_FRAME_HELPERS_JS"] + r"""
const geometry={unit:"0.01pt",page:{width:10000,height:20000},
  x:[100,200,300,500],y:[100,200,400,600],
  rects:[{l:0,t:0,r:1,b:1},{l:2,t:2,r:3,b:3}],
  strokes:[{x1:500,y1:600,x2:800,y2:900,width:10,dash:[20,10]}],
  texts:[{id:"p1-t001",x:110,y:150,text:"項目名",source:"pdf-text"}],
  overlays:[]};
const original={id:"fixture",pages:[{number:1,geometry}],fields:[{name:"field",value:"",placements:[{x:500,y:800}]}]};
const edited=structuredClone(original), a=pdfFrameBounds(geometry);
const changes=new Map([["1/0",pdfFrameDrag(a[0],50,70,"move",geometry.page,true)],
  ["1/2",pdfFrameDrag(a[2],250,100,"last",geometry.page,false)]]);
pdfFrameOverlay(edited.pages[0].geometry,1,changes);
const after=pdfFrameBounds(edited.pages[0].geometry);
assert.deepEqual(after,[[150,170,250,270],a[1],[500,600,1050,1000]]);
assert.deepEqual(edited.pages[0].geometry.texts,geometry.texts);
assert.deepEqual(edited.fields,original.fields);
assert.deepEqual(edited.pages[0].geometry.page,geometry.page);
const opened=structuredClone(edited);
assert.deepEqual([...pdfFrameRead(original,opened)], [...changes]);
assert.deepEqual(opened,original);
assert.deepEqual(pdfFrameDrag(a[0],-999,-999,"move",geometry.page,true),[0,0,100,100]);
assert.deepEqual(pdfFrameDrag(a[0],999,999,"nw",geometry.page,true),[199,199,200,200]);
assert.deepEqual(pdfFrameDrag(a[0],99999,99999,"se",geometry.page,true),[100,100,10000,20000]);
for(const missing of ["page","x","y","rects","strokes"]){
  const bad=structuredClone(edited);delete bad.pages[0].geometry[missing];
  assert.throws(()=>pdfFrameRead(original,bad),/原本の座標または頁が一致しません/);
}
for(const change of ["rect-count","stroke-style","axis","out-of-page","page"]){
  const bad=structuredClone(edited),g=bad.pages[0].geometry;
  if(change==="rect-count")g.rects.pop();
  if(change==="stroke-style")g.strokes[0].width=99;
  if(change==="axis")g.x.push(9999);
  if(change==="out-of-page")g.strokes[0].x1=-1;
  if(change==="page")bad.pages[0].number=2;
  assert.throws(()=>pdfFrameRead(original,bad));
}
console.log("frame edit tests passed");
"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert "frame edit tests passed" in done.stdout


def test_pdf_completed_pages_use_the_canonical_artifact_tabs_and_pager():
    from scripts import project_pages
    panel = RICH["pdf_panel"](ui)
    assert panel.count('id="pdf-studio-page-rail"') == 1
    assert panel.count('id="pdf-studio-page-pager"') == 1
    assert 'data-ui-artifact-wrap' in panel and 'data-ui-operation-pin' in panel
    assert 'data-pdf-page' not in panel and '#pdf-studio-page-toc ol' not in panel
    assert 'sandbox="allow-same-origin"' in panel
    assets = project_pages.render(ui)
    from pswlib.sources import js_source
    for name in ("artifact-tabs.js", "pager.js"):
        assert assets[project_pages.ASSET_BASE + "js/" + name] == js_source(name).encode()
