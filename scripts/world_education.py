"""Opt-in learning behavior for the shared World map, independent of a school's data.

The map owns movement, sheets, routing and the bag. This module owns dialogue,
quiz gates and durable first-completion rewards; it does not add another player.
"""
from html import escape
import hashlib

from pswlib.parts import badge
from pswlib.shared import script_json
from pswlib.sources import js_source
from pswlib.controls import status_html
from pswlib.study_media import study_css, study_html


DEFAULT_RANKS = ["🌱 見学中", "🌱 探検スタート", "🎒 学園探検家", "🔬 バイオ＆データ研究員",
                 "📚 知識グラフ案内人", "🎓 学習マスター"]


def education_nodes(world):
    floors = world.get("education", {}).get("floors", [])
    return {f'{world["id"]}-spot-{node["id"]}': {**node, "floor": floor["id"], "actor": actor}
            for floor in world["floors"] if floor["id"] in floors
            for actor, nodes in ((False, floor["spots"]), (True, floor["actors"])) for node in nodes
            if any(key in node for key in ("talk", "quiz", "item"))}


def education_sheet(wid, node):
    """A link and an accessible quiz, including the same question without JavaScript."""
    parts = []
    item = node.get("item", {})
    if item:
        parts.append('<p class="ui-study-notice" role="status"></p>')
    if item.get("kind") == "drop":
        parts.append(badge("✨ おとしもの"))
    if item.get("kind") == "chest":
        parts.append(badge("🔐 鍵付き宝箱" if item.get("need") else "🎁 宝箱"))
    if quiz := node.get("quiz"):
        fragment = f'{wid}-spot-{node["id"]}'
        # PSWB grades the attempt; World owns durable mastery, rewards and the bag.
        study_id = "world-" + hashlib.sha256(fragment.encode("utf-8")).hexdigest()[:24]
        spec = {"id": study_id, "title": "🧩 クイズ", "questions": [
            {key: quiz[key] for key in ("question", "choices", "answer", "explain", "hint") if key in quiz}
        ]}
        parts.append(f'<div class="ui-world-quiz" data-world-quiz-id="{escape(fragment, quote=True)}">'
                     + study_html(spec) + '<p class="ui-world-quiz-mastery" role="status"></p></div>')
    if link := node.get("link"):
        parts.append(f'<p class="ui-study-link"><a href="{escape(link["href"], quote=True)}">{escape(link["label"])}</a></p>')
    if talk := node.get("talk"):
        lines = "".join(f'<p>{escape(line)}</p>' for line in talk["lines"])
        speaker = escape(talk.get("speaker", node["label"]))
        parts.append(f'<details class="ui-talk-static"><summary>💬 <span class="ui-talk-static-who">{speaker}</span></summary>{lines}</details>')
        fragment = f'{wid}-spot-{node["id"]}'
        parts.append(f'<button type="button" data-study-talk="{escape(fragment, quote=True)}" hidden>💬 話を聞く</button>')
    return "".join(parts)


def education_progress(world):
    rows = []
    for fragment, node in education_nodes(world).items():
        if node["actor"] or not (node.get("item") or node.get("quiz")):
            continue
        for kind in ("item", "quiz"):
            if not node.get(kind):
                continue
            label = node[kind].get("label", node["label"]) if kind == "item" else node["quiz"]["question"]
            mark = escape(fragment, quote=True)
            floor, x, y = (escape(str(node[field]), quote=True) for field in ("floor", "x", "y"))
            rows.append(f'<li><a href="#{mark}" data-floor="{floor}" data-x="{x}" data-y="{y}" '
                        f'data-study-id="{mark}" data-study-kind="{kind}"><span class="ui-world-arrow" aria-hidden="true">🛗</span>'
                        f'<span data-study-done>⬜</span> {escape(label)}</a></li>')
    return (f'<div class="ui-world-progress"><h3>{escape(world["education"]["title"])}</h3>'
            '<p class="ui-world-rank"></p><p class="ui-world-xp"></p><p class="ui-world-stats"></p>'
            '<p>達成したクイズと初回取得の経験値を、このブラウザーに記録します。</p>'
            '<ul class="ui-world-rows ui-world-quests">' + "".join(rows) + '</ul></div>')


def education_tail(world):
    if not world.get("education"):
        return ""
    data = {**world["education"], "nodes": education_nodes(world)}
    encoded = script_json(data, separators=(",", ":"))
    return (f'<script type="application/json" class="ui-education-data">{encoded}</script>'
            '<div class="ui-talk" hidden role="region" aria-label="会話" data-t="talk" aria-live="polite">'
            '<strong class="ui-talk-speaker"></strong> <span class="ui-talk-page"></span>'
            '<p class="ui-talk-text"></p><div class="ui-talk-buttons">'
            '<button type="button" class="ui-talk-next" data-t="next">次へ</button>'
            '<button type="button" class="ui-talk-act" hidden></button>'
            '<button type="button" class="ui-talk-close" aria-label="会話を閉じる" data-t="close">✕</button></div></div>'
            f'<div class="ui-study-toast" hidden>{status_html(id=world["id"] + "-study-status")}</div>')


EDUCATION_CSS = r"""
.ui-world[data-education]{position:relative}
.ui-talk{position:absolute;inset:auto 8px 60px;z-index:8;max-width:42rem;margin-inline:auto;padding:10px 12px;border:2px solid var(--ui-accent);border-radius:var(--ui-radius);background:var(--ui-panel);color:var(--ui-fg);box-shadow:0 2px 12px #0004;max-height:min(42vh,260px);overflow:auto}
.ui-talk[hidden],.ui-study-toast[hidden]{display:none}
.ui-talk p{margin:.4rem 0;line-height:1.5}.ui-talk-page{float:right;font-size:.8rem}.ui-talk-buttons{display:flex;gap:.5rem;flex-wrap:wrap}
.ui-talk button,[data-study-talk]{min-height:44px;white-space:normal;text-align:start}
.ui-talk button{padding:.35rem .7rem}.ui-study-toast{position:absolute;inset:8px 56px auto 8px;z-index:7;pointer-events:none;padding:8px 12px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-panel);color:var(--ui-fg);font-size:.9rem;line-height:1.5}
.ui-world:has(.ui-sheet-item[data-open],.ui-world-menu[open]) .ui-study-toast{display:none}
.ui-world-progress{min-width:0}.ui-world-progress h3{margin:.3rem 0}.ui-world-rank{font-weight:bold}.ui-world-quests a[data-done]{opacity:.8}
.ui-world-quiz{min-width:0;padding:.25rem 0}.ui-world-quiz-mastery{margin:.35rem 0}
.ui-world-quiz[data-solved] .ui-world-quiz-mastery{border-inline-start:3px solid var(--ui-accent);padding-inline-start:.5rem}
.ui-spot[data-collected]{opacity:.45}.ui-spot[data-opened]{outline:2px solid var(--ui-accent)}
@media(max-height:450px){.ui-talk{bottom:48px;padding:6px;max-height:45vh}}
""" + study_css()


# Shared PSWB modules are included once per document, before the World behavior.
STUDY_JS = js_source("busy.js") + "\n" + js_source("study.js")


EDUCATION_JS = r"""
// Education consumes the map controller; it never owns a camera, movement timer or bag.
export function bindWorldEducation(el){
 if(el.education||!el.world)return el;
 const dataEl=el.querySelector('.ui-education-data');if(!dataEl)return el;
 const data=JSON.parse(dataEl.textContent),api=el.world,nodes=data.nodes,wid=el.id.replace(/-map$/,''),fragment=id=>wid+'-spot-'+id;
 const active=()=>data.floors.includes(api.floor()?.dataset.floor)&&!el.closest('[data-world-space]')?.hidden;
 const items=new Set(Object.keys(nodes).filter(id=>nodes[id].item)),quizzes=new Set(Object.keys(nodes).filter(id=>nodes[id].quiz));
 const lessonNodes=[...el.querySelectorAll('[data-school-answer]')],lessonIds=new Set(lessonNodes.map(n=>n.dataset.schoolAnswer));
 const valid=(value,allowed)=>new Set((Array.isArray(value)?value:[]).filter(id=>allowed.has(id)));
 const kept=api.load(),saved=kept.education?.version===1?kept.education:{};
 const claimed=valid(saved.claimed??kept.bag,items),done=valid(saved.done??kept.done,quizzes),lessons=valid(saved.lessons,lessonIds);
 const state={exp:0,schoolSolved:new Set()},shared=el.closest('[data-world-shell]')?.player;
 const xp=id=>Number(nodes[id].item?.xp||0),qxp=id=>Number(nodes[id].quiz?.xp??25);
 const points=()=>[...claimed].reduce((v,id)=>v+xp(id),0)+[...done].reduce((v,id)=>v+qxp(id),0);
 const maximum=[...items].reduce((v,id)=>v+xp(id),0)+[...quizzes].reduce((v,id)=>v+qxp(id),0);
 const persist=()=>api.save({education:{version:1,claimed:[...claimed],done:[...done],lessons:[...lessons]}});
 let credited=0;
 const credit=()=>{
  const restored=[...state.schoolSolved].filter(id=>lessonIds.has(id)&&!lessons.has(id));
  if(restored.length){for(const id of restored)lessons.add(id);credited+=restored.length;persist();}
  const total=points()+lessons.size,delta=total-credited;credited=total;
  if(delta)state.exp+=delta;
  const fresh=[...lessons].filter(id=>!state.schoolSolved.has(id));
  if(fresh.length)state.schoolSolved=new Set([...state.schoolSolved,...fresh]);};
 const talk=el.querySelector('.ui-talk'),toastBox=el.querySelector('.ui-study-toast');let talking=null,lastContact=null,lastScan=0,toastTimer;
 const toast=message=>{const line=toastBox?.querySelector('[data-ui-status-line]');if(!line)return;line.textContent=message;toastBox.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toastBox.hidden=true,4200)};
 el.querySelector('.ui-world-body')?.append(toastBox);
 const hideTalk=()=>{talk.hidden=true;talking=null};
 const nodeElement=id=>el.querySelector('.ui-spot[href="#'+CSS.escape(id)+'"],.ui-actor[href="#'+CSS.escape(id)+'"]');
 const gate=id=>{const node=nodes[id],item=node?.item;if(!item)return '';
  if(item.need&&!api.bag.has(fragment(item.need)))return '🔒 先に「'+(nodes[fragment(item.need)]?.item?.label||item.need)+'」を手に入れよう。';
  if(node.quiz&&!done.has(id))return '🧩 先にクイズに答えてみよう。';return '';};
 const showTalk=(id,override=null,action=null)=>{const node=nodes[id];if(!node||!active())return;
  const spec=node.talk||{},lines=override||(done.has(id)&&spec.after_quiz)||(spec.if_item&&api.bag.has(fragment(spec.if_item))&&spec.has_lines)||spec.lines||[node.body];
  talking={id,lines,index:0,action};talk.querySelector('.ui-talk-speaker').textContent=spec.speaker||node.label;paintTalk();};
 const paintTalk=()=>{if(!talking)return;const {lines,index,action}=talking;
  talk.querySelector('.ui-talk-text').textContent=lines[index];talk.querySelector('.ui-talk-page').textContent=(index+1)+'/'+lines.length;
  talk.querySelector('.ui-talk-next').hidden=index>=lines.length-1;const button=talk.querySelector('.ui-talk-act');
  button.hidden=!action||index<lines.length-1;if(action)button.textContent=action.label;talk.hidden=false;};
 const details=id=>({label:nodes[id].quiz&&!done.has(id)?'🧩 クイズに挑戦':'📖 くわしく',run:()=>{hideTalk();api.open(id)}});
 const contact=id=>{const node=nodes[id],item=node.item;
  if(item?.kind==='drop'&&!api.bag.has(id)){if(api.bag.take(id,true)){toast('✨ 「'+item.emoji+' '+item.label+'」を拾った。');showTalk(id,['「'+item.emoji+' '+item.label+'」を手に入れた。🎒 に入っているよ。'],details(id))}return;}
  if(item?.kind==='chest'){
   const reason=gate(id);
   if(reason){showTalk(id,null,reason.startsWith('🧩')?details(id):null);if(!node.talk)showTalk(id,[reason]);return;}
   if(api.bag.has(id)){showTalk(id,node.talk?null:['この宝箱はすでに開いているよ。'],details(id));return;}
   showTalk(id,null,{label:'🔓 宝箱を開ける',run:()=>{if(api.bag.take(id,true))hideTalk()}});return;
  }
  if(node.talk?.contact!==false&&node.talk)showTalk(id,null,details(id));
 };
 const quizBox=id=>el.querySelector('.ui-world-quiz[data-world-quiz-id="'+CSS.escape(id)+'"]');
 const paintQuiz=id=>{const box=quizBox(id);if(!box)return;
  const solved=done.has(id);box.toggleAttribute('data-solved',solved);
  box.querySelector('.ui-world-quiz-mastery').textContent=solved?'✅ 達成済み。再挑戦しても経験値は増えません。':'';};
 function render(){
  credit();syncScope();const value=points(),percent=maximum?Math.floor(value*100/maximum):0;
  const rank=percent>=100?5:percent>=75?4:percent>=50?3:percent>=25?2:value>0?1:0;
  const progress=el.querySelector('.ui-world-progress');
  if(progress){progress.querySelector('.ui-world-rank').textContent=data.ranks[rank];progress.querySelector('.ui-world-xp').textContent=value+' / '+maximum+' EXP ('+percent+'%)';
   const tally=kind=>{const ids=[...items].filter(id=>nodes[id].item.kind===kind);return ids.filter(id=>claimed.has(id)).length+'/'+ids.length;};
   progress.querySelector('.ui-world-stats').textContent='🎒 取得 '+claimed.size+'/'+items.size+' · ✨ おとしもの '+tally('drop')+' · 🎁 宝箱 '+tally('chest')+' · 🧩 クイズ '+done.size+'/'+quizzes.size;
   for(const a of progress.querySelectorAll('[data-study-id]')){const yes=(a.dataset.studyKind==='quiz'?done:claimed).has(a.dataset.studyId);a.toggleAttribute('data-done',yes);a.querySelector('[data-study-done]').textContent=yes?'✅':'⬜';}}
  for(const id of items){const node=nodeElement(id);if(node){node.toggleAttribute('data-collected',nodes[id].item.kind==='drop'&&api.bag.has(id));node.toggleAttribute('data-opened',nodes[id].item.kind==='chest'&&api.bag.has(id));}}
  for(const id of quizzes)paintQuiz(id);
  const school=el.querySelector('[data-school-progress]');if(school)school.textContent='正解 '+lessons.size+'/'+lessonIds.size;
 }
 shared?.bind(state,wid==='cities'?data.floors[0]:wid,()=>render());
 el.education={state,claimed,done,lessons,active};
 el.addEventListener('world-before-take',event=>{if(!event.detail.on||!items.has(event.detail.id))return;const reason=gate(event.detail.id),notice=document.getElementById(event.detail.id)?.querySelector('.ui-study-notice');if(notice)notice.textContent=reason;if(reason){event.preventDefault();toast(reason)}});
 el.addEventListener('world-bag-change',()=>{let changed=false;for(const id of items)if(api.bag.has(id)&&!claimed.has(id)){claimed.add(id);changed=true;}if(changed)persist();render();});
 // An attempt is not mastery; only a correct PSWB grade can enter World's ledger.
 el.addEventListener('ui-study-graded',event=>{
  if(!active())return;
  const set=event.target;if(!set.matches?.('[data-ui-study]'))return;
  const box=set.closest('.ui-world-quiz');if(!box||!el.contains(box))return;
  const id=box.dataset.worldQuizId,quiz=nodes[id]?.quiz,grade=event.detail;
  if(!quiz||!quizzes.has(id)||done.has(id)||!grade||grade.id!==set.id.slice('ui-study-'.length)||
     grade.correct!==1||grade.wrong!==0||grade.unanswered!==0||!Array.isArray(grade.answers)||grade.answers.length!==1)return;
  const answer=grade.answers[0];
  if(answer.index!==0||answer.choice!==quiz.answer||answer.state!=='correct')return;
  done.add(id);persist();
  if(nodes[id].item?.kind==='chest'&&!gate(id))api.bag.take(id,true);
  render();toast('🧩 正解！ +'+(quiz.xp??25)+' EXP');
 });
 el.addEventListener('click',event=>{
  const buttonTalk=event.target.closest('[data-study-talk]');
  if(buttonTalk&&active()){api.close();showTalk(buttonTalk.dataset.studyTalk);}
 });
 el.addEventListener('toggle',event=>{const answer=event.target;if(!answer.open||!answer.hasAttribute('data-school-answer')||!active())return;
  const id=answer.dataset.schoolAnswer;if(!lessons.has(id)){lessons.add(id);persist();render();}},true);
 talk.querySelector('.ui-talk-next').addEventListener('click',()=>{if(talking&&talking.index<talking.lines.length-1){talking.index++;paintTalk();}});
 talk.querySelector('.ui-talk-close').addEventListener('click',hideTalk);
 talk.querySelector('.ui-talk-act').addEventListener('click',()=>talking?.action?.run());
 el.addEventListener('keydown',event=>{if(talk.hidden||!active()||event.altKey||event.ctrlKey||event.metaKey)return;
  if(event.key==='Escape'){hideTalk();return;}
  if(event.target.closest('input,textarea,select,button,a')||![' ','Enter'].includes(event.key))return;
  event.preventDefault();if(talking.index<talking.lines.length-1){talking.index++;paintTalk();}else if(talking.action)talking.action.run();else hideTalk();});
 function syncScope(){const on=active(),menu=el.querySelector('[data-menu="progress"]');if(menu){menu.hidden=!on;if(!on)menu.open=false;}
  if(!on){hideTalk();if(toastBox)toastBox.hidden=true;clearTimeout(toastTimer);}}
 const reset=()=>{hideTalk();lastContact=null;syncScope();};
 el.addEventListener('change',event=>{if(event.target.name?.endsWith('-floor'))reset();});
 addEventListener('hashchange',()=>{if(!active())reset();});
 el.addEventListener('world-move',event=>{
  const now=performance.now();if(now-lastScan<100)return;lastScan=now;if(!active()){reset();return;}
  const floor=api.floor(),point=event.detail,tile=Number(floor.dataset.tile)||32;
  let hit=null,distance=Infinity;
  for(const [id,node] of Object.entries(nodes)){if(node.floor!==floor.dataset.floor||(!(node.talk&&node.talk.contact!==false)&&!['drop','chest'].includes(node.item?.kind)))continue;
   let x=node.x,y=node.y,range=tile*(node.item?.kind==='drop'?.9:1.15);
   if(node.actor){const mark=nodeElement(id),box=mark?.getBoundingClientRect(),bounds=floor.getBoundingClientRect();if(!box||!bounds.width)continue;x=(box.left+box.width/2-bounds.left)*Number(floor.dataset.w)/bounds.width;y=(box.top+box.height/2-bounds.top)*Number(floor.dataset.h)/bounds.height;range=36;}
   const d=Math.hypot(point[0]-x,point[1]-y);if(d<=range&&d<distance){hit=id;distance=d;}
  }
  const blocked=el.hasAttribute('data-pick')||el.hasAttribute('data-ask')||el.querySelector('.ui-sheet-item[data-open],.ui-world-menu[open]');
  if(blocked){lastContact=hit;hideTalk();return;}
  if(hit!==lastContact){hideTalk();lastContact=hit;if(hit)contact(hit);}
 });
 for(const button of el.querySelectorAll('[data-study-talk]'))button.hidden=false;
 render();return el;
}
export function bindEducationWorlds(root=document){return [...root.querySelectorAll('[data-education]')].map(bindWorldEducation)}
bindEducationWorlds();
"""
