"""The Portfolio's one published world. Individual specs and standalone exports stay in world.py."""
import json
import re
from html import escape

from pswlib.shared import emoji_key

# One declaration per map spec. Public routes remain independent of internal map IDs.
# (spec, expose each floor as an area, ((route, label), ...)).
SPACE_GROUPS = (
    ('overworld', False, (('world', '🌍 村'),)),
    ('school', False, (('school', '🏫 Quiz School'),)),
    ('nagoya', False, (('nagoya', '🏯 世界の尾張'),)),
    ('cities', True, (
        ('tokyo', '🗼 パラレル東京'),
        ('osaka', '🏮 せやかて大阪'),
        ('london', '🎡 Reverse London'),
        ('paris', '🥖 Fake Paris'),
    )),
)


def _space_index(groups):
    """Build the route index; reject duplicates before a dict can hide them."""
    specs, marks, names, spaces = set(), set(), set(), {}
    if not groups:
        raise ValueError("world catalog must not be empty")
    for spec, by_floor, areas in groups:
        if spec in specs:
            raise ValueError(f"duplicate world spec: {spec}")
        if not spec or type(by_floor) is not bool or not areas or (not by_floor and len(areas) != 1):
            raise ValueError(f"invalid world group: {spec}")
        specs.add(spec)
        for route, label in areas:
            mark, _, words = label.partition(' ')
            mark, name = emoji_key(mark), ' '.join(words.split()).casefold()
            if not route or route in spaces:
                raise ValueError(f"missing or duplicate world route: {route}")
            if not mark or mark in marks:
                raise ValueError(f"missing or duplicate world emoji: {label}")
            if not name or name in names:
                raise ValueError(f"missing or duplicate world name: {label}")
            marks.add(mark)
            names.add(name)
            spaces[route] = (spec, label)
    return spaces


SPACES = _space_index(SPACE_GROUPS)

TOKYO_TEAM_WISDOM = (8, 10, 14)
TOKYO_REPORT_EXP = 5


def places(world) -> list[dict]:
    """🛗 🚪 The one list of the world's places, from ``SPACES`` and the floors of their specs (nothing is named twice): each area
    as ``{'route', 'label', 'spec', 'floors'}``, ``floors`` its spec's floors as ``{'id', 'label', 'href'}`` (📷 before a floor that
    shows the camera behind it; ``href``, the #name that opens it from outside: its first spot's, when it has one). Groups marked
    by_floor expose exactly their spec's floor IDs as areas, with no nested floors. 🛗 lists them all (``lift_options``), the
    🪐 card's recorded sample includes the areas and the 📷 floors (front_page.py); 🚪 lists only the parent tool.
    Validate each distinct spec once per call; retain only its floor summaries, not the full spec."""
    tree = []
    for spec, by_floor, areas in SPACE_GROUPS:
        data = world.world_validate(world.example_data(spec))
        if data['id'] != spec:
            raise ValueError(f"world spec ID mismatch: {spec}")
        if by_floor and {route for route, _ in areas} != {floor['id'] for floor in data['floors']}:
            raise ValueError(f"world floor routes do not cover spec: {spec}")
        floors = [] if by_floor else [
            {'id': floor['id'], 'label': ('📷 ' if floor.get('real') else '') + floor['label'],
             'href': f'{data["id"]}-spot-{floor["spots"][0]["id"]}' if floor.get('spots') else None, 'real': bool(floor.get('real'))}
            for floor in data['floors']]
        tree.extend({'route': route, 'label': label, 'spec': spec, 'floors': floors.copy()}
                    for route, label in areas)
    return tree


def lift_options(tree: list[dict], spec: str) -> str:
    """🛗 The one pull-down every area carries: each area, then its floors (``🌍 村 › 🌲 森``). In the section of ``spec`` its own
    floors keep the map engine's values (a floor's id: the engine moves there); another area's are ``#route`` or ``#route:floor``,
    which the shell follows (JS: the area's section opens, then its floor)."""
    rows = []
    for place in tree:
        own, area = place['spec'] == spec, escape(place['label'])
        if not place['floors']:                                            # an area that is one floor of a shared spec (a city)
            rows.append((place['route'] if own else '#' + place['route'], area))
        rows += [(floor['id'] if own else f'#{place["route"]}:{floor["id"]}', f'{area} › {escape(floor["label"])}') for floor in place['floors']]
    return ''.join(f'<option value="{value}">{label}</option>' for value, label in rows)


CSS = """
[data-world-shell]:not([data-world-route="osaka"]) [data-city-item="osaka"],
[data-world-shell]:not([data-world-route="paris"]) [data-city-item="paris"],
[data-world-shell]:not([data-world-route="london"]) [data-city-item="london"],
[data-world-space][hidden],[data-world-shell] [data-menu="favorites"],
[data-world-route]:not([data-world-route="tokyo"]) #tokyo-survey{display:none!important}
#tokyo-survey label{display:inline-grid;gap:.25rem;margin:.35rem}
#tokyo-survey select,#tokyo-survey button{min-height:44px}
[data-world-shell]>header{position:sticky;top:0;z-index:10;background:var(--ui-bg)}
[data-world-space]{position:relative;isolation:isolate;scroll-margin-top:5rem}
.world-switcher .ui-world-tools{flex-wrap:wrap;gap:.35rem}
.world-switcher details{position:relative}
.world-switcher summary{cursor:pointer;padding:.45rem;min-height:44px;display:grid;align-items:center}
.world-switcher details[open]>div{position:absolute;top:100%;left:0;z-index:30;min-width:min(10rem, 76vw);max-height:65vh;max-width:min(85vw,22rem);width:max-content;overflow:auto;background:var(--ui-bg);color:var(--ui-fg);border:1px solid var(--ui-border);border-radius:var(--ui-radius);padding:.35rem;box-shadow:0 6px 20px #0005}
.world-switcher details[data-world-guide]{position:static}
.world-switcher details[data-world-guide][open]>div{left:0;right:0;width:auto;max-width:34rem;padding:1rem}
.world-switcher{position:relative;z-index:5}
@media(max-width:600px){.world-switcher details{position:static}}
.dragon-care{display:none}
.dragon-scroll-dialog .dragon-care,#cities-map:has(.ui-spot[data-flip="🐉"][data-show="flip"]) .dragon-care{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap}
.dragon-care button,.dragon-care input,.dragon-care select{min-height:44px}
.dragon-care .object-part-colors{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.dragon-care .object-part-colors label{display:flex;align-items:center;gap:8px}
.dragon-portrait{display:block;width:80px;image-rendering:pixelated}
#cities-map .ui-spot[data-flip="🐉"][data-show="flip"]{font-size:0;background-color:var(--dragon-fill,var(--ui-panel))}
#cities-map .ui-spot[data-flip="🐉"][data-show="flip"]::before{content:"";display:inline-block;width:32px;height:24px;background:var(--dragon-sprite) center/contain no-repeat;image-rendering:pixelated}
#cities-map .ui-spot[data-reaction]::after{font-size:1rem}
.ui-spot[data-show="flip"][data-reaction]::after{content:attr(data-reaction)}
.world-switcher a{display:block;padding:.5rem;color:var(--ui-fg)}
.world-switcher .ui-world-tools>*{flex-shrink:0}
#world-relics-btn{display:flex;align-items:center;gap:.25rem;white-space:nowrap}
#world-relics-menu ol{list-style:none;padding:0;margin:0}
#world-relics-menu li{padding:.3rem .5rem}
#world-relics-menu li a{padding:0}
#world-relics-menu small{display:block}
[data-world-shell] .ui-board,.ui-chrome>.ui-board[data-world-away],[data-world-shell] .ui-world-lang{display:none!important}
"""

JS = r"""
const shell=document.querySelector('[data-world-shell]');
const panels=[...shell.querySelectorAll('[data-world-space]')];
const spaces=JSON.parse(shell.dataset.worldSpaces);   // [[route, scene, label]]: SPACES, the one list (🛗 moves between them)
const menu=shell.querySelector('#world-switcher');
const cities=shell.querySelector('#cities-map');
const cityFloors=spaces.filter(([,scene])=>scene==='cities').map(([name])=>name);
const linked=new Map(spaces.map(([name,scene,label])=>[name,{scene,label}]));
const base=JSON.parse(shell.dataset.playerBase);
const player={exp:0,hp:base.hp,mp:base.mp,stamina:base.stamina,schoolSolved:new Set(),surveyed:new Set()};
const controllers=new Map();
const output=shell.querySelector('[data-player-stats]');
const lessons=[...new Set([...shell.querySelectorAll('[data-school-answer]')].map(answer=>answer.dataset.schoolAnswer))];
const growth=()=>globalThis.webUiWorld?.rpgLevelForExp?.(player.exp)??{level:1,bonus_hp:0,bonus_mp:0,bonus_atk:0,bonus_def:0};
const wisdom=()=>base.wisdom+(growth().bonus_wisdom??0);
const survey=shell.querySelector('#tokyo-survey');
const squads=[...survey.querySelectorAll('select')];
const stations=[...squads[0].options].map(option=>option.value).filter(Boolean);
const report=survey.querySelector('ul');
function syncSurvey(){
 const assigned=new Set();
 for(const squad of squads){
  squad.disabled=wisdom()<Number(squad.dataset.minWisdom);
  if(squad.disabled||player.surveyed.has(squad.value)||assigned.has(squad.value))squad.value='';
  if(squad.value)assigned.add(squad.value);
 }
 for(const squad of squads)for(const option of squad.options){
  option.disabled=player.surveyed.has(option.value)||(assigned.has(option.value)&&option.value!==squad.value);
 }
 survey.querySelector('button').disabled=!assigned.size;
 survey.querySelector('output').textContent=`調査済み ${player.surveyed.size}/${stations.length}`;
}
function showReports(){
 report.replaceChildren();
 for(const id of player.surveyed){
  const sheet=shell.querySelector('#cities-spot-'+CSS.escape(id));
  const link=document.createElement('a');
  link.href='#'+sheet.id;link.textContent=sheet.querySelector('h3').textContent;
  const row=document.createElement('li');row.append(link,'　'+sheet.querySelector('p').textContent);
  report.append(row);
 }
}
survey.addEventListener('change',syncSurvey);
survey.querySelector('button').addEventListener('click',()=>{
 syncSurvey();
 const targets=squads.filter(squad=>!squad.disabled&&squad.value).map(squad=>squad.value);
 for(const id of targets)player.surveyed.add(id);
 player.exp+=targets.length*Number(survey.dataset.reward);
 showReports();showPlayer();
});
function showPlayer(){
 if(shell.dataset.worldRoute==="tokyo")syncSurvey();
 const g=growth();
 output.textContent=`経験値 ${player.exp}　HP ${player.hp}　MP ${player.mp}　基礎攻撃 ${base.atk+g.bonus_atk}　基礎防御 ${base.def+g.bonus_def}　スタミナ ${player.stamina}　かしこさ ${wisdom()}`;
 shell.dispatchEvent(new Event('world-player'));   // 🧙 each world keeps its adventure with this hero (ui-world-rpg:)
}
shell.player={
 growth,wisdom,lessons,stations,
 bind(state,route,refresh){
  controllers.set(state,{route,refresh});
  for(const key of Object.keys(player))Object.defineProperty(state,key,{
   get:()=>player[key],set(value){if(player[key]!==value){player[key]=value;if(key==="surveyed")showReports();showPlayer()}}
  });
 },
 active(state){return controllers.get(state)?.route===shell.dataset.worldRoute},
 spend(){if(player.stamina<1)return false;player.stamina--;showPlayer();return true},
 rest(){player.stamina=Math.max(player.stamina,base.stamina);showPlayer()}
};
// 🧭 the area a #name is in (an area itself, a spot of a world, a point of a city) and, for a city, its point
function where(hash){
 const inside=(hash&&shell.querySelector('#'+CSS.escape(hash)))?.closest('[data-world-space]')?.dataset.worldSpace;   // ♻️ the shell's own nodes: in the page or held out of it while another view shows
 const cityPoint=inside==='cities'?cities.querySelector('.ui-floor a[href="#'+CSS.escape(hash)+'"]'):null;
 const floor=cityPoint?.closest('.ui-floor')?.dataset.floor;
 return {name:linked.has(hash)?hash:inside==='cities'?(floor||'tokyo'):spaces.find(([,scene])=>scene===inside)?.[0]||'world',cityPoint};
}
function route(){
 const {name,cityPoint}=where(location.hash.slice(1));
 const entry=linked.get(name),scene=entry.scene;
 shell.dataset.worldRoute=name;
 for(const panel of panels)panel.hidden=panel.dataset.worldSpace!==scene;
 if(scene==='cities'&&!cityPoint){
   const select=cities.querySelector('.ui-world-goto');
   const radio=cities.querySelector('#cities-floor-'+CSS.escape(name));
   if(radio&&!radio.checked){radio.checked=true;select.value=name;radio.dispatchEvent(new Event('change',{bubbles:true}));}
 }
 shell.querySelector('#world-space-name').textContent=entry.label;
 for(const controller of controllers.values())if(controller.route===name)controller.refresh();
 showPlayer();
}
// 🛗 another area (#route) or a floor of it (#route:floor): its section opens, then its floor (the radio every world moves by)
shell.addEventListener('change',e=>{
 const lift=e.target,pull=lift.matches?.('.ui-world-goto');
 const to=!pull?null:lift.value[0]==='#'?lift.value.slice(1):cities.contains(lift)&&cityFloors.includes(lift.value)?lift.value:null;   // a city is an area: its row moves the route too
 if(to===null)return;
 e.stopImmediatePropagation();
 const [name,floor]=to.split(':');
 if(shell.dataset.worldRoute!==name){location.hash='#'+name;route();}   // the hash: 🚪 (the screen's) follows it too
 const radio=floor&&panels.find(panel=>!panel.hidden)?.querySelector('input[type=radio][name$="-floor"][value="'+CSS.escape(floor)+'"]');
 if(radio&&!radio.checked){radio.checked=true;radio.dispatchEvent(new Event('change',{bubbles:true}));}
},true);
// World saves own the stars. The header displays them and reports explicit removals by pathname and fragment.
const told=new Map(),head=document.querySelector('[data-ui-chrome]'),worldFavs='.ui-world-favs a';
const favoriteKey=a=>a.pathname.replace(/index\.html$/,'')+a.hash;
const star=(href,label,on)=>document.dispatchEvent(new CustomEvent('ui-chrome-fav',{detail:{href,label,on,managed:true}}));
const words=a=>[...a.childNodes].filter(n=>!n.classList?.contains('ui-world-arrow')).map(n=>n.textContent).join('').trim().replace(/🛗$/,'').trim();
function tellStars(replay=false){
 const now=new Map();
 for(const a of shell.querySelectorAll(worldFavs)){
  const href=favoriteKey(a);
  if(!now.has(href))now.set(href,linked.get(where(a.hash.slice(1)).name).label+' › '+words(a));
 }
 for(const[href,label]of now)if(replay||told.get(href)!==label)star(href,label,true);
 for(const href of told.keys())if(!now.has(href))star(href,'',false);
 told.clear();for(const[href,label]of now)told.set(href,label);
}
const observe=new MutationObserver(()=>tellStars());
for(const list of shell.querySelectorAll('.ui-world-favs'))observe.observe(list,{childList:true,characterData:true,subtree:true});
document.addEventListener('ui-chrome-ready',e=>{if(e.detail?.id===head?.id)tellStars(true)});
document.addEventListener('ui-lang',()=>queueMicrotask(()=>tellStars()));
document.addEventListener('ui-chrome-fav-remove',e=>{
 const detail=e.detail;
 if(!head||detail?.id!==head.id||typeof detail.href!=='string')return;
 let url;try{url=new URL(detail.href,location.href)}catch{return}
 if(url.origin!==location.origin)return;
 const href=favoriteKey(url);
 for(const a of shell.querySelectorAll(worldFavs))if(favoriteKey(a)===href)a.parentElement.querySelector('.ui-world-star')?.click();
});
for(const panel of menu.querySelectorAll('details')){
 panel.addEventListener('toggle',()=>{if(panel.open)for(const other of menu.querySelectorAll('details[open]'))if(other!==panel)other.open=false;});
 panel.addEventListener('click',e=>{if(e.target.closest('a'))panel.open=false;});
}
cities.addEventListener('change',e=>{
 const control=e.target;
 if(!cityFloors.includes(shell.dataset.worldRoute)||!(control.matches('.ui-world-goto')||control.name==='cities-floor')||!cityFloors.includes(control.value))return;
 if(shell.dataset.worldRoute!==control.value){history.pushState(null,'','#'+control.value);route();}
});
const pill=shell.querySelector('#world-relics-count');
const relics=[...shell.querySelectorAll('#world-relics-list li')].map(row=>{
 const link=row.querySelector('a');
 const spot=shell.querySelector(`.ui-floor a[href="${CSS.escape(link.hash)}"]`);
 return {status:row.querySelector('[data-relic-status]'),spot,flag:row.dataset.relicState};
});
function syncRelics(){
 let collected=0;
 for(const {status,spot,flag} of relics){
  const earned=spot?.hasAttribute(flag);
  status.textContent=earned?'✅ 取得済み':'未取得';
  if(earned)collected++;
 }
 const count=`${collected}/${relics.length}`;
 if(pill.textContent!==count)pill.textContent=count;
}
const relicObserver=new MutationObserver(syncRelics);
for(const {spot,flag} of relics)if(spot)relicObserver.observe(spot,{attributeFilter:[flag]});
addEventListener('hashchange',route);
shell.addEventListener('world-location',route);
route();tellStars();syncRelics();
"""

# The header leads; it runs after the world's engine (world.js binds every board and 🌐 as it loads).
# 📟 One board: while the world shows, the open space's own title, clock, "in N min" and gauge stand in
# the common header's board's place; that board steps aside and comes back when another tool or space opens.
# 🌐 One 🌐, the header's: every world follows it (ui-lang), now and on each change; their own 🌐 is hidden here (CSS).
HEADER_JS = r"""
const shell=document.querySelector('[data-world-shell]'),head=document.querySelector('[data-ui-chrome]'),own=head?.querySelector(':scope>.ui-board');
const boards=[...shell.querySelectorAll('[data-world-space]')].map(p=>p.querySelector('.ui-board')).filter(Boolean).map(b=>[b,b.parentNode,b.nextSibling]);
function oneBoard(){
 const open=shell.isConnected&&!shell.closest('[hidden]')&&boards.find(([,home])=>!home.closest('[data-world-space]').hidden);
 for(const spot of boards){const[b,home,next]=spot;if(spot===open){if(b.parentNode!==head)own.after(b)}else if(b.parentNode!==home)home.insertBefore(b,next)}
 own.toggleAttribute('data-world-away',!!open);
}
if(own){addEventListener('hashchange',oneBoard);shell.addEventListener('world-location',oneBoard);document.addEventListener('ui-chrome-view',oneBoard);oneBoard()}
const tongue=head?.querySelector('[data-lang]'),follow=lang=>{for(const s of shell.querySelectorAll('[data-world-space] [data-lang]'))   // set as a person would
 if(lang&&s.value!==lang&&[...s.options].some(o=>o.value===lang)){s.value=lang;s.dispatchEvent(new Event('change',{bubbles:true}))}};
if(tongue){document.addEventListener('ui-lang',e=>follow(e.detail?.lang));follow(tongue.value)}
"""


EXPLORATION_SCROLL_SOURCE = "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/904cff96506cb6b8d8e2afeaeb171d0da63f41eb/scripts/world.py#L2280-L2287"


def exploration_scroll_guide(world):
    effects = world.exploration_scroll_text()
    label = escape(world.EXPLORATION_SCROLL["label"])
    return (
        '<article aria-labelledby="exploration-guide-title">'
        f'<h2 id="exploration-guide-title">{label}をいつ使う？</h2>'
        '<h3>効果</h3>'
        f'<p>{escape(effects["reuse"])}</p>'
        f'<ul><li>{escape(effects["field"])}</li><li>{escape(effects["battle"])}</li></ul>'
        '<h3>戦闘での使いどころ</h3>'
        '<ul><li>巻物を持っていて薬草を補充したいとき、次が通常攻撃でHPに余裕があれば、薬草を探す手があります。</li>'
        '<li>次が強攻撃なら、まずぼうぎょを優先します。</li>'
        '<li>次の攻撃が分からなければ、敵の予告や「💡 ヒント」を確認します。</li></ul>'
        f'<p><a href="{EXPLORATION_SCROLL_SOURCE}">道具の定義（GitHub）</a>'
        '<a href="https://github.com/myon-bioinformatics/OnTautoLogy/pull/72">攻略判断の検証例（GitHub）</a></p></article>'
    )


def dialogue_graph(world):
    """Compile the GitHub-backed world facts into bounded paths using the pinned ONTO / OTL APIs."""
    from ontautology import reach
    from ontautology_shared._onto.ontology import violations

    source = "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/88954d2a64d4776a6291ddf6ef9796531c01c7ac/scripts/world.py"
    scrolls = "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/831cf43785329c799966775153147b82ddc28638/scripts/world.py"
    reusable = "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/2f27ccdf682ad02d717b894889f1dc225d894925/scripts/world.py"
    scroll = world.EXPLORATION_SCROLL
    scroll_text = world.exploration_scroll_text()
    field_target, battle_target = (scroll[mode]["target"] for mode in ("field", "battle"))
    nodes = {
        "昼ヶ丘": ("場所", ["ヒルガオカ"]), "サツマイモ": ("道具", ["さつまいも", "おいも", "いも", "🍠"]),
        "ドラゴン": ("住人", ["竜", "りゅう", "🐉"]), "木の看板": ("目印", ["看板", "nogard"]),
        "リバースロンドン": ("場所", ["ロンドン", "London"]), "癒しの水": ("道具", ["いやしの水", "マナのしずく"]),
        "火": ("地形", ["炎", "🔥"]), "パリ": ("場所", ["Paris"]), "MP": ("能力", ["魔力"]),
        "竜の巻物": ("道具", ["竜のまきもの"]), scroll["label"]: ("道具", ["探索のまきもの"]), "敵": ("相手", ["魔物"]),
        field_target: ("道具", ["未取得のアイテム"]), battle_target: ("道具", ["薬草"]),
        "設定": ("道具", ["⚙️", "歯車", "セーブ"]), "復活の呪文": ("形式", ["呪文", "じゅもん"]),
    }
    vocabulary = {"産物": (["場所"], "道具"), "好物": (["住人"], "道具"), "現れる": (["住人"], "目印"),
                  "所在地": (["目印", "地形"], "場所"), "消す": (["道具"], "地形"), "回復": (["道具"], "能力"),
                  "保存形式": (["道具"], "形式")}
    vocabulary.update({"発見対象": (["道具"], "道具"), "呼べる": (["道具"], "住人"), "攻撃対象": (["道具"], "相手")})
    facts = [
        ("竜の巻物", "呼べる", "ドラゴン", "ロンドンで初めてドラゴンをなでると竜の巻物を受け取る。旅先でも同じドラゴンを呼べる。", scrolls + "#L2571", scrolls + "#L2604"),
        (scroll["label"], "発見対象", field_target, scroll_text["field"] + scroll_text["reuse"], EXPLORATION_SCROLL_SOURCE),
        (scroll["label"], "発見対象", battle_target, scroll_text["battle"] + scroll_text["reuse"], EXPLORATION_SCROLL_SOURCE),
        ("竜の巻物", "攻撃対象", "敵", "戦闘中はドラゴンが敵1体を攻撃する。巻物は何度でも使える。", reusable + "#L2925"),
        ("昼ヶ丘", "産物", "サツマイモ", "昼ヶ丘でサツマイモが育つ。", source + "#L3322"),
        ("ドラゴン", "好物", "サツマイモ", world.example_data("overworld")["rpg"]["npcs"]["meadow-npc-smith"]["topic"]["answer"], source + "#L3302"),
        ("ドラゴン", "現れる", "木の看板", "木の看板の陰にドラゴンがいるらしい。", source + "#L2580"),
        ("木の看板", "所在地", "リバースロンドン", "ロンドンには nogard と書かれた木の看板がある。", source + "#L3259"),
        ("癒しの水", "消す", "火", "癒しの水は正面の火を一つ消す。", source + "#L2540"),
        ("火", "所在地", "パリ", "パリでは村で拾った水を火に使える。", source + "#L2540"),
        ("癒しの水", "回復", "MP", "人に使うとMPを10回復する。", source + "#L3482"),
        ("設定", "保存形式", "復活の呪文", "冒険はこのブラウザに残る。⚙️ の 📜 復活の呪文がサイトの設定ごと写し、別のブラウザで 🔮 すると戻る。",
         "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/7281ec3ceae27c079ebb955291759074fed9997e/scripts/project_pages.py#L246",
         "https://github.com/myon-bioinformatics/PySaiyanWeBoo/blob/ad51b03abfd44420babfee87e83bf33178278269/pysaiyanweboo.py#L20476"),
    ]
    edges = [{"source": a, "relation": r, "target": b} for a, r, b, *_ in facts]
    findings = violations({"nodes": [{"id": n, "type": t} for n, (t, _) in nodes.items()], "edges": edges}, vocabulary)
    if findings:
        raise ValueError(f"invalid world dialogue graph: {findings}")
    walks = [dict(source=start, kind=r, target=end, fact=i) for i, (a, r, b, *_) in enumerate(facts)
             for start, end in ((a, b), (b, a))]
    paths = {}
    for start in nodes:
        steps = {}
        for row in reach(walks, [start])["rows"]:
            if row["depth"] <= 2:
                chain = row["via"]
                steps[row["node"]] = [*steps.get(chain[-2], []), row["edge"]["fact"]]
        paths[start] = list(steps.values())
    records = [{"edge": f"{a} → {r} → {b}", "text": msg, "urls": urls} for a, r, b, msg, *urls in facts]
    contexts = {
        field_target: ("field", "移動", "探索中", "非戦闘"),
        battle_target: ("battle", "戦闘", "バトル"),
    }
    for index, (subject, _, target, *_) in enumerate(facts):
        if subject == scroll["label"]:
            mode, *aliases = contexts[target]
            records[index].update(mode=mode, context=[scroll[mode]["context"], *aliases])
    return {"terms": {name: [name, *aliases] for name, (_, aliases) in nodes.items()}, "facts": records, "paths": paths}


def relic_menu(world, specs):
    relics = [relic for spec in specs for relic in world.relic_catalogue(world.world_validate(spec))]
    rows = []
    for relic in relics:
        flag = "data-rpg-bonded" if relic["kind"] == "dragon" else "data-rpg-opened"
        rows.append(f'<li data-relic-state="{flag}"><a href="#{relic["fragment"]}">'
                    f'{escape(relic["emoji"])} {escape(relic["label"])}</a>'
                    f'<small><span data-relic-status>未取得</span> · {escape(relic["condition"])}</small></li>')
    return ('<details id="world-relics-menu"><summary id="world-relics-btn">🐉 竜と秘宝 '
            f'<span id="world-relics-count" aria-live="polite">0/{len(relics)}</span></summary>'
            f'<div id="world-relics-list"><ol>{"".join(rows)}</ol></div></details>')


def tokyo_survey(points):
    options = '<option value="">未配属</option>' + ''.join(
        f'<option value="{escape(p["id"], quote=True)}">{escape(p["label"])}</option>' for p in points)
    teams = ''.join(f'<label>第{i}班（かしこさ{minimum}）<select class="ui-input" data-min-wisdom="{minimum}">{options}</select></label>'
                    for i, minimum in enumerate(TOKYO_TEAM_WISDOM, 1))
    return (f'<details id="tokyo-survey" data-reward="{TOKYO_REPORT_EXP}"><summary>東京の調査隊</summary>'
            f'<p>各班の調査先を選んで派遣。初調査は1地点につき経験値+{TOKYO_REPORT_EXP}。</p>'
            f'{teams}<button type="button" class="ui-button" disabled>派遣して報告を受け取る</button> <output></output><ul></ul></details>')


def own_words(ui, body: str) -> str:
    """🛖 🕹️ The world's own say so: on the screen the header has its 🏠 and ⚙️ (the tools, the whole site), so a world's 🛖 and 🕹️ read "this
    world's" in every language 🌐 offers (words of its own, ``data-labels``, instead of the shared catalogue's "home" and "settings")."""
    from pswlib import chrome as psw_chrome
    said = {'home': ('このワールドのホーム', "This world's home", 'Accueil de ce monde', 'Inicio de este mundo', 'Início deste mundo', 'بداية هذا العالم',
                     '本世界的首页', 'Начало этого мира', 'Beranda dunia ini', 'Start dieser Welt', 'Mwanzo wa ulimwengu huu'),
            'settings': ('このワールドの設定', "This world's settings", 'Réglages de ce monde', 'Ajustes de este mundo', 'Configurações deste mundo',
                         'إعدادات هذا العالم', '本世界的设置', 'Настройки этого мира', 'Pengaturan dunia ini', 'Einstellungen dieser Welt',
                         'Mipangilio ya ulimwengu huu')}
    for key, start in (('home', r'<a class="ui-world-home"[^>]*\sdata-home\s'), ('settings', r'<details class="ui-world-menu" data-menu="settings"[^>]*><summary\s')):
        words = dict(zip((code for code, _ in psw_chrome.CHROME_LANGS), said[key]))
        labels = escape(json.dumps(words, ensure_ascii=False, separators=(",", ":")), quote=True)
        own = f'aria-label="{escape(words["ja"], quote=True)}" title="{escape(words["ja"], quote=True)}" data-labels="{labels}"'
        body = re.sub(f'({start})aria-label="[^"]*" title="[^"]*" data-t="{key}"', lambda m: m[1] + own, body, count=1)
    return body


def document(ui, world, maps, css_href, js_href, dialogue="", *, dragon_png, dragon_grid, site_words=None):
    from pswlib import shared as _psw_shared
    from pswlib import sources as psw_sources
    from pswlib import theme as psw_theme
    from pswlib import chrome as psw_chrome, page as psw_page
    from scripts.cli_support import rich_markdown as rich   # 📝 the site's rich Markdown, one per process (#622)
    manuscript = rich.read("docs/site.md#worlds")
    layout = rich.app_layout(manuscript, "worlds", "workspace")
    design = rich.app_design(ui, manuscript, "worlds", layout["workspace"], movable=(),
                                variables=("--ui-world-design-gap",))
    specs = {name: world.example_data(name) for name, _, _ in SPACE_GROUPS}
    sections, tree = [], places(world)
    for spec, _, areas in SPACE_GROUPS:
        data = specs[spec]
        route, *aliases = [key for key, _ in areas]
        body = own_words(ui, world.world_html(data, embedded=True))
        if spec == 'cities':
            points = maps.tokyo_points(data)
            body = tokyo_survey(points) + maps.tokyo_links(ui, body, points)
        options = lift_options(tree, spec)
        body = re.sub(r'(<select class="ui-world-goto"[^>]*>).*?(</select>)', lambda m: m[1] + options + m[2], body, flags=re.S)
        body = ''.join(f'<span id="{alias}"></span>' for alias in aliases) + body
        sections.append(f'<section id="{route}" data-world-space="{spec}" aria-label="{escape(SPACES[route][1])}">{body}</section>')
    spaces = escape(json.dumps([[route, scene, label] for route, (scene, label) in SPACES.items()], ensure_ascii=False, separators=(",", ":")), quote=True)
    words = escape(json.dumps(site_words or {}, ensure_ascii=False, separators=(",", ":")), quote=True)   # 🌐 the site's names: they join the catalogue
    header = (f'<header class="ui-world-head" data-words="{words}"><div id="world-switcher" class="world-switcher"><nav class="ui-world-tools" aria-label="ワールド">'
              '<strong id="world-space-name">🌍 ワールド</strong>'
              + f'<details><summary{psw_theme.design_label_attrs("🧑 主人公")}>🧑 主人公</summary><div data-player-stats></div></details>'
              + relic_menu(world, specs.values()) +
              f'<details data-world-guide><summary{psw_theme.design_label_attrs("📖 攻略ガイド")}>📖 攻略ガイド</summary><div>{exploration_scroll_guide(world)}</div></details>'
              '</nav></div></header>')
    knowledge = _psw_shared.script_json(dialogue_graph(world), separators=(",", ":"))
    dialogue += f"\nconst worldKnowledge={knowledge};\n"
    sprite = (f'<template id="dragon-art"><img decoding="async" loading="lazy" class="dragon-portrait" alt="" src="{escape(dragon_png, quote=True)}">'
              f'<a download="london-dragon.json" href="{escape(dragon_grid, quote=True)}" data-chrome-io="🐉 原画 JSON">原画JSONを保存</a>'
              + world.dragon_part_controls() + '</template>')   # 🎨 the parts the art names, on PySaiyanWeBoo's picker
    base = escape(json.dumps(world.PLAYER_BASE), quote=True)
    scene = (f'<div data-world-shell data-ui-design-region="world" data-ui-design-live data-world-spaces="{spaces}" data-player-base="{base}">'
             + sprite + header + ''.join(sections) + '</div>')
    workspace = '<div data-ui-design-workspace>' + rich.region_html(layout["workspace"], {"world": scene}) + '</div>'
    body = (f'<main id="world-design-panel"{design["root"]}>' + design["chooser"] + workspace + '</main>'
            + psw_chrome.chrome_rows_script({"settings": design["settings"]})
            + _psw_shared.module_script(rich.document_design_js(design, "world-design-panel"))
            + _psw_shared.module_script(JS) + f'<script type="module" src="{js_href}"></script>'
            + _psw_shared.module_script(f'import "{js_href}";\n' + dialogue + world.world_game_modules(specs.values(), "./vendor/pswb/js/records.js")) + _psw_shared.module_script(HEADER_JS))
    css = ''.join(world.world_css(data, base=False) for data in specs.values()) + f'@layer components{{{CSS}}}'
    css += '''
[data-ui-design-scope=worlds][data-ui-design=reading] .world-switcher .ui-world-tools{gap:var(--ui-world-design-gap)}
[data-ui-design-scope=worlds][data-ui-design=reading] .world-switcher details[open]>div{line-height:1.7;padding:var(--ui-world-design-gap)}
''' + design["css"]
    page = psw_page.render_document(title='🌍 ワールド', theme='modern', trusted_html=body, css=psw_sources.bundled_css())
    return page.replace('</head>', f'<link rel="stylesheet" href="{css_href}"><style>{css}</style></head>', 1)
