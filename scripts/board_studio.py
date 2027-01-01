"""Manual 2D placement in the 3D workshop; FFSS owns occupancy, ASCII Artist draws."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from fluidlib.grid_placement import Placement, PlacementBoard
from ascii_artist import grid_svg

KINDS = ('rook', 'knight', 'bishop', 'queen', 'king', 'pawn')
GLYPHS = ('♖','♘','♗','♕','♔','♙','♜','♞','♝','♛','♚','♟')
BACK = ('rook','knight','bishop','queen','king','bishop','knight','rook')
TEMPLATES = tuple((kind, ((0, 0),)) for kind in KINDS)
ROOM = 'tools/model-board/python.json'


def initial_record():
    board = PlacementBoard(8, 8, TEMPLATES, tuple(
        Placement(f'{side}-{row}-{column}', kind, row, column, variant=side)
        for side, rows in (('black', ((0, BACK), (1, ('pawn',)*8))),
                           ('white', ((6, ('pawn',)*8), (7, BACK))))
        for row, kinds in rows for column, kind in enumerate(kinds)))
    return {'schema': 'manual-board/1', 'board': board.record(), 'turn': 'white'}


def _board(record: Any):
    if (not isinstance(record, dict) or set(record) != {'schema','board','turn'}
            or record['schema'] != 'manual-board/1' or record['turn'] not in ('white','black')):
        raise ValueError('invalid manual-board/1 record')
    board = PlacementBoard.from_record(record['board'])
    if (board.width, board.height, board.templates) != (8, 8, TEMPLATES) or len(board.placements) > 32:
        raise ValueError('invalid board dimensions or piece templates')
    if any(p.variant not in ('white','black') or p.quarter_turn != 0 for p in board.placements):
        raise ValueError('invalid piece variant or orientation')
    return board


def shown(record):
    board = _board(record)
    by = {p.id: p for p in board.placements}
    occupied = board.occupancy()
    palette = [{'value':i,'char':chr(65+i),'color':color} for i,color in enumerate(('#e9dfca','#af9d80'))]
    palette += [{'value':i+2,'char':chr(67+i),'color':'#e9dfca' if i<6 else '#af9d80',
                 'glyph':g,'label':('white ' if i<6 else 'black ')+KINDS[i%6]} for i,g in enumerate(GLYPHS)]
    matrix = []
    for row in range(board.height):
        values = []
        for column in range(board.width):
            p = by.get(occupied.get((row,column)))
            values.append((row+column)%2 if p is None else 2+KINDS.index(p.template)+(6 if p.variant=='black' else 0))
        matrix.append(values)
    return {'record': record, 'svg': grid_svg({'matrix':matrix,'items':palette,'title':'Board'},pixel_width=320,pixel_height=320)}


def act(record, op, id=None, row=None, column=None, target=None):
    board = _board(record)
    if op == 'move': board = board.move(id,row,column)
    elif op == 'swap': board = board.swap(id,target)
    elif op == 'replace': board = board.replace_at(id,target)
    else: raise ValueError('invalid placement operation')
    return shown({**record,'board':board.record()})


def restore(text):
    from ironlib.json_structure import parse_toon
    if not isinstance(text,str) or len(text.encode()) > 65536: raise ValueError('board file is too large')
    return shown(parse_toon(text))


def save(record):
    from ironlib.json_structure import dump_toon
    _board(record)
    return dump_toon(record)


def python_sources():
    from scripts.cli_support import makimono_room_source, rich_markdown as rich
    import ascii_artist, markdown
    return {**makimono_room_source(), **rich.toon_sources(),
            'ascii_artist.py': Path(ascii_artist.__file__).read_text(encoding='utf-8'),
            'markdown.py': Path(markdown.__file__).read_text(encoding='utf-8'),
            'board_studio.py': Path(__file__).read_text(encoding='utf-8'),
            **{name: Path(path).read_text(encoding='utf-8') for name,path in rich.ffss_files('grid_placement.py').items()}}


CSS = '''#model-board{min-width:0;margin-block:1rem}#model-board .board-controls{display:flex;flex-wrap:wrap;gap:6px;align-items:center}#model-board :is(.ui-button,.ui-input){min-height:44px;max-width:100%;min-width:0}#model-board-view svg{width:min(100%,320px);height:auto;color:#161616;margin:auto;touch-action:manipulation}#model-board-view rect{cursor:pointer}#model-board-view .selected{stroke:#066;stroke-width:.08px}#model-board-status{overflow-wrap:anywhere}'''
SCRIPT = r'''import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {downloadText} from "./vendor/pswb/js/records.js";
const root=document.getElementById("model-board");
const cfg=JSON.parse(root.querySelector("[data-board-config]").textContent),w=cfg.words;
const $=id=>root.querySelector("#model-board-"+id), controls=[...root.querySelectorAll("[data-board-control]")];
let record=cfg.initial, selected=null, room, busy=false, generation=0;
const cell=(r,c)=>record.board.placements.find(p=>p.row===r&&p.column===c);
const mark=()=>{$("view").querySelectorAll("rect").forEach(el=>el.classList.toggle("selected",!!selected&&cell(+el.dataset.gridRow,+el.dataset.gridColumn)?.id===selected));$("from").value=selected||"";};
const turn=()=>{$("turn").textContent=record.turn==="white"?w.board_white:w.board_black;};
const repaint=()=>{$("from").replaceChildren(new Option(w.board_select,""),...record.board.placements.map(p=>new Option(`${p.variant==='white'?w.board_light:w.board_dark} ${cfg.glyphs[p.template]} ${p.row+1},${p.column+1}`,p.id)));mark();turn();};
const status=s=>{$("status").textContent=s;};
function paint(got){record=got.record;$("view").innerHTML=got.svg;selected=null;repaint();}
async function ask(fn,args,done){if(busy)return;const mine=++generation;busy=true;controls.forEach(c=>c.disabled=true);status(w.board_pending);try{room??=pythonRoom({runtime:cfg.pyodide,sources:cfg.sources,module:"makimono_pyodide"});if(!room.ready)await room.boot();if(mine!==generation)return;const got=JSON.parse(await room.call("invoke_json",["board_studio",fn,JSON.stringify({args})]));if(mine!==generation)return;done(got);status(w.board_ready);}catch(error){if(mine===generation)status(w.board_error);}finally{if(mine===generation){busy=false;controls.forEach(c=>c.disabled=false);}}}
function leave(){generation++;if(room){room.close();room=undefined;}busy=false;controls.forEach(c=>c.disabled=false);status("");}
for(const event of ["ui-chrome-view","ui-view-loading"])document.addEventListener(event,ev=>{if(ev.detail?.name&&ev.detail.name!=="model-studio")leave();});addEventListener("pagehide",leave);root.addEventListener("toggle",()=>{if(!root.open)leave();});
function action(op){if(busy||!selected)return;const [r,c]=$("to").value.split(",").map(Number);ask("act",[record,op,selected,r,c,cell(r,c)?.id||null],paint);}
for(let r=0;r<8;r++)for(let c=0;c<8;c++)$("to").add(new Option(`${r+1},${c+1}`,`${r},${c}`));
$("view").addEventListener("click",event=>{if(busy)return;const hit=event.target.closest("rect[data-grid-row]");if(!hit)return;const r=+hit.dataset.gridRow,c=+hit.dataset.gridColumn,p=cell(r,c);$("to").value=`${r},${c}`;if(!selected){selected=p?.id||null;mark();return;}if(p){if(p.id===selected){selected=null;mark();}else status(w.board_occupied);return;}action("move");});
$("from").onchange=()=>{selected=$("from").value||null;mark();};
for(const op of ["move","swap","replace"])$(op).onclick=()=>action(op);
$("cancel").onclick=()=>{if(busy)return;generation++;selected=null;mark();status("");};$("turn").onclick=()=>{if(busy)return;generation++;record={...record,turn:record.turn==='white'?'black':'white'};selected=null;mark();turn();status("");};
$("save").onclick=()=>ask("save",[record],text=>downloadText("board.toon",text,"text/plain;charset=utf-8"));
$("open").onclick=()=>{if(!busy)$("file").click();};
$("file").onchange=async()=>{const file=$("file").files[0];$("file").value="";if(!file||busy)return;if(file.size>65536||!file.name.toLowerCase().endsWith(".toon"))return status(w.board_error);const mine=++generation;try{const text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());if(mine===generation&&!busy)ask("restore",[text],paint);}catch(error){if(mine===generation)status(w.board_error);}};
repaint();'''


def panel(words):
    from scripts.cli_support import rich_markdown as rich
    from pswlib.shared import script_json, module_script
    from scripts.chat import RUNTIME
    rooms = rich.room_bundles(python_sources(), ROOM)
    record = initial_record()
    e = lambda key: html.escape(words[key], quote=True)
    button = lambda key: f'<button type="button" class="ui-button" id="model-board-{key}" data-board-control>{e("board_"+key)}</button>'
    cfg = script_json(dict(initial=record,words={key:value for key,value in words.items() if key.startswith('board_')},
                           glyphs=dict(zip(KINDS,GLYPHS[:6])),pyodide=RUNTIME['pyodide'],sources=['./'+name.removeprefix('tools/') for name in rooms]))
    body = (f'<details id="model-board"><summary>{e("board_title")}</summary><p>{e("board_note")}</p>'
            f'<div id="model-board-view">{shown(record)["svg"]}</div>'
            '<div class="board-controls">'+f'<button type="button" class="ui-button" data-board-control id="model-board-turn">{e("board_white")}</button>'
            + button('cancel') + button('save') + button('open') + '<input type="file" data-board-control id="model-board-file" accept=".toon" hidden></div>'
            '<div class="board-controls">'+f'<label>{e("board_from")} <select id="model-board-from" class="ui-input" data-board-control></select></label>'
            +f'<label>{e("board_to")} <select id="model-board-to" class="ui-input" data-board-control></select></label>'
            +button('move')+button('swap')+button('replace')+'</div><p id="model-board-status" role="status" aria-live="polite"></p>'
            +f'<script type="application/json" data-board-config>{cfg}</script></details>')
    return body, module_script(SCRIPT), rich.room_files(rooms)
