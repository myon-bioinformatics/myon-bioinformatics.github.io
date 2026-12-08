/* PSWB coordinates: validate and format a point, read it from a Maps URL, frame a tolerance area, find its XYZ tile. Python (pysaiyanweboo.parse_coordinate, tolerance_area, ...) is the reference. */
function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}}]}
async function copyText(value){const text=String(value);try{await navigator.clipboard.writeText(text)}catch(error){const box=document.createElement("textarea");box.value=text;box.setAttribute("readonly","");box.style.cssText="position:fixed;opacity:0";try{document.body.append(box);box.select();if(typeof document.execCommand!=="function"||!document.execCommand("copy"))throw error}finally{box.remove()}}}
const SPACE="\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
export const pyStrip=s=>s.replace(new RegExp("^["+SPACE+"]+|["+SPACE+"]+$","g"),"");
const ascii=s=>{let o="";for(const c of s){const n=c.codePointAt(0);o+=n>=0xFF01&&n<=0xFF5E?String.fromCodePoint(n-0xFEE0):n===0x3000?" ":n===0x2212?"-":c}return o};
const strip=s=>pyStrip(s.startsWith("\ufeff")?s.slice(1):s);
const NUMBER=/^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/,WS="[ \\t\\r\\n\\f\\v]",N="(-?[0-9]+(?:\\.[0-9]+)?)";
const PATTERNS=[new RegExp("[?&#]ll="+N+WS+"*,"+WS+"*"+N,"i"),new RegExp("[?&#](?:query|q)="+N+WS+"*,"+WS+"*"+N,"i"),new RegExp("!3d"+N+"!4d"+N),new RegExp("@"+N+WS+"*,"+WS+"*"+N+"(?:,|/|z|\\?|#|$)")];
export const fixed=(v,n)=>v.toFixed(n);
export function parseCoordinate(latitude,longitude){const v=[];for(const raw of[latitude,longitude]){const t=strip(ascii(String(raw)));
  if(["NaN","Infinity","-Infinity","+Infinity"].includes(t))throw new Error("Latitude and longitude must be finite numbers.");
  if(!NUMBER.test(t))throw new Error("Latitude and longitude must be numbers.");v.push(Number(t))}
 const[lat,lon]=v;if(!Number.isFinite(lat)||!Number.isFinite(lon))throw new Error("Latitude and longitude must be finite numbers.");
 if(!(lat>=-90&&lat<=90))throw new Error("Latitude must be between -90 and 90.");if(!(lon>=-180&&lon<=180))throw new Error("Longitude must be between -180 and 180.");return[lat,lon]}
const decode=t=>{try{return decodeURIComponent(t)}catch(e){throw new Error("malformed percent escape")}};
export function tryParseMapsUrl(text){const raw=strip(ascii(text));if(!raw)return null;const plus=raw.split("+").join(" "),candidates=[plus];
 try{candidates.push(decode(plus))}catch(e){}
 let again=plus;for(let i=0;i<8;i++){let next;try{next=decode(again)}catch(e){break}if(next===again)break;again=next}candidates.push(again);
 for(const c of candidates)for(const p of PATTERNS){const m=p.exec(c);if(m){try{return parseCoordinate(m[1],m[2])}catch(e){}}}return null}
export function toDms(value,isLat){const abs=Math.abs(value);let degrees=Math.floor(abs);const mv=(abs-degrees)*60;let minutes=Math.floor(mv),seconds=Number(((mv-minutes)*60).toFixed(2));
 if(seconds>=60){seconds=0;minutes+=1;if(minutes>=60){minutes=0;degrees+=1}}
 const h=isLat?(value<0?"S":"N"):(value<0?"W":"E");return degrees+"° "+String(minutes).padStart(2,"0")+"′ "+seconds.toFixed(2).padStart(5,"0")+"″ "+h}
export const coordinateText=(lat,lon)=>fixed(lat,6)+", "+fixed(lon,6),dmsText=(lat,lon)=>toDms(lat,true)+", "+toDms(lon,false);
const normLon=v=>{while(v<-180)v+=360;while(v>180)v-=360;return v};
export function toleranceArea(lat,lon,radius){if(!Number.isFinite(radius)||radius<=0)throw new Error("Tolerance radius must be greater than zero.");
 const angular=radius/6371008.8,latDelta=angular*180/Math.PI,south=Math.max(-90,lat-latDelta),north=Math.min(90,lat+latDelta),cosine=Math.abs(Math.cos(lat*Math.PI/180));
 const lonDelta=south<=-90||north>=90||cosine<1e-12?180:Math.min(180,angular/cosine*180/Math.PI),rawWest=lon-lonDelta,rawEast=lon+lonDelta,full=lonDelta>=180;
 const west=full?-180:normLon(rawWest),east=full?180:normLon(rawEast),wraps=!full&&(rawWest<-180||rawEast>180),span=full?360:wraps?(180-west)+(east+180):Math.abs(east-west);
 return{lat,lon,radius_m:radius,south,west,north,east,wraps,full_longitude:full,apple_span:!wraps&&!full,lat_span:Math.abs(north-south),lon_span:span}}
export function zoomForRadius(radius,latitude=0){if(!Number.isFinite(radius)||radius<=0)return 16;const cosine=Math.min(Math.max(Math.abs(Math.cos(latitude*Math.PI/180)),1e-6),1);
 return Math.min(Math.max(Math.floor(Math.log(40075016.686*cosine/(radius*4))/Math.log(2)),3),20)}
export function xyzTile(lat,lon,zoom){if(!Number.isInteger(zoom)||zoom<0||zoom>22)throw new Error("XYZ tile zoom must be between 0 and 22.");lat=Math.min(Math.max(lat,-85.05112878),85.05112878);
 const n=2**zoom,x=Math.min(Math.max(Math.floor((lon+180)/360*n),0),n-1),mercator=Math.log(Math.tan(Math.PI/4+lat*Math.PI/180/2)),y=Math.min(Math.max(Math.floor((1-mercator/Math.PI)/2*n),0),n-1);
 return{zoom,x,y,path:zoom+"/"+x+"/"+y}}
const query=o=>new URLSearchParams(o).toString();
export function mapsUrls(lat,lon){const point=coordinateText(lat,lon).split(" ").join("");
 return{google:"https://www.google.com/maps/search/?"+query({api:"1",query:point}),apple:"https://maps.apple.com/?"+query({ll:point,q:"Coordinates"}),
  osm_preview:"https://staticmap.openstreetmap.de/staticmap.php?"+query({center:point,zoom:"16",size:"600x400",maptype:"mapnik",markers:point+",lightblue1"})}}
const radiusText=v=>Number.isInteger(v)?String(v):fixed(v,2);
export function areaTexts(a){const f=v=>fixed(v,6),lat=a.lat,lon=a.lon,radius=radiusText(a.radius_m),wraps=a.wraps?"true":"false",zoom=zoomForRadius(a.radius_m,lat),apple={ll:f(lat)+","+f(lon),q:"Tolerance area"};
 if(a.apple_span&&a.lat_span>0&&a.lon_span>0)apple.spn=f(a.lat_span)+","+f(a.lon_span);
 return{center_radius:"center: "+f(lat)+", "+f(lon)+"\nradius_m: "+radius,
  bounds:"south: "+f(a.south)+"\nwest: "+f(a.west)+"\nnorth: "+f(a.north)+"\neast: "+f(a.east)+"\nwraps_antimeridian: "+wraps,
  bbox:"["+f(a.west)+", "+f(a.south)+", "+f(a.east)+", "+f(a.north)+"]",
  json:'{\n  "center": {\n    "latitude": '+f(lat)+',\n    "longitude": '+f(lon)+'\n  },\n  "radius_m": '+radius+',\n  "bounds": {\n    "south": '+f(a.south)+',\n    "west": '+f(a.west)+',\n    "north": '+f(a.north)+',\n    "east": '+f(a.east)+',\n    "wraps_antimeridian": '+wraps+'\n  }\n}',
  google_circle:"new google.maps.Circle({\n  center: {\n    lat: "+f(lat)+",\n    lng: "+f(lon)+"\n  },\n  radius: "+radius+"\n});",
  mapkit_circle:"MKCircle(\n  center: CLLocationCoordinate2D(\n    latitude: "+f(lat)+",\n    longitude: "+f(lon)+"\n  ),\n  radius: "+radius+"\n)",
  google_rectangle:"new google.maps.Rectangle({\n  bounds: {\n    south: "+f(a.south)+",\n    west: "+f(a.west)+",\n    north: "+f(a.north)+",\n    east: "+f(a.east)+"\n  }\n});",
  mapkit_region:"MKCoordinateRegion(\n  center: CLLocationCoordinate2D(\n    latitude: "+f(lat)+",\n    longitude: "+f(lon)+"\n  ),\n  span: MKCoordinateSpan(\n    latitudeDelta: "+f(a.lat_span)+",\n    longitudeDelta: "+f(a.lon_span)+"\n  )\n)",
  google_area_url:"https://www.google.com/maps/@"+f(lat)+","+f(lon)+","+zoom+"z",apple_area_url:"https://maps.apple.com/?"+query(apple)}}
// The words the page itself says (data-words on the panel says them in another language; {n} is the number).
const WORDS={valid:"Valid.",bad_url:"Could not find latitude/longitude in that Maps URL.",deg:"Decimal degrees",dms:"Degrees, minutes, seconds",google:"Google Maps",apple:"Apple Maps",osm:"OpenStreetMap static preview",
 center:"Tolerance: centre and radius",bounds:"Tolerance: bounds",bbox:"Tolerance: bbox [west, south, east, north]",json:"Tolerance: JSON",g_circle:"Google Maps circle",m_circle:"MapKit circle",g_rect:"Google Maps rectangle",m_region:"MapKit region",
 g_area:"Google Maps area link",a_area:"Apple Maps area link",tolerance:"Tolerance",tile:"XYZ tile",pin:"📌 Pin",repin:"📌 Update the pin",unpin:"Remove",no_pins:"No pins yet.",saved:"Saved in this browser.",
 unsaved:"This browser cannot save: the pins last until the page closes.",unreadable:"The saved pins could not be read.",full:"100 pins at most: remove one first.",pinned:"Pinned.",copied:"Copied.",
 uncopied:"Could not copy: select the text and copy it.",shared:"Shared.",point_only:"point only",radius:"Radius: {n} m",link:"Link to this point",within:"{n} inside the radius (straight line from the centre)",meters:"{n} m"};
export const distanceMeters=(a,b)=>{const rad=v=>v*Math.PI/180,dy=rad(b.lat-a.lat),dx=rad(b.lon-a.lon),h=Math.sin(dy/2)**2+Math.cos(rad(a.lat))*Math.cos(rad(b.lat))*Math.sin(dx/2)**2;
 return 2*6371008.8*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))))};
// One pin as kept in the browser: a valid point, a name of up to 80 characters, a radius of 0 (the point only) or more. Anything else throws.
export function checkedPin(p){if(!p||typeof p!=="object"||typeof p.label!=="string"||typeof p.radius_m!=="number"||!Number.isFinite(p.radius_m)||p.radius_m<0)throw new Error("not a pin");
 const[lat,lon]=parseCoordinate(String(p.lat),String(p.lon));return{lat,lon,label:p.label.slice(0,80),radius_m:p.radius_m}}
// The link to a point: this address with ?lat=&lon=&name=&radius_m= (and another #fragment when given).
export function pointLink(p,here,hash){const u=new URL(here);u.search=new URLSearchParams({lat:fixed(p.lat,6),lon:fixed(p.lon,6),name:p.label,radius_m:String(p.radius_m)});if(hash!==undefined)u.hash=hash;return u.href}
// Binds each tool once (data-js marks it): a page that shows its panels later calls this again and only the new ones are bound.
export function bindCoordinates(root=document){return[...root.querySelectorAll("[data-ui-coord]:not([data-js])")].map(box=>{box.dataset.js="";
 const $=s=>box.querySelector(s),lat=$("[data-lat]"),lon=$("[data-lon]"),url=$("[data-url]"),status=$("[data-status]"),out=$("[data-out]"),radius=$("[data-radius]"),zoom=$("[data-zoom]");
 const radios=[...box.querySelectorAll('fieldset input[type="radio"]')],preset=()=>radios.find(r=>r.checked).value;
 const said=JSON.parse(box.dataset.words||"{}"),w=(k,n)=>String(said[k]??WORDS[k]).replace("{n}",n);
 const places=JSON.parse(box.dataset.places||"[]"),key=box.dataset.pins,name=$("[data-name]"),place=$("[data-place]"),note=$("[data-note]"),shareText=$("[data-share-text]"),store=$("[data-pin-storage]"),list=$("[data-pins-list]"),near=$("[data-nearby]");
 const same=(a,b)=>fixed(a.lat,6)===fixed(b.lat,6)&&fixed(a.lon,6)===fixed(b.lon,6),label=p=>p.label||coordinateText(p.lat,p.lon);
 const placeLink=(p,spot)=>!spot.href?null:spot.href.startsWith("#")?pointLink(p,location.href,spot.href.slice(1)):spot.href;
 let current=null,pins=[];
 const add=(label,text)=>{const dt=document.createElement("dt"),dd=document.createElement("dd"),pre=document.createElement("pre");dt.textContent=label;pre.textContent=text;dd.append(pre);out.append(dt,dd)};
 const text=p=>{const u=mapsUrls(p.lat,p.lon),t=[label(p),"Google Maps: "+u.google,"Apple Maps: "+u.apple];
  if(p.radius_m>0){const a=areaTexts(toleranceArea(p.lat,p.lon,p.radius_m));t.push(w("radius",p.radius_m),w("g_area")+": "+a.google_area_url,w("a_area")+": "+a.apple_area_url)}
  t.push(w("link")+": "+pointLink(p,location.href));return t.join("\n")};
 const extras=()=>{for(const a of box.querySelectorAll("[data-open]")){a.removeAttribute("href");if(a.dataset.open==="place")a.hidden=true}
  if(near){near.hidden=true;$("[data-nearby-list]").replaceChildren()}if(shareText)shareText.value="";
  for(const b of box.querySelectorAll("[data-pin],[data-copy],[data-share]"))b.disabled=!current;
  if(!current){if(place)place.value="";return}
  const u=mapsUrls(current.lat,current.lon),spot=places.find(p=>same(p,current)),open=(k,href,here)=>{const a=$('[data-open="'+k+'"]');if(a&&href){a.href=href;a.hidden=false;if(here)a.removeAttribute("target");else a.target="_blank"}};
  if(place)place.value=spot?spot.id:"";open("google",u.google);open("apple",u.apple);if(spot)open("place",placeLink(current,spot),(spot.href||"").startsWith("#"));   // a place of this page opens here
  if(near&&current.radius_m>0){const hits=places.map(p=>({p,m:distanceMeters(current,p)})).filter(x=>x.m<=current.radius_m).sort((a,b)=>a.m-b.m);near.hidden=false;$("[data-nearby-count]").textContent=w("within",hits.length);
   for(const{p,m}of hits){const li=document.createElement("li"),href=placeLink(current,p),el=document.createElement(href?"a":"span");if(href)el.href=href;el.textContent=p.label+" ("+w("meters",Math.round(m))+")";li.append(el);$("[data-nearby-list]").append(li)}}
  if(shareText)shareText.value=text(current);const pin=$("[data-pin]");if(pin)pin.textContent=pins.some(p=>same(p,current))?w("repin"):w("pin")};
 const show=()=>{out.replaceChildren();current=null;if(note)note.textContent="";try{const[la,lo]=parseCoordinate(lat.value,lon.value);status.textContent=w("valid");
   add(w("deg"),coordinateText(la,lo));add(w("dms"),dmsText(la,lo));const u=mapsUrls(la,lo);add(w("google"),u.google);add(w("apple"),u.apple);add(w("osm"),u.osm_preview);
   const r=preset()==="custom"?Number(radius.value):Number(preset());if(Number.isFinite(r)&&r>=0)current={lat:la,lon:lo,label:name?name.value.trim().slice(0,80):"",radius_m:r};
   if(preset()!=="0")try{const area=toleranceArea(la,lo,r),t=areaTexts(area);
    add(w("center"),t.center_radius);add(w("bounds"),t.bounds);add(w("bbox"),t.bbox);add(w("json"),t.json);
    add(w("g_circle"),t.google_circle);add(w("m_circle"),t.mapkit_circle);add(w("g_rect"),t.google_rectangle);add(w("m_region"),t.mapkit_region);add(w("g_area"),t.google_area_url);add(w("a_area"),t.apple_area_url)}
   catch(e){add(w("tolerance"),e.message);current=null}
   try{const tile=xyzTile(la,lo,Number(zoom.value));add(w("tile"),tile.path)}catch(e){add(w("tile"),e.message)}
  }catch(e){status.textContent=said.bad_point??e.message}extras()};
 const setRadius=r=>{const hit=radios.find(x=>x.value===String(r));(hit||radios.find(x=>x.value==="custom")).checked=true;if(!hit)radius.value=String(r)};
 const setPoint=p=>{lat.value=fixed(p.lat,6);lon.value=fixed(p.lon,6);if(name)name.value=p.label||"";if(p.radius_m!==undefined)setRadius(p.radius_m);show()};
 const[read,write]=keeper(key),save=()=>{store.textContent=w(write(JSON.stringify(pins))?"saved":"unsaved")};
 const drawPins=()=>{list.replaceChildren();if(!pins.length){const li=document.createElement("li");li.textContent=w("no_pins");list.append(li)}
  for(const p of pins){const li=document.createElement("li"),open=document.createElement("button"),range=document.createElement("span"),remove=document.createElement("button");open.type=remove.type="button";open.className=remove.className="ui-button";
   open.textContent=label(p);open.addEventListener("click",()=>setPoint(p));range.textContent=p.radius_m>0?w("radius",p.radius_m):w("point_only");remove.textContent=w("unpin");remove.setAttribute("aria-label",w("unpin")+": "+label(p));
   remove.addEventListener("click",()=>{pins=pins.filter(v=>!same(v,p));save();drawPins();show()});li.append(open,range,remove);list.append(li)}};
 // Copy: the clipboard, else the old way (a selected field and execCommand); when neither works the text is left selected for the reader to copy.
 const copy=async t=>{try{await copyText(t)}catch{if(shareText){shareText.value=t;shareText.focus();shareText.select()}note.textContent=w("uncopied");return}note.textContent=w("copied")};
 for(const el of[lat,lon,radius,zoom,...(name?[name]:[])])el.addEventListener("input",show);for(const r of radios)r.addEventListener("change",show);
 $("[data-use-url]").addEventListener("click",()=>{const p=tryParseMapsUrl(url.value);if(!p){status.textContent=w("bad_url");return}setPoint({lat:p[0],lon:p[1],label:""})});
 if(place)place.addEventListener("change",()=>{const p=places.find(p=>p.id===place.value);if(p)setPoint({lat:p.lat,lon:p.lon,label:p.label})});
 if(key&&list){try{const saved=JSON.parse(read()||"[]");if(!Array.isArray(saved))throw new Error("pins");for(const item of saved.slice(0,100)){try{const p=checkedPin(item);if(!pins.some(v=>same(v,p)))pins.push(p)}catch{}}}catch{store.textContent=w("unreadable")}
  $("[data-pin]").addEventListener("click",()=>{if(!current)return;const i=pins.findIndex(p=>same(p,current));if(i<0){if(pins.length>=100){note.textContent=w("full");return}pins.push({...current})}else pins[i]={...current};save();drawPins();show();note.textContent=w("pinned")})}
 for(const b of box.querySelectorAll("[data-copy]"))b.addEventListener("click",()=>{if(current)copy(b.dataset.copy==="link"?pointLink(current,location.href):mapsUrls(current.lat,current.lon)[b.dataset.copy])});
 const share=$("[data-share]");if(share)share.addEventListener("click",async()=>{if(!current)return;const t=text(current);if(!navigator.share)return copy(t);
  try{await navigator.share({title:label(current),text:t,url:pointLink(current,location.href)});note.textContent=w("shared")}catch(e){if(e.name!=="AbortError")await copy(t)}});
 if(box.hasAttribute("data-link")){const q=new URLSearchParams(location.search);if(q.has("lat")||q.has("lon")){lat.value=q.get("lat")||"";lon.value=q.get("lon")||"";if(name)name.value=(q.get("name")||"").slice(0,80);
  const r=Number(q.get("radius_m"));if(q.has("radius_m")&&q.get("radius_m").trim()!==""&&Number.isFinite(r)&&r>=0)setRadius(r)}}
 if(list)drawPins();show();return box})}
globalThis.pswbCoordinates={fixed,parseCoordinate,tryParseMapsUrl,toDms,coordinateText,dmsText,toleranceArea,zoomForRadius,xyzTile,mapsUrls,areaTexts,distanceMeters,checkedPin,pointLink,bindCoordinates};
if(typeof document!=="undefined")bindCoordinates();
