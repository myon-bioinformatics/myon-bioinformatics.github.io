"""Manual 2D placement in the 3D workshop; FFSS owns occupancy, ASCII Artist draws."""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from fluidlib.grid_placement import Placement, PlacementBoard
from fluidlib import color_number_match
from ascii_artist import grid_svg

KINDS = ('rook', 'knight', 'bishop', 'queen', 'king', 'pawn')
GLYPHS = ('♖','♘','♗','♕','♔','♙','♜','♞','♝','♛','♚','♟')
TEMPLATES = tuple((kind, ((0, 0),)) for kind in KINDS)
ROOM = 'tools/model-board/python.json'
RIG_ROOM = 'tools/model-board/rig.json'
RIG_PROVIDER = 'vendor/pythdragoras_joint_kinematics_3d.py'


def initial_record(start):
    """Project the authored 4-rank arrangement through FFSS occupancy."""
    if (type(start) is not dict or set(start) != {'turn', 'ranks'}
            or start['turn'] not in ('white', 'black')
            or type(start['ranks']) is not list or len(start['ranks']) != 4):
        raise ValueError('invalid initial board arrangement')
    rows = set()
    sides = []
    pieces = []
    for rank in start['ranks']:
        if (type(rank) is not dict or set(rank) != {'side', 'row', 'pieces'}
                or rank['side'] not in ('white', 'black')
                or type(rank['row']) is not int or not 0 <= rank['row'] < 8
                or rank['row'] in rows
                or type(rank['pieces']) is not list or len(rank['pieces']) != 8
                or any(kind not in KINDS for kind in rank['pieces'])):
            raise ValueError('invalid initial board rank')
        side, row = rank['side'], rank['row']
        rows.add(row)
        sides.append(side)
        pieces.extend(Placement(f'{side}-{row}-{column}', kind, row, column, variant=side)
                      for column, kind in enumerate(rank['pieces']))
    if sides.count('white') != 2 or sides.count('black') != 2:
        raise ValueError('invalid initial board sides')
    board = PlacementBoard(8, 8, TEMPLATES, tuple(pieces))
    return {'schema': 'manual-board/1', 'board': board.record(), 'turn': start['turn']}


def _board(record: Any):
    if (not isinstance(record, dict) or not {'schema','board','turn'} <= set(record) <= {'schema','board','turn','clock','ended'}
            or record['schema'] != 'manual-board/1' or record['turn'] not in ('white','black')):
        raise ValueError('invalid manual-board/1 record')
    ended = record.get('ended', False)
    if type(ended) is not bool or ('ended' in record and not ended):
        raise ValueError('invalid board finish state')
    if 'clock' in record:
        clock = record['clock']
        if (not isinstance(clock, dict) or set(clock) != {'initial_ms','white_ms','black_ms'}
                or any(type(value) is not int for value in clock.values())
                or not 60_000 <= clock['initial_ms'] <= 3_600_000
                or any(not 0 <= clock[side + '_ms'] <= clock['initial_ms'] for side in ('white','black'))
                or (not ended and min(clock['white_ms'],clock['black_ms']) == 0)):
            raise ValueError('invalid board time budget')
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
    if record.get('ended'): raise ValueError('finished board')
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


def card_game(record, operation, card_id=None, mode=None, color=None):
    """One room endpoint; the provider owns all legal actions and visible cards."""
    game = color_number_match
    if operation in ("new", "reveal") and (card_id is not None or color is not None):
        raise ValueError("unexpected card or color")
    if operation != "new" and mode is not None:
        raise ValueError("unexpected mode")
    if operation == "new":
        if record is not None and game.checked(record)["phase"] != "finished":
            raise ValueError("finish current game before starting another")
        next_record = game.new_game(mode="basic" if mode is None else mode)
    elif operation == "reveal":
        next_record = game.act(game.conceal(record), "reveal")
    else:
        next_record = game.act(record, operation, card_id, color=color)
    return {"record": next_record, "view": game.visible(next_record)}


def rig_provider_source():
    """One existing canonical fixed provider; include it only in the optional rig room."""
    return (Path(__file__).resolve().parents[1] / RIG_PROVIDER).read_text(encoding="utf-8")


def rig_figure(source):
    if __package__ == "scripts":
        from scripts.cli_support import cli_args, toon as codec
        provider = cli_args.load_vendored("portfolio_pythdragoras_joint_kinematics_3d",
                                         Path(__file__).resolve().parents[1] / RIG_PROVIDER)
    else:
        from ironlib import json_structure as codec
        import pythdragoras_joint_kinematics_3d as provider
    if type(source) is not str or len(source.encode('utf-8')) > 256 * 1024:
        raise ValueError('expected bounded TOON text')
    data = codec.parse_toon(source)
    if not isinstance(data, dict) or set(data) != {'schema','unit','root_translation','joints'}:
        raise ValueError('unexpected rig document fields')
    if data['schema'] != 'explicit-rig/1' or data['unit'] not in ('mm','cm','m'):
        raise ValueError('expected explicit-rig/1 and length unit')
    joints = data['joints']
    if not isinstance(joints, list) or not 1 <= len(joints) <= 128:
        raise ValueError('expected 1 through 128 joints')
    for row in joints:
        if not isinstance(row, dict) or set(row) != {'name','parent','offset','euler_order','angles_rad'}:
            raise ValueError('invalid joint row')
        if type(row['name']) is not str or not (1 <= len(row['name']) <= 40) or any(ord(char) < 32 or 127 <= ord(char) < 160 for char in row['name']) or not row['name'].strip():
            raise ValueError('invalid joint label')
    names = [r['name'] for r in joints]
    if len(set(names)) != len(names):
        raise ValueError('duplicate joint name')
    parents = [r['parent'] for r in joints]
    poses = provider.forward_kinematics_skeleton(parents, [r['offset'] for r in joints],
        [provider.euler_to_rotation_matrix(r['angles_rad'],r['euler_order']) for r in joints],
        root_translation=data['root_translation'])
    positions=[p.position for p in poses]
    # Host visualization only, no recalculation. Plotly breaks each bone at null.
    xyz = dict(zip('xyz', zip(*positions)))
    edges = [[positions[parent],positions[i],(None,None,None)] for i,parent in enumerate(parents) if parent != -1]
    edge_xyz = dict(zip('xyz', zip(*(p for edge in edges for p in edge)))) if edges else dict.fromkeys('xyz',[])
    axis=lambda k:{'title':f'{k} ({data["unit"]})'}
    return {'data':[{'type':'scatter3d','mode':'lines',**edge_xyz,'name':'bones','hoverinfo':'skip'},
                    {'type':'scatter3d','mode':'markers+text',**xyz,'name':'joints','text':[html.escape(name) for name in names],'textposition':'top center','hovertemplate':'%{text}<extra></extra>'}],
            'layout':{'scene':{'aspectmode':'data',**{f'{k}axis':axis(k) for k in 'xyz'}},'margin':{'l':0,'r':0,'t':0,'b':0}},
            'positions':positions}


def python_sources():
    from scripts.cli_support import makimono_room_source, rich_markdown as rich
    import ascii_artist, markdown
    return {**makimono_room_source(), **rich.toon_sources(),
            'ascii_artist.py': Path(ascii_artist.__file__).read_text(encoding='utf-8'),
            'markdown.py': Path(markdown.__file__).read_text(encoding='utf-8'),
            'board_studio.py': Path(__file__).read_text(encoding='utf-8'),
            **{name: Path(path).read_text(encoding='utf-8') for name,path in rich.ffss_files('grid_placement.py', 'color_number_match.py').items()}}


CSS = '''#model-rig{min-width:0}#model-rig-source{display:block;width:100%;box-sizing:border-box}#model-rig-view{position:relative;width:100%;min-width:0}#model-rig-view .rig-graph{width:100%;height:clamp(240px,38vh,420px);min-width:0}#model-rig-view .rig-pending{position:absolute;inset-inline:0;top:0;visibility:hidden}#model-rig-status{overflow-wrap:anywhere}#model-board{min-width:0;margin-block:1rem}#model-board>summary>h2{display:inline;font-size:1.1rem;margin:0}#model-board .board-controls{display:flex;flex-wrap:wrap;gap:6px;align-items:center}#model-board :is(.ui-button,.ui-input){min-height:44px;max-width:100%;min-width:0}#model-board-view svg{width:min(100%,320px);height:auto;color:#161616;margin:auto;touch-action:manipulation}#model-board-view rect{cursor:pointer}#model-board-view .selected{stroke:#066;stroke-width:.08px}#model-board-status{overflow-wrap:anywhere}#model-card-match{min-width:0;margin-top:1rem}#model-card-match .card-hand{display:flex;flex-wrap:wrap;gap:6px;min-width:0}#model-card-match .card-hand button{min-width:44px;min-height:44px;max-width:100%;border-inline-start:6px solid var(--card-color,currentColor);white-space:normal}#model-card-match [data-card-color=red]{--card-color:#b91c1c}#model-card-match [data-card-color=blue]{--card-color:#2563eb}#model-card-match [data-card-color=green]{--card-color:#15803d}#model-card-match [data-card-color=amber]{--card-color:#b45309}#model-card-match [aria-pressed=true]{outline:2px solid var(--ui-accent,currentColor)}'''
SCRIPT = r'''import {pythonRoom} from "./vendor/pswb/js/async-task.js";
import {downloadText} from "./vendor/pswb/js/records.js";
import {historyClass} from "./vendor/pswb/js/input.js";
import {deadlineClock,formatCountdown} from "./vendor/pswb/js/deadline-clock.js";
const root=document.getElementById("model-board");
const cfg=JSON.parse(root.querySelector("[data-board-config]").textContent),w=cfg.words;
const $=id=>root.querySelector("#model-board-"+id), controls=[...root.querySelectorAll("[data-board-control]")];
const cards=root.querySelector("#model-card-match"), cardEl=id=>cards.querySelector("#model-card-"+id);
const tabs=root.querySelector(":scope > [data-ui-tabs]"), tabInputs=[...tabs.querySelectorAll(".ui-tab-input")];
const activeTab=index=>root.open&&root.isConnected&&!document.hidden&&!root.closest("[data-ui-view]")?.hidden&&tabInputs[index].checked;
const boardActive=()=>activeTab(0), cardActive=()=>activeTab(1), rigActive=()=>activeTab(2);
let record=cfg.initial, selected=null, room, busy=false, generation=0;
let cardRecord=null,cardView=null,cardSelected=null,cardRevealed=false,cardEpoch=0;
const cell=(r,c)=>record.board.placements.find(p=>p.row===r&&p.column===c);
const mark=()=>{$("view").querySelectorAll("rect").forEach(el=>el.classList.toggle("selected",!!selected&&cell(+el.dataset.gridRow,+el.dataset.gridColumn)?.id===selected));$("from").value=selected||"";};
const turn=()=>{$("turn").textContent=record.turn==="white"?w.board_white:w.board_black;};
const repaint=()=>{$("from").replaceChildren(new Option(w.board_select,""),...record.board.placements.map(p=>new Option(`${p.variant==='white'?w.board_light:w.board_dark} ${cfg.glyphs[p.template]} ${p.row+1},${p.column+1}`,p.id)));mark();turn();};
const status=s=>{$("status").textContent=s;};
const activeBudget=()=>record.clock?.[record.turn+"_ms"]??0;
function expireClock(){
  if(!record.clock||record.ended)return;
  record={...record,clock:{...record.clock,[record.turn+"_ms"]:0},ended:true};
  selected=null;mark();refreshClock();$("clock-status").textContent=w.board_clock_expired;
}
let handoffNow=null;
const clock=deadlineClock({now:()=>handoffNow??performance.now(),onTick:()=>renderClockTimes(),onExpire:expireClock});
function snapshot(){
  if(!clock.running)return record;
  const ms=Math.ceil(clock.remaining());
  return {...record,clock:{...record.clock,[record.turn+"_ms"]:ms},...(ms===0?{ended:true}:{})};
}
function stopTurnClock(){
  const ms=Math.ceil(clock.pause());
  if(ms===0){expireClock();return false;}
  record={...record,clock:{...record.clock,[record.turn+"_ms"]:ms}};return true;
}
function pauseClock(){
  if(clock.running){
    clock.tick();
    if(clock.running){
      if(stopTurnClock())$("clock-status").textContent=w.board_clock_paused;
    }
  }
  refreshClock();
}
function renderClockTimes(){
  const now=snapshot();
  for(const [id,side] of [["white-time","white"],["black-time","black"]]){
    const output=$(id),text=now.clock?formatCountdown(Math.ceil(now.clock[side+"_ms"]/1000)):"—";
    if(output.textContent!==text)output.textContent=text;
  }
}
function refreshClock(){
  const now=snapshot(),timed=!!now.clock,running=clock.running,ended=!!now.ended;
  const inactive=!boardActive(),blocked=inactive||ended||(timed&&!running);
  $("clock-minutes").disabled=busy||inactive||timed||ended;
  $("clock-start").disabled=busy||inactive||ended;
  $("clock-start").textContent=running?w.board_clock_pause:timed?w.board_clock_resume:w.board_clock_start;
  $("finish").disabled=busy||inactive||ended;
  for(const id of ["from","to","move","swap","replace","cancel","turn"])$(id).disabled=busy||blocked;
  for(const id of ["save","open","file"])$(id).disabled=busy||inactive;
  renderClockTimes();
}
function startClock(){
  if(busy||record.ended||!boardActive())return;
  if(clock.running){pauseClock();return;}
  if(!record.clock){
    const minutes=Number($("clock-minutes").value);
    if(!Number.isInteger(minutes)||minutes<1||minutes>60){$("clock-status").textContent=w.board_clock_invalid;return;}
    const ms=minutes*60000;
    record={...record,clock:{initial_ms:ms,white_ms:ms,black_ms:ms}};
  }
  $("clock-status").textContent=w.board_clock_running;clock.start(activeBudget());refreshClock();
}
$("clock-start").onclick=startClock;
$("finish").onclick=()=>{
  if(busy||record.ended||!boardActive())return;
  pauseClock();if(record.ended)return;record={...record,ended:true};selected=null;mark();
  $("clock-status").textContent=w.board_clock_finished;refreshClock();
};
document.addEventListener("visibilitychange",()=>{if(document.hidden){pauseClock();concealCards();}else{refreshClock();renderCards();}});
$("turn").addEventListener("keydown",event=>{if(event.repeat&&(event.key==="Enter"||event.key===" "))event.preventDefault();});
function paint(got){record=got.record;$("view").innerHTML=got.svg;selected=null;repaint();refreshClock();}
function paintMove(got){
  clock.tick();
  if(record.ended){status("");return false;}
  // The worker's placement result cannot replace the clock state advanced while it ran.
  paint({...got,record:{...record,board:got.record.board}});
}
function paintRestore(got){
  clock.stop();paint(got);
  $("clock-status").textContent=record.ended?w.board_clock_finished:record.clock?w.board_clock_paused:"";
}
async function ask(fn,args,done,feedback={report:status,pending:w.board_pending,ready:w.board_ready,error:w.board_error}){if(busy)return;const mine=++generation;busy=true;controls.forEach(c=>c.disabled=true);renderCards();feedback.report(feedback.pending);try{room??=pythonRoom({runtime:cfg.pyodide,sources:rigActive()?[...cfg.sources,cfg.rigSource]:cfg.sources,module:"makimono_pyodide"});if(!room.ready)await room.boot();if(mine!==generation)return;const got=JSON.parse(await room.call("invoke_json",["board_studio",fn,JSON.stringify({args})]));if(mine!==generation)return;const result=done(got);if(result instanceof Promise){if(await result!==false&&mine===generation)feedback.report(feedback.ready);}else if(result!==false)feedback.report(feedback.ready);}catch(error){if(mine===generation)feedback.report(feedback.error);}finally{if(mine===generation){busy=false;controls.forEach(c=>c.disabled=false);refreshClock();renderCards();feedback.settled?.();}}}
function leave(){pauseClock();generation++;if(room){room.close();room=undefined;}busy=false;controls.forEach(c=>c.disabled=false);selected=null;mark();status("");refreshClock();concealCards();}
// Native checked state is the sole tab selection. The existing leave path invalidates pending results,
// settles the clock, clears board selection and conceals card hands before another subtool can act.
tabs.addEventListener("change",event=>{if(tabInputs.includes(event.target))leave();});
for(const event of ["ui-chrome-view","ui-view-loading"])document.addEventListener(event,ev=>{
  if(ev.detail?.name&&ev.detail.name!=="model-studio")leave();
  else if(ev.detail?.name==="model-studio"){refreshClock();renderCards();}
});
addEventListener("pagehide",leave);
root.addEventListener("toggle",()=>{if(!root.open)leave();else{refreshClock();renderCards();}});
function action(op){if(!boardActive())return;clock.tick();if(busy||record.ended||(record.clock&&!clock.running)||!selected)return;const [r,c]=$("to").value.split(",").map(Number);ask("act",[record,op,selected,r,c,cell(r,c)?.id||null],paintMove);}
for(let r=0;r<8;r++)for(let c=0;c<8;c++)$("to").add(new Option(`${r+1},${c+1}`,`${r},${c}`));
$("view").addEventListener("click",event=>{if(!boardActive())return;clock.tick();if(busy||record.ended||(record.clock&&!clock.running))return;const hit=event.target.closest("rect[data-grid-row]");if(!hit)return;const r=+hit.dataset.gridRow,c=+hit.dataset.gridColumn,p=cell(r,c);$("to").value=`${r},${c}`;if(!selected){selected=p?.id||null;mark();return;}if(p){if(p.id===selected){selected=null;mark();}else status(w.board_occupied);return;}action("move");});
$("from").onchange=()=>{if(!boardActive()||busy||record.ended||(record.clock&&!clock.running))return;selected=$("from").value||null;mark();};
for(const op of ["move","swap","replace"])$(op).onclick=()=>action(op);
$("cancel").onclick=()=>{if(busy||!boardActive())return;generation++;selected=null;mark();status("");};$("turn").onclick=event=>{
  if(busy||!boardActive()||record.ended||event.detail>1||(record.clock&&!clock.running))return;
  // Settle both sides against the one monotonic instant of the explicit press.
  // The shared clock still owns all deadlines and scheduling.
  handoffNow=performance.now();
  try{
    clock.tick();if(record.ended)return;
    if(clock.running){
      // Ignore a second rapid handoff before the new turn has had even one tick.
      if(activeBudget()-clock.remaining()<250)return;
      if(!stopTurnClock())return;
    }
    generation++;record={...record,turn:record.turn==="white"?"black":"white"};
    if(record.clock)clock.start(activeBudget());
    selected=null;mark();turn();status("");refreshClock();
  }finally{handoffNow=null;}
};
$("save").onclick=()=>{if(!boardActive())return;clock.tick();ask("save",[snapshot()],text=>downloadText("board.toon",text,"text/plain;charset=utf-8"));};
$("open").onclick=()=>{if(!busy&&boardActive())$("file").click();};
$("file").onchange=async()=>{const file=$("file").files[0];$("file").value="";if(!file||busy||!boardActive())return;if(file.size>65536||!file.name.toLowerCase().endsWith(".toon"))return status(w.board_error);pauseClock();const mine=++generation;try{const text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());if(mine===generation&&!busy&&boardActive())ask("restore",[text],paintRestore);}catch(error){if(mine===generation)status(w.board_error);}};
const cardStatus=text=>{cardEl("status").textContent=text;};
const colorName=color=>w["card_color_"+color];
const cardName=row=>row.action==="wild"?w.card_action_wild:colorName(row.color)+" "+(row.action?w["card_action_"+row.action.replace("-","_")]:row.number);
const gameText=(text,values)=>Object.entries(values).reduce((out,[key,val])=>out.replace("{"+key+"}",val),text);
function renderCards(){
  const view=cardView,active=cardActive(),shown=!!view&&cardRevealed&&view.phase==="play"&&active;
  const hand=cardEl("hand"),focused=hand.contains(document.activeElement)?document.activeElement.dataset.cardId:null;
  hand.replaceChildren();
  const top=view?cardName(view.discard)+(view.wild_color?" · "+gameText(w.card_chosen_color,{color:colorName(view.wild_color)}):""):"";
  cardEl("top").textContent=view?gameText(w.card_top_label,{card:top}):w.card_not_started;
  cardEl("counts").textContent=view?gameText(w.card_counts,{first:view.counts[0],second:view.counts[1],draw:view.draw_count}):"";
  cardEl("turn").textContent=!view?"":view.phase==="finished"?gameText(view.winner===null?w.card_blocked:w.card_won,{player:(view.winner??0)+1}):gameText(shown?w.card_playing:w.card_handoff,{player:view.turn+1});
  if(shown)for(const card of view.hand){
    const button=document.createElement("button");button.type="button";button.className="ui-button";
    button.textContent=cardName(card);button.dataset.cardId=card.id;
    if(card.color)button.dataset.cardColor=card.color;if(card.action)button.dataset.cardAction=card.action;
    button.dataset.playable=String(card.playable);button.setAttribute("aria-pressed",String(cardSelected===card.id));
    button.disabled=busy;button.onclick=()=>{if(!busy&&cardActive()){cardSelected=cardSelected===card.id?null:card.id;cardEl("color").value="";renderCards();}};hand.append(button);
  }
  const selected=shown?view.hand.find(row=>row.id===cardSelected&&row.playable):null,wild=selected?.action==="wild",color=cardEl("color");
  cardEl("color-label").hidden=!wild;if(!wild)color.value="";color.disabled=busy||!active||!wild;
  const able={new:!view||view.phase==="finished",reveal:!!view&&view.phase!=="finished"&&!shown,hide:shown,
    discard:!!selected&&(!wild||Boolean(color.value)),draw:shown&&view.can_draw,
    pass:shown&&view.can_pass,cancel:shown&&cardSelected!==null};
  for(const [id,allowed] of Object.entries(able))cardEl(id).disabled=busy||!active||!allowed;
  cardEl("mode").disabled=busy||!active||!able.new;
  if(shown&&!busy&&focused)focusCard(focused);
}
function focusCard(id){
  [...cardEl("hand").querySelectorAll("[data-card-id]")].find(button=>button.dataset.cardId===String(id)&&!button.disabled)?.focus({preventScroll:true});
}
function focusPublic(){
  const button=cardEl(cardView?.phase==="finished"?"new":"reveal");if(!button.disabled)button.focus({preventScroll:true});
}
function concealCards(){++cardEpoch;cardSelected=null;cardRevealed=false;cardStatus("");renderCards();}
function cardAction(op){
  if(busy||!cardActive()||cardEl(op).disabled)return;
  const source=cardEl(op),hadFocus=document.activeElement===source;
  if(op==="cancel"){const previous=cardSelected;cardSelected=null;renderCards();if(hadFocus)focusCard(previous);return;}
  if(op==="hide"){concealCards();if(hadFocus)focusPublic();return;}
  const mine=++cardEpoch,report=text=>{if(mine===cardEpoch&&cardActive())cardStatus(text);};
  let committed=false;
  ask("card_game",[cardRecord,op,op==="discard"?cardSelected:null,op==="new"?cardEl("mode").value:null,op==="discard"?cardEl("color").value||null:null],got=>{
    if(mine!==cardEpoch||!cardActive())return false;
    cardRecord=got.record;cardView=got.view;cardSelected=null;cardRevealed=got.view.phase==="play";committed=true;renderCards();
  },{report,pending:w.card_pending,ready:w.card_ready,error:w.card_error,settled:()=>{
    if(!hadFocus||mine!==cardEpoch||!cardActive()||![source,document.body].includes(document.activeElement))return;
    if(!committed){if(!source.disabled)source.focus({preventScroll:true});return;}
    if(cardRevealed)focusCard(cardView.hand[0]?.id);else focusPublic();
  }});
}
cardEl("color").onchange=renderCards;
for(const op of ["new","reveal","hide","discard","draw","pass","cancel"])cardEl(op).onclick=()=>cardAction(op);
repaint();refreshClock();renderCards();
const rig=root.querySelector("#model-rig"), rigEl=id=>rig.querySelector("#model-rig-"+id);
const rigSource=rigEl("source"), rigView=rigEl("view"), rigStatus=rigEl("status");
const RigHistory=historyClass(value=>{if(typeof value!=="string"||new TextEncoder().encode(value).length>256*1024)throw Error(w.rig_invalid);return value;});
let rigHistory=null, rigHeld=null, rigAccepted=null, rigEpoch=0, rigPlot=null, rigGraph=null, rigPicked="dog";
const rigFeedback={pending:w.rig_pending,ready:w.rig_ready,error:w.rig_invalid,settled:()=>rigControls()};
const rigHistoryKeys=["undo","undo-2","redo","redo-2","hold","restore"];
const meshRoot=root.closest("main")??root.closest("[data-ui-view]");
function rigChromeScope(active){
  // The common header adopts exactly one source per action. While this explicit
  // subtab is selected it owns the header; the solid's native controls remain local.
  for(const key of rigHistoryKeys){
    const own=rigEl(key), mesh=meshRoot?.querySelector("#model-"+key);
    const mark=(el,want)=>{
      if(!el)return;
      if(want&&el.getAttribute("data-chrome-history")!==key)el.setAttribute("data-chrome-history",key);
      else if(!want&&el.hasAttribute("data-chrome-history"))el.removeAttribute("data-chrome-history");
    };
    if(active){mark(mesh,false);mark(own,true);}else{mark(own,false);mark(mesh,true);}
  }
}
function rigControls(live=rigActive()){
  rigChromeScope(live);
  const h=rigHistory, clean=rigSource.value===rigAccepted;
  const set=(id,enabled)=>{const field=rigEl(id);if(field.disabled===enabled)field.disabled=!enabled;};
  for(const id of ["apply","sample","open","file"])set(id,live&&!busy);
  set("save",live&&!busy&&rigAccepted!==null&&clean);
  set("undo",live&&!busy&&!!h&&h.index>=1);set("undo-2",live&&!busy&&!!h&&h.index>=2);
  set("redo",live&&!busy&&!!h&&h.index+1<h.items.length);set("redo-2",live&&!busy&&!!h&&h.index+2<h.items.length);
  set("hold",live&&!busy&&rigAccepted!==null&&clean);set("restore",live&&!busy&&rigHeld!==null);
}
function rigLeave(active=rigActive()){rigEpoch++;rigStatus.textContent="";rigControls(active);}
function rigDraw(text,mode="commit"){
  if(!rigActive()||busy)return;
  if(new TextEncoder().encode(text).length>256*1024){rigStatus.textContent=w.rig_invalid;return;}
  const epoch=++rigEpoch;
  rigEl("apply").disabled=true;
  ask("rig_figure",[text],async got=>{
    if(epoch!==rigEpoch||!rigActive())return false;
    const plot=await import("./vendor/plotly.js");
    if(epoch!==rigEpoch||!rigActive())return false;
    const layout={...got.layout,autosize:true,font:{color:getComputedStyle(rigView).color},paper_bgcolor:"rgba(0,0,0,0)"};
    const next=document.createElement("div");next.className="rig-graph rig-pending";rigView.append(next);
    try{
      await plot.newPlot(next,got.data,layout,{responsive:true});
      if(epoch!==rigEpoch||!rigActive()){plot.purge(next);next.remove();return false;}
    }catch(error){plot.purge(next);next.remove();throw error;}
    if(rigGraph){rigPlot.purge(rigGraph);rigGraph.remove();}
    rigGraph=next;rigPlot=plot;next.classList.remove("rig-pending");rigAccepted=text;rigSource.value=text;rigPicked=Object.keys(cfg.rigSamples).find(key=>cfg.rigSamples[key]===text)??"";rigEl("sample").value=rigPicked;
    if(!rigHistory)rigHistory=new RigHistory(text);
    else if(mode==="commit")rigHistory.commit(text);
    else if(mode==="restore")rigHistory.commit(text);
    else if(mode.startsWith("undo")||mode.startsWith("redo")){
      const steps=mode.endsWith("-2")?2:1;
      for(let i=0;i<steps;i++)rigHistory[mode.startsWith("undo")?"undo":"redo"]();
    }
    rigView.dataset.state="ready";return true;
  },{...rigFeedback,report:value=>{if(epoch===rigEpoch&&rigActive())rigStatus.textContent=value;}});
  rigControls();
}
rigEl("apply").onclick=()=>rigDraw(rigSource.value);
rigSource.addEventListener("input",()=>{rigEpoch++;rigStatus.textContent=w.rig_changed;rigControls();});
rigEl("sample").onchange=()=>{
  if(!rigActive()||busy)return;
  const choice=rigEl("sample").value;
  if(!Object.hasOwn(cfg.rigSamples,choice)){rigEl("sample").value=rigPicked;return;}
  if(rigSource.value!==rigAccepted&&rigSource.value!==cfg.rigSamples[rigPicked]&&!confirm(w.rig_replace)){
    rigEl("sample").value=rigPicked;return;
  }
  rigPicked=choice;rigSource.value=cfg.rigSamples[choice];rigEpoch++;rigStatus.textContent=w.rig_changed;rigControls();
};
rigEl("save").onclick=()=>{if(rigActive()&&!busy&&rigAccepted!==null&&rigSource.value===rigAccepted)downloadText("rig.toon",rigAccepted,"text/plain;charset=utf-8");};
rigEl("open").onclick=()=>{if(rigActive()&&!busy)rigEl("file").click();};
rigEl("file").onchange=async event=>{
  const file=event.target.files[0];event.target.value="";
  if(!file||!rigActive()||busy)return;
  const epoch=++rigEpoch;rigStatus.textContent=w.rig_pending;
  try{if(file.size>256*1024)throw Error(w.rig_invalid);const text=new TextDecoder("utf-8",{fatal:true}).decode(await file.arrayBuffer());
    if(epoch===rigEpoch&&rigActive())rigDraw(text);
  }catch(error){if(epoch===rigEpoch&&rigActive())rigStatus.textContent=w.rig_invalid;}
};
for(const name of rigHistoryKeys)rigEl(name).onclick=()=>{
  if(!rigActive()||busy||rigEl(name).disabled)return;
  if(name==="hold"){rigHeld=rigAccepted;rigControls();return;}
  if(name==="restore")return rigDraw(rigHeld,name);
  const steps=name.endsWith("-2")?2:1,index=rigHistory.index+(name.startsWith("undo")?-steps:steps);
  rigDraw(rigHistory.items[index],name);
};
tabs.addEventListener("change",event=>{if(tabInputs.includes(event.target))rigLeave();});
root.addEventListener("toggle",()=>rigLeave());
for(const event of ["ui-chrome-view","ui-view-loading"])document.addEventListener(event,ev=>{
  if(ev.detail?.name&&ev.detail.name!=="model-studio")rigLeave(false);else if(rigActive())rigControls();
});
document.addEventListener("visibilitychange",()=>{if(document.hidden){if(tabInputs[2].checked)leave();rigLeave(false);}else rigControls();});
addEventListener("pagehide",()=>rigLeave(false));
rigControls();
'''


def rig_panel_html(words, rig_samples):
    e = lambda key: html.escape(words[key], quote=True)
    rig_button = lambda key, label: f'<button type="button" class="ui-button" id="model-rig-{key}">{e(label)}</button>'
    histories = "".join(f'<button type="button" class="ui-button" id="model-rig-{key}" data-rig-history="{key}">{e("rig_"+key.replace("-","_"))}</button>'
                        for key in ("undo","undo-2","redo","redo-2","hold","restore"))
    return (f'<section id="model-rig"><h3>{e("rig_title")}</h3><p>{e("rig_note")}</p>'
                 f'<label>{e("rig_sample")} <select class="ui-input" id="model-rig-sample"><option value="" hidden></option><option value="dog" selected>{e("rig_dog")}</option><option value="eagle">{e("rig_eagle")}</option></select></label>'
                 f'<label>{e("rig_source")}<textarea class="ui-input" id="model-rig-source" rows="10" spellcheck="false" autocomplete="off" placeholder="{e("rig_placeholder")}">{html.escape(rig_samples["dog"])}</textarea></label>'
                 '<div class="board-controls">'+rig_button("apply","rig_apply")+rig_button("save","rig_save")+rig_button("open","rig_open")
                 +f'<input type="file" id="model-rig-file" accept=".toon" aria-label="{e("rig_open")}" hidden></div>'
                 +'<div class="board-controls" data-ui-rig-history>'+histories+'</div>'
                 +f'<div id="model-rig-view" role="img" aria-label="{e("rig_title")}" data-state="pending"></div><p id="model-rig-status" role="status" aria-live="polite"></p></section>')


def panel(words, rig, board_start):
    from scripts.cli_support import rich_markdown as rich
    from pswlib.shared import script_json, module_script
    from pswlib.page import tabs_html
    from scripts.chat import RUNTIME
    rooms = rich.room_bundles(python_sources(), ROOM)
    if not isinstance(rig, dict) or set(rig) != {"dog", "eagle"}:
        raise ValueError("expected authored dog and eagle rig samples")
    rig_samples = {key: rich._toon().dump_toon(value) for key, value in rig.items()}
    for value in rig_samples.values():
        rig_figure(value)
    record = initial_record(board_start)
    e = lambda key: html.escape(words[key], quote=True)
    button = lambda key: f'<button type="button" class="ui-button" id="model-board-{key}" data-board-control>{e("board_"+key)}</button>'
    cfg = script_json(dict(initial=record,words={key:value for key,value in words.items() if key.startswith(('board_', 'card_', 'rig_'))},
                           glyphs=dict(zip(KINDS,GLYPHS[:6])),pyodide=RUNTIME['pyodide'],sources=['./'+name.removeprefix('tools/') for name in rooms],
                           rigSource='./'+RIG_ROOM.removeprefix('tools/'),rigSamples=rig_samples))
    card_button = lambda key: f'<button type="button" class="ui-button" id="model-card-{key}" data-board-control disabled>{e("card_"+key)}</button>'
    options = lambda keys: "".join(f'<option value="{key}">{e("card_color_"+key)}</option>' for key in keys)
    card_panel = (f'<section id="model-card-match"><h3>{e("card_title")}</h3>'
                  f'<p>{e("card_note")}</p><label>{e("card_mode")} <select class="ui-input" id="model-card-mode" data-board-control disabled>'
                  f'<option value="basic">{e("card_mode_basic")}</option><option value="actions">{e("card_mode_actions")}</option></select></label>'
                  '<p id="model-card-turn" role="status" aria-live="polite"></p>'
                  '<p id="model-card-top"></p><p id="model-card-counts"></p>'
                  f'<div id="model-card-hand" class="card-hand" role="group" aria-label="{e("card_hand")}"></div>'
                  f'<label id="model-card-color-label" hidden>{e("card_choose_color")} <select class="ui-input" id="model-card-color" data-board-control disabled>'
                  f'<option value="">{e("card_choose_prompt")}</option>{options(color_number_match.COLORS)}</select></label>'
                  '<div class="board-controls">'+''.join(card_button(key) for key in
                    ('new','reveal','hide','discard','draw','pass','cancel'))+'</div>'
                  '<p id="model-card-status" role="status" aria-live="polite"></p></section>')
    board_panel = (f'<section id="model-board-match"><p>{e("board_note")}</p>'
            f'<div id="model-board-view">{shown(record)["svg"]}</div>'
            '<div class="board-controls">'+f'<button type="button" class="ui-button" data-board-control id="model-board-turn">{e("board_"+record["turn"])}</button>'
            + button('cancel') + button('finish') + button('save') + button('open') + f'<input type="file" data-board-control id="model-board-file" accept=".toon" aria-label="{e("board_open")}" hidden></div>'
            '<div class="board-controls">'+f'<label>{e("board_clock_minutes")} <input data-board-control id="model-board-clock-minutes" class="ui-input" type="number" min="1" max="60" step="1" value="5"></label>'
            + f'<button type="button" class="ui-button" id="model-board-clock-start" data-board-control>{e("board_clock_start")}</button>'+f'<span>{e("board_light")} <output aria-live="off" id="model-board-white-time">—</output></span>'
            +f'<span>{e("board_dark")} <output aria-live="off" id="model-board-black-time">—</output></span></div>'
            +'<p id="model-board-clock-status" role="status" aria-live="polite"></p>'
            '<div class="board-controls">'+f'<label>{e("board_from")} <select id="model-board-from" class="ui-input" data-board-control></select></label>'
            +f'<label>{e("board_to")} <select id="model-board-to" class="ui-input" data-board-control></select></label>'
            +button('move')+button('swap')+button('replace')+'</div><p id="model-board-status" role="status" aria-live="polite"></p>'
            +'</section>')
    rig_panel = rig_panel_html(words, rig_samples)
    body = (f'<details class="ui-panel" id="model-board"><summary><h2 id="model-board-title">{e("board_group_title")}</h2></summary>'
            + tabs_html([(words["board_title"], board_panel), (words["card_title"], card_panel), (words["rig_title"], rig_panel)], id="model-board-games")
            + f'<script type="application/json" data-board-config>{cfg}</script></details>')
    return body, module_script(SCRIPT), rich.room_files({**rooms, RIG_ROOM: {"pythdragoras_joint_kinematics_3d.py": rig_provider_source()}})
