"""Optional local Japanese handwriting adapter for existing workshop text fields."""
from __future__ import annotations


def module_source() -> str:
    return r"""import {bindHandwriting} from "./vendor/pswb/js/handwriting.js";

// Convert the existing binary ink mask into one cropped, white-backed image.
// Nothing is fetched until the caller explicitly asks to recognise the glyph.
async function recognizeJapanese({ink,w,h,box}) {
  if (!(ink instanceof Uint8Array) || ![w,h,box?.x,box?.y,box?.width,box?.height].every(Number.isSafeInteger) ||
      w<1 || h<1 || w*h>4194304 || ink.length!==w*h || box.x<0 || box.y<0 ||
      box.width<1 || box.height<1 || box.x+box.width>w || box.y+box.height>h) throw new Error("invalid ink");
  const margin=12, side=Math.max(box.width,box.height)+2*margin;
  if(side>2048)throw new Error("ink too large");
  const image=new ImageData(side,side);image.data.fill(255);
  const xOffset=Math.floor((side-box.width)/2),yOffset=Math.floor((side-box.height)/2);
  for(let y=0;y<box.height;y++)for(let x=0;x<box.width;x++)if(ink[(box.y+y)*w+box.x+x]){
    const index=4*((y+yOffset)*side+x+xOffset);
    image.data[index]=image.data[index+1]=image.data[index+2]=0;
  }
  const {recognize}=await import("./vendor/kana-power-single/single.js");
  return recognize(image,{mode:"single"});
}
export function bindJapaneseHandwriting(panel,input,{isCurrent}={}) {
  return bindHandwriting(panel,input,recognizeJapanese,{isCurrent,validate:text=>text.length>0});
}


// One explicit host-owned gesture viewport over the existing handwriting panel.
// The only image consumer is the already registered local detector; no camera
// frame, synthetic wheel/key/pointer, document scroll, or second stroke store.
export function bindHandGestures(panel,binding,{input,active,view}) {
  const doc=panel.ownerDocument,win=doc.defaultView,pad=panel.querySelector("[data-hand-pad]"),target=panel.querySelector("[data-hand-target]");
  if(!pad||!target||!binding?.strokeTool||typeof active!=="function"||!input)throw TypeError("handwriting gesture host");
  const controls=doc.createElement("div"),button=doc.createElement("button"),said=doc.createElement("output"),guide=doc.createElement("small"),overlay=doc.createElement("span");
  controls.className="ui-studio-row";controls.dataset.handGestureControls="";
  button.type="button";button.className="ui-button";button.dataset.handGestureStart="";button.setAttribute("aria-pressed","false");
  said.className="ui-muted";said.dataset.handGestureStatus="";said.setAttribute("role","status");
  guide.textContent="親指と人差し指または中指をつまむとペン。指1本で文字一覧をスクロール。内カメラの画像は表示・保存・送信しません。";
  overlay.hidden=true;overlay.dataset.handGestureCursor="";panel.dataset.handGestureReady="";
  controls.append(button,said);pad.before(controls,guide);panel.append(overlay);
  const life=new AbortController(),on=(node,event,fn,opts={})=>node.addEventListener(event,fn,{...opts,signal:life.signal});
  let session=null,ticket=0;
  const available=()=>{
    try {
      const r=panel.getBoundingClientRect();
      return !life.signal.aborted&&active()&&panel.isConnected&&!doc.hidden&&!panel.closest("[hidden]")&&r.width>0&&r.height>0&&r.bottom>0&&r.top<win.innerHeight&&r.right>0&&r.left<win.innerWidth;
    }catch{return false}
  };
  const current=one=>session===one&&ticket===one.ticket&&!one.controller.signal.aborted&&available();
  function point(p){
    const r=panel.getBoundingClientRect(),x=p.x*r.width,y=p.y*r.height,cx=r.left+x,cy=r.top+y;
    if(![x,y,cx,cy].every(Number.isFinite)||x<0||y<0||x>r.width||y>r.height||cx<0||cy<0||cx>win.innerWidth||cy>win.innerHeight)return null;
    return{x:x-panel.clientLeft,y:y-panel.clientTop,cx,cy,height:r.height};
  }
  const inside=(p,r)=>p&&r.width>0&&r.height>0&&p.cx>=r.left&&p.cx<=r.right&&p.cy>=r.top&&p.cy<=r.bottom;
  const project=p=>{
    const q=point(p),r=pad.getBoundingClientRect();
    return inside(q,r)?{x:(q.cx-r.left)*pad.width/r.width,y:(q.cy-r.top)*pad.height/r.height}:null;
  };
  const scroll=sample=>{
    const q=point(sample),r=target.getBoundingClientRect();
    if(!inside(q,r)||target.scrollHeight<=target.clientHeight)return false;
    target.scrollTop+=sample.dy*q.height;return true;
  };
  const say=text=>{if(said.textContent!==text)said.textContent=text};
  function ui(on,message=""){
    panel.toggleAttribute("data-hand-gesture-on",on);button.setAttribute("aria-pressed",String(on));
    button.textContent=on?"手のペンを停止":"内カメラで手のペンを開始";say(message);
  }
  function stop(message=""){
    ++ticket;const old=session;session=null;
    // End the only camera/transaction before aborting its detector. Late
    // module/permission results see a different ticket and are discarded.
    old?.camera?.dispose();old?.cursor?.clear();old?.controller.abort();
    overlay.hidden=true;ui(false,message);
  }
  async function start(){
    if(session){stop();return}if(!available())return;
    const one={ticket:++ticket,controller:new AbortController()};session=one;ui(true,"準備中…");
    try{
      const [camera,handAPI]=await Promise.all([import("./vendor/pswb/js/marker-camera.js"),import("./vendor/pswb/js/hand.js")]);
      if(!current(one)){if(session===one)stop();return}
      const detector=await camera.localHandDetector(new URL("./vendor/hand-landmarker/",import.meta.url),{numHands:1,signal:one.controller.signal});
      if(!current(one)){if(session===one)stop();return}
      one.cursor=handAPI.trackingCursor(overlay,{active:()=>current(one),project:point,changed:mode=>{
        if(!current(one))return;
        say(({pinch:"つまむ：ペン",release:"開く：解除",scroll:"指1本：文字一覧をスクロール",neutral:"手を開いて準備"})[mode]??"手をかざしてください");
      }});
      const tracker=handAPI.gestureHand(handAPI.hand(binding.strokeTool),{project,active:()=>current(one),scroll});
      one.camera=camera.handCamera({root:panel,view,mirror:true,strictFacing:true,gestures:true,active:()=>current(one),tracker,
        detect:(picture,at)=>detector.detectForVideo(picture,at),
        seen(sample){
          if(!current(one)){one.cursor.clear();return}
          // Hold the distinct release symbol until the next explicit mode or loss.
          const release=sample?.mode==="neutral"&&["pinch","release"].includes(one.cursor.state);
          one.cursor.show(release?{...sample,mode:undefined}:sample);
        },
        changed(state){
          if(session!==one)return;
          if(state==="requesting")say("内カメラの許可を確認しています…");
          else if(state==="live")say("手をかざしてください");
          else if(state==="unavailable")stop("内カメラを使えません。手書き・キーボードで入力できます。");
          else if(state==="idle")stop();
        }});
      if(!await one.camera.start()&&session===one)stop("内カメラを使えません。手書き・キーボードで入力できます。");
    }catch{if(session===one)stop("手の入力を準備できません。手書き・キーボードで入力できます。")}
  }
  on(button,"click",start);
  // Native edits, touch and mouse take ownership immediately. Only the explicit
  // start/stop button is exempt; a keyboard-activated ordinary control also stops.
  const takeNative=e=>{if(session&&e.target!==button)stop()};
  on(panel,"pointerdown",takeNative,{capture:true});on(panel,"click",takeNative,{capture:true});
  on(input,"input",()=>{if(session)stop()});
  for(const name of ["ui-view-loading","ui-chrome-view"])on(doc,name,e=>{if(session&&(!available()||(e.detail?.name&&e.detail.name!==view)))stop()});
  on(doc,"visibilitychange",()=>{if(doc.hidden&&session)stop()});
  on(win,"pagehide",()=>stop());on(win,"resize",()=>{if(session)stop()});on(win,"scroll",()=>{if(session&&(session.camera?.state==="live"||!available()))stop()});
  ui(false);
  return{stop,dispose(){stop();life.abort();panel.removeAttribute("data-hand-gesture-ready");controls.remove();guide.remove();overlay.remove()}};
}
"""
