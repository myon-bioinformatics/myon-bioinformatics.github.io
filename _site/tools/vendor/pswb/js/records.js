/** Record boards: a text and a status filter over table rows or cards, per-field drafts kept in this browser (keeper, best effort), each step's state on its card, and JSON export/import of those drafts (tied to a source version when the board names one). No fetch; values are text, never HTML. */
function once(kind,el){
 const seen=(globalThis[Symbol.for("pysaiyanweboo.once")]??={})[kind]??=new WeakSet();
 return!seen.has(el)&&!!seen.add(el)}
function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}}]}
const KEY=/^[A-Za-z0-9_.:/#@-]{1,200}$/;
function value(field){return field.type==="checkbox"?(field.checked?"1":""):field.value}
function assign(field,text){if(field.type==="checkbox")field.checked=text==="1";else field.value=text;field.dispatchEvent(new Event("input",{bubbles:true}))}
/** The rows of a table's bodies, or the [data-ui-item] elements of a board. */
function items(target){return target.tBodies?[...target.tBodies].flatMap(body=>[...body.rows]):[...target.querySelectorAll("[data-ui-item]")]}
/** Show the items of target whose text has the query, whose data-status is status (when given) and, for each facets key with a value, whose data-facet-KEY lists it ("|" between values); returns the number still shown. */
export function filterItems(target,query="",status="",facets={}){const q=String(query||"").trim().toLowerCase(),wanted=Object.entries(facets).filter(([,v])=>v);let shown=0;for(const item of items(target)){const hit=(!q||item.textContent.toLowerCase().includes(q))&&(!status||item.dataset.status===status)&&wanted.every(([k,v])=>(item.getAttribute("data-facet-"+k)||"").split("|").includes(v));item.hidden=!hit;if(hit)shown++}return shown}
/** input[data-ui-filter="#target"] (text), select[data-ui-filter-status="#target"] (status) and the facets (select or checkbox[data-ui-filter-facet="#target"][data-ui-facet=KEY]: a select gives its value, a checkbox its value when checked and data-ui-facet-off when not) filter one target together; data-ui-filter-count="#out" receives the shown count. One run function per target. */
/** 🔁 Each element is bound once, whichever mount() reaches it first: a page may mount the document, then each view as it opens; and
 * whichever copy of this module does it: views joined into one page may inline it and import the file (two module instances), so
 * the memory of what is bound is the page's, not the copy's. */
const fresh=(kind,list)=>[...list].filter(e=>once(kind,e));
export function bindFilter(root=document){const targets=new Map();for(const control of fresh("filter",[...root.querySelectorAll("input[data-ui-filter]"),...root.querySelectorAll("select[data-ui-filter-status]"),...root.querySelectorAll("[data-ui-filter-facet]")])){const target=root.querySelector(control.dataset.uiFilter||control.dataset.uiFilterStatus||control.dataset.uiFilterFacet);if(!target)continue;const t=targets.get(target)||{text:null,status:null,count:null,facets:[]};targets.set(target,t);if(control.dataset.uiFilterFacet!==undefined)t.facets.push(control);else if(control.dataset.uiFilterStatus!==undefined)t.status=control;else t.text=control;if(control.dataset.uiFilterCount)t.count=root.querySelector(control.dataset.uiFilterCount)}const facet=c=>c.type==="checkbox"?(c.checked?c.value:c.dataset.uiFacetOff||""):c.value;return[...targets].map(([target,t])=>{const run=()=>{const n=filterItems(target,t.text?t.text.value:"",t.status?t.status.value:"",Object.fromEntries(t.facets.map(c=>[c.dataset.uiFacet,facet(c)])));if(t.count)t.count.textContent=String(n)};if(t.text)t.text.addEventListener("input",run);if(t.status)t.status.addEventListener("change",run);for(const c of t.facets)c.addEventListener("change",run);target.addEventListener("ui-status",run);run();return run})}
/** select[data-ui-status] (a step's state) writes its value to the closest [data-ui-item] (or table row) as data-status and its option's text to that item's [data-ui-status-tag], then tells the filters (event ui-status). */
export function bindStatus(root=document){const fields=fresh("status",root.querySelectorAll("select[data-ui-status]"));for(const field of fields){const item=field.closest?field.closest("[data-ui-item],tr"):null;if(!item)continue;const tag=item.querySelector("[data-ui-status-tag]");const sync=()=>{item.dataset.status=field.value;const option=field.selectedOptions&&field.selectedOptions[0];if(tag)tag.textContent=option?option.textContent:field.value;item.dispatchEvent(new Event("ui-status",{bubbles:true}))};field.addEventListener("input",sync);field.addEventListener("change",sync);sync()}return fields}
/** Fields with data-ui-draft="key" restore from and save to this browser (keeper) under scope:key. Returns the bound fields. */
export function bindDrafts(root=document,{scope="pswb-drafts"}={}){const fields=fresh("draft",root.querySelectorAll("[data-ui-draft]")).filter(f=>KEY.test(f.dataset.uiDraft));for(const field of fields){const[read,write]=keeper(scope+":"+field.dataset.uiDraft),saved=read();if(saved!==null)assign(field,saved);field.addEventListener("input",()=>write(value(field)))}return fields}
/** Non-empty draft values keyed by their data-ui-draft name. */
export function collectDrafts(root=document){const out={};for(const field of root.querySelectorAll("[data-ui-draft]")){const text=value(field);if(text!=="")out[field.dataset.uiDraft]=text}return out}
/** Apply {key: text} to the matching draft fields; unknown keys are ignored. Returns the number applied. */
export function applyDrafts(root,drafts){let n=0;if(!drafts||typeof drafts!=="object")return 0;for(const field of root.querySelectorAll("[data-ui-draft]")){const text=drafts[field.dataset.uiDraft];if(typeof text==="string"){assign(field,text);n++}}return n}
/** Apply a file's drafts. When the board names its source (data-ui-records-source, a commit) and the file names another, the states (select[data-ui-status]) go back to their first option: records of another version are to be checked again. Returns "loaded", "stale" or "bad". */
export function importDrafts(root,data){if(!data||typeof data!=="object"||Array.isArray(data))return"bad";const drafts=data.drafts&&typeof data.drafts==="object"?data.drafts:data;const board=root.matches&&root.matches("[data-ui-records-source]")?root:root.querySelector("[data-ui-records-source]");const source=board?board.dataset.uiRecordsSource:"";if(!applyDrafts(root,drafts))return"bad";if(!source||data.source===source)return"loaded";for(const field of root.querySelectorAll("select[data-ui-status][data-ui-draft]"))if(field.options&&field.options.length)assign(field,field.options[0].value);return"stale"}
/** [data-ui-export] downloads the drafts as JSON (with the board's source when it names one); input[type=file][data-ui-import] reads such a file back; [data-ui-records-message] says how it went. */
export function bindRecordsIO(root=document,{filename="records.json"}={}){const board=root.matches&&root.matches("[data-ui-records-source]")?root:root.querySelector("[data-ui-records-source]");const source=board?board.dataset.uiRecordsSource:undefined;const say=state=>{for(const out of root.querySelectorAll("[data-ui-records-message]")){const text=out.getAttribute("data-ui-msg-"+state);if(text!==null)out.textContent=text}};for(const button of fresh("export",root.querySelectorAll("[data-ui-export]")))button.addEventListener("click",()=>downloadText(button.dataset.uiExport||filename,JSON.stringify({schema:"pswb-drafts/1",exported:new Date().toISOString(),...(source?{source}:{}),drafts:collectDrafts(root)},null,2)));for(const input of fresh("import",root.querySelectorAll("input[type=file][data-ui-import]")))input.addEventListener("change",async()=>{const file=input.files&&input.files[0];if(!file)return;let state="bad";try{state=importDrafts(root,JSON.parse(await file.text()))}catch{}say(state);input.value=""})}
/** Save text as a file in the browser (a Blob link, revoked after the click). */
export function downloadText(filename,text,type="application/json"){const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([text],{type}));a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
/** [data-ui-download="name.json"] saves the text of its data-ui-download-source (a <script type="application/json">) as that file. Returns the buttons. */
export function bindDownloads(root=document){const buttons=fresh("download",root.querySelectorAll("[data-ui-download]"));for(const button of buttons){const source=root.querySelector(button.dataset.uiDownloadSource||"#none");if(source)button.addEventListener("click",()=>downloadText(button.dataset.uiDownload,source.textContent))}return buttons}
/** select[data-ui-choice="name"] shows the [data-ui-choice-panel="name"] whose data-ui-choice-value is its value and hides the others (without JS every panel shows). With data-ui-draft the choice is kept like any draft. Returns the bound selects. */
export function bindChoice(root=document){const fields=fresh("choice",root.querySelectorAll("select[data-ui-choice]"));for(const field of fields){const panels=[...root.querySelectorAll("[data-ui-choice-panel]")].filter(p=>p.dataset.uiChoicePanel===field.dataset.uiChoice);const sync=()=>{for(const p of panels)p.hidden=p.dataset.uiChoiceValue!==field.value};field.addEventListener("change",sync);field.addEventListener("input",sync);sync()}return fields}
/* 📦📜 A saved state as text, so a page can go on where it stopped on another device or after its storage is gone (no DOM, no storage: the
   page decides what its state is). saveText / saveState: portable JSON as one base64url line (copy it, keep it in a file) — or, with
   kinds, deflated when that is shorter and written as a spell (a Promise then: browsers deflate asynchronously). spellText / spellBytes:
   bytes as a spell (ふっかつのじゅもん) in lines of 5 7 5, of kinds 64 (hiragana, 6 bits a character: to write down and type back), 128
   (with を ん, katakana and A–Z: 7 bits) or 4096 (with JIS kanji: 12 bits, half the characters of base64 — to paste, not to type). Each
   kind holds the one before. bitsPack / bitsUnpack: whole numbers packed by a layout into a few bytes (JSON is too long to type). Every
   text carries a 16-bit check (CRC-16/CCITT-FALSE; the line and a spell of 64 start with it, a spell of 128 or 4096 ends its bytes with
   it, then a 1): in a spell of 64 or 128, one wrong character or two swapped neighbours never pass; any other change passes once in
   65,536. pysaiyanweboo's save_text, save_state, spell_text, spell_bytes, bits_pack and bits_unpack are their twins and read what these
   write. Numbers must fit in JavaScript’s safe range. */
const KANA="あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわがぎぐげござじずぜぞだぢづでどばびぶべぼをんアイエオクケコサシスソタチツテトナニヌネノハヒフホマミムメユヨラルレロワABCDEFGHIJKLMNOPQRSTUVWXYZ";
let KANJI="";
/** The characters of a spell of kinds 64, 128 or 4096: KANA's first 64 (hiragana), all of it (を ん, the katakana no hiragana looks like, A–Z), or it and the first 3968 JIS X 0208 kanji in their own (EUC-JP) order — in every Japanese font, and no table to carry. */
function spellKinds(kinds){if(kinds===64||kinds===128)return KANA.slice(0,kinds);if(kinds!==4096)throw new Error("kinds is 64, 128 or 4096");
 if(!KANJI){const jis=new TextDecoder("euc-jp",{fatal:true});let found="";for(let row=16;row<85;row++)for(let cell=1;cell<95;cell++)try{found+=jis.decode(Uint8Array.of(160+row,160+cell))}catch{}KANJI=found.slice(0,3968)}return KANA+KANJI}
function crc16(bytes){let c=0xFFFF;for(const b of bytes){c^=b<<8;for(let i=0;i<8;i++)c=(c&0x8000?c<<1^0x1021:c<<1)&0xFFFF}return c}
function checked(bytes){const c=crc16(bytes),out=new Uint8Array(bytes.length+2);out[0]=c>>8;out[1]=c&255;out.set(bytes,2);return out}
function unchecked(raw,wrong){if(raw.length<2||crc16(raw.subarray(2))!==(raw[0]<<8|raw[1]))throw new Error(wrong);return raw.subarray(2)}
function portableNumber(_,value){
 if(typeof value==="number"&&!(value>=-Number.MAX_SAFE_INTEGER&&value<=Number.MAX_SAFE_INTEGER))throw new Error("use text for numbers outside the portable JSON range");
 return value
}

async function through(bytes,stream){return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer())}
/** Portable JSON as one base64url line: a 16-bit check, then its compact UTF-8 JSON. With kinds (64, 128 or 4096) a Promise of a spell instead: 0 and the JSON, or 1 and it deflated when that is shorter. */
export function saveText(state,kinds){const bytes=()=>{const json=JSON.stringify(state,portableNumber);if(typeof json!=="string")throw new Error("a save must be a JSON value");return new TextEncoder().encode(json)};
 if(kinds)return (async()=>{const raw=bytes(),small=await through(raw,new CompressionStream("deflate")),body=small.length<raw.length?small:raw,out=new Uint8Array(body.length+1);out[0]=body===small?1:0;out.set(body,1);return spellText(out,kinds)})();
 let text="";for(const b of checked(bytes()))text+=String.fromCharCode(b);return btoa(text).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")}
/** The value saveText (or save_text) wrote, with the same kinds (a Promise then); an Error when the text was cut or changed. Spaces and line breaks in it are ignored. */
export function saveState(text,kinds){const wrong="the save text is cut or changed",parse=raw=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw),portableNumber);
 if(kinds)return (async()=>{try{const bytes=spellBytes(text,kinds);if(!bytes.length||bytes[0]>1)throw 0;return parse(bytes[0]?await through(bytes.subarray(1),new DecompressionStream("deflate")):bytes.subarray(1))}catch{throw new Error(wrong)}})();
 try{const raw=atob(String(text).replace(/[ \t\r\n]/g,"").replace(/-/g,"+").replace(/_/g,"/"));return parse(unchecked(Uint8Array.from(raw,c=>c.charCodeAt(0)),wrong))}catch{throw new Error(wrong)}}
/** Bytes (a Uint8Array or an array of 0..255) as a spell of kinds 64 (the default), 128 or 4096, in lines of 5 7 5. 12 bytes are 19, 17 or 10 characters. */
export function spellText(data,kinds=64){const chars=spellKinds(kinds),width=Math.log2(kinds),bytes=Uint8Array.from(data),byte=b=>b.toString(2).padStart(8,"0");let bits="";
 if(kinds===64)for(const b of checked(bytes))bits+=byte(b);                                                  // 64: the check, the bytes
 else{for(const b of bytes)bits+=byte(b);bits+=crc16(bytes).toString(2).padStart(16,"0")+"1"}                // 128, 4096: the bytes, the check, a 1 (so their end is known)
 bits+="0".repeat((width-bits.length%width)%width);let text="";for(let i=0;i<bits.length;i+=width)text+=chars[parseInt(bits.slice(i,i+width),2)];const lines=[];
 for(let i=0;i<text.length;i+=17)lines.push([text.slice(i,i+5),text.slice(i+5,i+12),text.slice(i+12,i+17)].filter(Boolean).join(" "));return lines.join("\n")}
/** The bytes spellText (or spell_text) wrote with the same kinds, as a Uint8Array; spaces and line breaks are ignored, and in a spell of 64 katakana reads as hiragana. A spell that is not one throws Error("じゅもんが ちがいます"). */
export function spellBytes(text,kinds=64){const wrong="じゅもんが ちがいます",chars=spellKinds(kinds),width=Math.log2(kinds),at=new Map([...chars].map((c,i)=>[c,i]));let bits="";
 for(let c of String(text)){if(" \t\r\n　".includes(c))continue;if(kinds===64&&c>="ァ"&&c<="ヶ")c=String.fromCharCode(c.charCodeAt(0)-96);if(!at.has(c))throw new Error(wrong);bits+=at.get(c).toString(2).padStart(width,"0")}
 const bytes=n=>Uint8Array.from({length:n},(_,i)=>parseInt(bits.slice(i*8,i*8+8),2));
 if(kinds===64){const n=bits.length>>3;if(!bits.length||bits.length-n*8>=6||bits.slice(n*8).includes("1"))throw new Error(wrong);return unchecked(bytes(n),wrong)}
 const end=bits.lastIndexOf("1");if(end<16||bits.length-end>width||end%8)throw new Error(wrong);
 const raw=bytes(end/8),n=raw.length-2;if(crc16(raw.subarray(0,n))!==(raw[n]<<8|raw[n+1]))throw new Error(wrong);return raw.subarray(0,n)}
function layoutBits(layout){for(const[name,width]of layout)if(typeof name!=="string"||!Number.isInteger(width)||width<1||width>32)throw new Error("a layout is [name, width in bits (1 to 32)] pairs");if(new Set(layout.map(f=>f[0])).size!==layout.length)throw new Error("a layout names each field once");return layout.reduce((sum,f)=>sum+f[1],0)}
/** Whole numbers packed by layout ([["version",4],["level",7],["gold",16]]: name and width in bits, first field first), zero-padded to whole bytes. A missing value is 0. */
export function bitsPack(layout,values={}){const total=layoutBits(layout),names=new Set(layout.map(f=>f[0]));for(const name of Object.keys(values))if(!names.has(name))throw new Error("no field "+name);let bits="";
 for(const[name,width]of layout){const value=Number(values[name]??0);if(!Number.isInteger(value)||value<0||value>=2**width)throw new Error(name+" does not fit "+width+" bits");bits+=value.toString(2).padStart(width,"0")}
 bits+="0".repeat((8-total%8)%8);return Uint8Array.from({length:bits.length/8},(_,i)=>parseInt(bits.slice(i*8,i*8+8),2))}
/** The numbers bitsPack (or bits_pack) packed by the same layout; an Error when the bytes are not that layout's. */
export function bitsUnpack(layout,data){const total=layoutBits(layout),bits=[...Uint8Array.from(data)].map(b=>b.toString(2).padStart(8,"0")).join("");if(bits.length!==Math.ceil(total/8)*8||bits.slice(total).includes("1"))throw new Error("the bytes are not this layout's");
 const out={};let at=0;for(const[name,width]of layout){out[name]=parseInt(bits.slice(at,at+width),2);at+=width}return out}
/** Bind everything inside root; pages mark the board with data-ui-records (or carry a data download) so loading the module is enough. */
export function mount(root=document,options={}){bindDrafts(root,options);bindChoice(root);bindStatus(root);bindFilter(root);bindRecordsIO(root,options);bindDownloads(root);return root}
if(typeof document!=="undefined"&&(document.querySelector("[data-ui-records]")||document.querySelector("[data-ui-download]"))){const start=()=>mount(document);if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start()}
/** 🧰 A view of views_html joins the page when it first opens (views.js says so with ui-chrome-view): its boards mount then. Load this module before views.js. */
if(typeof document!=="undefined")document.addEventListener("ui-chrome-view",event=>{const root=event.detail&&event.detail.root;if(root&&root.nodeType===1&&root.ownerDocument===document)mount(root)})
