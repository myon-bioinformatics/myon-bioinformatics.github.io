
export function motionSample(s,t){const f=s.duration===0?(t>=s.at?1:0):Math.min(1,Math.max(0,(t-s.at)/s.duration));return s.from.map((v,i)=>v+(s.to[i]-v)*f)}
export function motionWalk(a,b,t,speed,w,h){const point=p=>p.map((v,i)=>Math.min(i?h:w,Math.max(0,v)));a=point(a);b=point(b);return{at:t,duration:Math.hypot(b[0]-a[0],b[1]-a[1])/speed,from:a,to:b}}
export function motionRoute(pts,t,speed,w,h){const out=[];for(let i=0;i<pts.length-1;i++){const s=motionWalk(pts[i],pts[i+1],t,speed,w,h);out.push(s);t+=s.duration}return out.length?out:[motionWalk(pts[0],pts[0],t,speed,w,h)]}
export function routeSample(r,t){for(const s of r)if(t<s.at+s.duration)return motionSample(s,t);return motionSample(r[r.length-1],t)}
export function gridPath(rows,s,g){const W=rows[0].length,H=rows.length,fit=c=>[Math.min(W-1,Math.max(0,c[0])),Math.min(H-1,Math.max(0,c[1]))],k=c=>c[1]*W+c[0];s=fit(s);g=fit(g);
 const parent=new Map([[k(s),null]]),order=[s];
 for(let i=0;i<order.length;i++){const[x,y]=order[i];for(const[dx,dy]of[[1,0],[-1,0],[0,1],[0,-1]]){const n=[x+dx,y+dy];if(n[0]>=0&&n[0]<W&&n[1]>=0&&n[1]<H&&rows[n[1]][n[0]]==="0"&&!parent.has(k(n))){parent.set(k(n),order[i]);order.push(n)}}}
 let end=g;if(!parent.has(k(g))){const d=c=>(c[0]-g[0])**2+(c[1]-g[1])**2;end=order.reduce((a,b)=>d(b)<d(a)?b:a)}
 const path=[end];for(let p=parent.get(k(end));p;p=parent.get(k(p)))path.push(p);return path.reverse()}
export function gridRoute(rows,tile,a,b){const cell=p=>[Math.min(rows[0].length-1,Math.max(0,Math.floor(p[0]/tile))),Math.min(rows.length-1,Math.max(0,Math.floor(p[1]/tile)))],t=cell(b),path=gridPath(rows,cell(a),t),mid=path.slice(1).map(c=>[(c[0]+.5)*tile,(c[1]+.5)*tile]),end=path[path.length-1];return end[0]===t[0]&&end[1]===t[1]?[a,...mid.slice(0,-1),b]:[a,...mid]}
export function direction(a,b,eps=8){const dx=b[0]-a[0],dy=b[1]-a[1];if(Math.abs(dx)<=eps&&Math.abs(dy)<=eps)return"📍";const ax=Math.abs(dx),ay=Math.abs(dy),sx=dx>0?1:-1,sy=dy>0?1:-1;if(ay*12<=ax*5)return sx>0?"➡️":"⬅️";if(ax*12<=ay*5)return sy>0?"⬇️":"⬆️";return sx>0?(sy>0?"↘️":"↗️"):(sy>0?"↙️":"↖️")}
export function cleanAvatar(text){const t=String(text).trim(),n=[...t].length;return n>=1&&n<=16&&!/[\p{Cc}\p{Cs}\p{Zl}\p{Zp}‪-‮⁦-⁩]|^\p{Zs}|\p{Zs}$/u.test(t)?t:null}
function bindPlayer(el,floor,onMove){
 const controls=el.querySelector('.ui-world-motion-controls');if(!controls)return ()=>{};
 const reduced=matchMedia('(prefers-reduced-motion: reduce)'),states=new Map(),button=el.querySelector('.ui-world-pause'),form=controls.querySelector('form'),gridOnly=[...el.querySelectorAll('.ui-world-grid-only')];
 let paused=false,base=performance.now(),elapsed=0;
 const time=()=>Math.min(1e9,elapsed+(paused||reduced.matches?0:(performance.now()-base)/1000));
 const freeze=()=>{elapsed=time();base=performance.now()};
 for(const f of el.querySelectorAll('.ui-floor')){const player=f.querySelector('.ui-player');if(!player)continue;const w=+f.dataset.w,h=+f.dataset.h,speed=+player.dataset.speed,point=[+player.dataset.x,+player.dataset.y],grid=f.dataset.blocked?{rows:f.dataset.blocked.split(','),tile:+f.dataset.tile}:null;states.set(f,{w,h,speed,player,grid,own:motionRoute([point,point],0,speed,w,h)});}
 const place=(s,t)=>{const p=routeSample(s.own,t);
  const dx=p[0]-parseFloat(s.player.style.getPropertyValue('--px')),dy=p[1]-parseFloat(s.player.style.getPropertyValue('--py'));
  if(dx||dy)s.player.dataset.facing=Math.abs(dx)>Math.abs(dy)?(dx>0?'east':'west'):(dy>0?'south':'north');
  s.player.style.setProperty('--px',p[0]);s.player.style.setProperty('--py',p[1]);return p};
 const walk=(x,y)=>{const s=states.get(floor());if(!s||![x,y].every(Number.isFinite))return;const t=time(),a=routeSample(s.own,t);s.own=motionRoute(s.grid?gridRoute(s.grid.rows,s.grid.tile,a,[x,y]):[a,[x,y]],t,s.speed,s.w,s.h);const end=s.own[s.own.length-1].to;if(reduced.matches)s.own=motionRoute([end,end],t,s.speed,s.w,s.h);s.player.style.setProperty('--walk',s.own.reduce((n,g)=>n+g.duration,0)+'s');s.player.dataset.targetX=end[0];s.player.dataset.targetY=end[1];place(s,t);};
 // One tile in a direction (arrow keys, WASD); false on a floor without a grid, true otherwise (a wall just stops).
 walk.step=(dx,dy)=>{const s=states.get(floor());if(!s||!s.grid)return false;const{rows,tile}=s.grid,p=routeSample(s.own,time()),cx=Math.floor(p[0]/tile)+dx,cy=Math.floor(p[1]/tile)+dy;if(rows[cy]?.[cx]==="0")walk((cx+.5)*tile,(cy+.5)*tile);return true};
 walk.where=()=>{const s=states.get(floor());return s&&routeSample(s.own,time())};
 button.addEventListener('click',()=>{freeze();paused=!paused;el.toggleAttribute('data-motion-paused',paused);button.setAttribute('aria-pressed',String(paused));button.textContent=paused?(button.dataset.resume||'動きを再開'):(button.dataset.pause||'動きを停止');});
 let wasReduced=reduced.matches;
 reduced.addEventListener('change',()=>{if(!wasReduced&&!paused)elapsed=Math.min(1e9,elapsed+(performance.now()-base)/1000);base=performance.now();wasReduced=reduced.matches;for(const s of states.values())place(s,time());});
 form.addEventListener('submit',e=>{e.preventDefault();if(form.reportValidity())walk(+form.elements.x.value,+form.elements.y.value)});
 const tick=()=>{if(!el.isConnected)return;controls.hidden=false;const active=states.get(floor()),t=time();form.hidden=!active;for(const n of gridOnly)n.hidden=!(active&&active.grid);
  if(active){form.elements.x.max=active.w;form.elements.y.max=active.h;const p=place(active,t);if(onMove)onMove(p);}
  requestAnimationFrame(tick);
 };requestAnimationFrame(tick);return walk;
}

// GET only. No credentials, storage, Markdown rendering, or automatic polling.
export function cleanMessage(text,limit=60){if(typeof text!=="string")return null;const kept=[...text].map(c=>/[ \t\n\r\f\v\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/.test(c)?" ":(c!=="\u200d"&&/[\p{Cc}\p{Cf}\p{Cn}\p{Co}\p{Cs}\p{Zs}\p{Zl}\p{Zp}]/u.test(c)?"":c)).join("").split(" ").filter(Boolean).join(" ");const cut=[...kept].slice(0,limit).join("").trimEnd();return cut||null}
export function sharedLines(comments){
 if(!Array.isArray(comments))throw new Error("Invalid comments response");
 return comments.slice(0,100).filter(c=>c&&typeof c.body==="string"&&typeof c.user?.login==="string")
 .slice(-5).reverse().map(c=>({text:cleanMessage(c.body),author:c.user.login.slice(0,100),
 time:typeof c.created_at==="string"?c.created_at.slice(0,30):""})).filter(line=>line.text);
}
export function sharedWait(response,now){
 const retry=response.headers.get("retry-after"),reset=response.headers.get("x-ratelimit-reset");
 return Math.max(now+120000, retry&&Number.isFinite(Number(retry))?now+Number(retry)*1000:0,
 response.headers.get("x-ratelimit-remaining")==="0"&&Number.isFinite(Number(reset))?Number(reset)*1000:0);
}
// read is supplied by trusted code, never a URL or expression from a spec.
export function bindBulletin(panel,read,{rangeText="最大5件、本文60文字。",moreText="続きは投稿先で確認してください。",errorText="取得できませんでした。前回の表示を保持します。"}={}){
 if(!panel||typeof read!=="function")return;
 const button=panel.querySelector("[data-shared-refresh]"),status=panel.querySelector("[data-shared-status]"),list=panel.querySelector("[data-shared-comments]");
 let next=0,busy=false;
 button.addEventListener("click",async()=>{
  if(busy)return;
  if(Date.now()<next){status.textContent="更新待機中。"+Math.ceil((next-Date.now())/1000)+"秒後に再試行できます。";return}
  busy=true;button.disabled=true;next=Date.now()+120000;
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),10000);
  try{
   const result=await read(controller.signal,headers=>{next=sharedWait({headers},Date.now())});
   if(!Array.isArray(result?.lines))throw new Error("Invalid bulletin lines");
   if(!panel.isConnected)return;
   const nodes=[];
   for(const line of result.lines.slice(0,5)){
    const text=cleanMessage(line?.text);if(!text)continue;
    const author=cleanMessage(line.author,100)||"",time=cleanMessage(line.time,30)||"";
    const li=document.createElement("li");li.textContent=author+" · "+time+" — "+text;nodes.push(li);
   }
   list.replaceChildren(...nodes);
   status.textContent="取得済み（"+new Date().toLocaleTimeString()+"）。"+rangeText+(result.more?moreText:"");
  }catch(error){if(panel.isConnected)status.textContent=errorText}
  finally{clearTimeout(timeout);busy=false;button.disabled=false}
 });
}
export function bindIssueBulletin(panel){
 if(!panel)return;
 const api=panel.dataset.api;
 const target=typeof api==="string"&&/^https:\/\/api\.github\.com\/repos\/[A-Za-z0-9][A-Za-z0-9-]{0,38}\/([A-Za-z0-9_.-]{1,100})\/issues\/[1-9][0-9]{0,8}\/comments\?per_page=100$/.exec(api);
 if(!target||target[0]!==api||target[1]==="."||target[1]==="..")return;
 bindBulletin(panel,async(signal,observe)=>{
  const response=await fetch(api,{method:"GET",cache:"no-store",credentials:"omit",redirect:"error",referrerPolicy:"no-referrer",headers:{Accept:"application/vnd.github+json"},signal});
  observe(response.headers);
  if(!response.ok)throw new Error("HTTP "+response.status);
  return {lines:sharedLines(await response.json()), more:response.headers.get("link")?.includes('rel="next"')};
 }, {rangeText:"先頭100コメント内の末尾最大5件、本文60文字。",moreText:"続きはGitHubで確認してください。",errorText:"取得できませんでした（通信・API制限・公開設定を確認）。前回の表示を保持します。"});
}

const CHROME_LANGS=["ja","en","fr","es","pt","ar","zh","ru","id","de","sw"],CHROME_TEXT={"home":["ホーム","Home","Accueil","Inicio","Início","الرئيسية","首页","Главная","Beranda","Startseite","Mwanzo"],"favorites":["お気に入り","Favorites","Favoris","Favoritos","Favoritos","المفضلة","收藏","Избранное","Favorit","Favoriten","Vipendwa"],"settings":["全体設定","Settings","Réglages","Ajustes","Configurações","الإعدادات","设置","Настройки","Pengaturan","Einstellungen","Mipangilio"],"places":["行き先の一覧","Places","Lieux","Lugares","Lugares","الأماكن","地点","Места","Tempat","Orte","Maeneo"],"screen":["この画面の操作","This screen","Cet écran","Esta pantalla","Esta tela","هذه الشاشة","本屏幕","Этот экран","Layar ini","Dieser Bildschirm","Skrini hii"],"pause":["動きを止める","Pause motion","Arrêter le mouvement","Pausar el movimiento","Pausar o movimento","إيقاف الحركة","暂停动态","Остановить движение","Jeda gerakan","Bewegung anhalten","Simamisha mwendo"],"language":["言語","Language","Langue","Idioma","Idioma","اللغة","语言","Язык","Bahasa","Sprache","Lugha"],"star":["お気に入り","Favorite","Favori","Favorito","Favorito","مفضلة","收藏","В избранное","Favorit","Favorit","Pendwa"],"up":["上へ","Up","Haut","Arriba","Cima","أعلى","上","Вверх","Atas","Hoch","Juu"],"down":["下へ","Down","Bas","Abajo","Baixo","أسفل","下","Вниз","Bawah","Runter","Chini"],"scroll-region":["横スクロール領域へ","Go to horizontal scroll region","Aller à la zone de défilement horizontal","Ir a la zona de desplazamiento horizontal","Ir à área de rolagem horizontal","انتقل إلى منطقة التمرير الأفقي","转到横向滚动区域","Перейти к области горизонтальной прокрутки","Ke area gulir horizontal","Zum horizontalen Scrollbereich","Nenda kwenye eneo la kusogeza kwa mlalo"],"close":["閉じる","Close","Fermer","Cerrar","Fechar","إغلاق","关闭","Закрыть","Tutup","Schließen","Funga"],"theme":["配色","Colors","Couleurs","Colores","Cores","الألوان","颜色","Цвета","Warna","Farben","Rangi"],"own":["このページの色","This page's own","Couleurs de la page","Colores de la página","Cores da página","ألوان الصفحة","页面自带的颜色","Цвета страницы","Warna halaman ini","Farben der Seite","Rangi za ukurasa"],"blink":["まばたき","Blink","Cligner des yeux","Parpadear","Piscar","رمش","眨眼","Моргнуть","Berkedip","Blinzeln","Pepesa"],"links":["関連リンク","Related links","Liens associés","Enlaces relacionados","Links relacionados","روابط ذات صلة","相关链接","Связанные ссылки","Tautan terkait","Verwandte Links","Viungo vinavyohusiana"],"portfolio":["ポートフォリオ","Portfolio","Portfolio","Portafolio","Portfólio","معرض الأعمال","作品集","Портфолио","Portofolio","Portfolio","Mkusanyiko wa kazi"],"repository":["GitHub リポジトリ","GitHub repository","Dépôt GitHub","Repositorio de GitHub","Repositório no GitHub","مستودع GitHub","GitHub 仓库","Репозиторий GitHub","Repositori GitHub","GitHub-Repository","Hazina ya GitHub"],"door":["ドア to ドア","Door-to-Door","De porte à porte","De puerta en puerta","De porta em porta","من باب إلى باب","门到门","От двери к двери","Dari pintu ke pintu","Von Tür zu Tür","Mlango kwa mlango"],"current":["（いまのページ）"," (current)"," (actuelle)"," (actual)"," (atual)"," (الحالية)","（当前）"," (текущая)"," (saat ini)"," (aktuell)"," (ya sasa)"],"size":["このページの大きさ（HTML）","Size of this page (HTML)","Taille de cette page (HTML)","Tamaño de esta página (HTML)","Tamanho desta página (HTML)","حجم هذه الصفحة (HTML)","本页大小（HTML）","Размер этой страницы (HTML)","Ukuran halaman ini (HTML)","Größe dieser Seite (HTML)","Ukubwa wa ukurasa huu (HTML)"],"now":["いま","now","maintenant","ahora","agora","الآن","现在","сейчас","sekarang","jetzt","sasa"],"in":["あと{0}分","in {0} min","dans {0} min","en {0} min","em {0} min","بعد {0} د","{0} 分钟后","через {0} мин","{0} mnt lagi","in {0} Min.","baada ya dak. {0}"],"spell":["復活の呪文","Restore spell","Formule de reprise","Hechizo de reanudación","Feitiço de retomada","تعويذة الاستئناف","复活咒语","Заклинание возврата","Mantra pemulihan","Wiederherstellungsformel","Uchawi wa kurejesha"],"spell-write":["いまの状態を呪文に","Spell out this browser's state","Écrire l'état de ce navigateur","Escribir el estado de este navegador","Escrever o estado deste navegador","اكتب حالة هذا المتصفح","把当前状态写成咒语","Записать состояние браузера","Tulis keadaan peramban ini","Zustand dieses Browsers aufschreiben","Andika hali ya kivinjari hiki"],"spell-cast":["呪文を唱えて戻す","Cast it to restore","Lancer pour restaurer","Lanzarlo para restaurar","Lançar para restaurar","ألقِها للاستعادة","念咒恢复","Произнести и восстановить","Rapalkan untuk memulihkan","Sprechen und wiederherstellen","Tamka ili kurejesha"],"spell-kinds":["呪文の文字","Spell characters","Caractères de la formule","Caracteres del hechizo","Caracteres do feitiço","حروف التعويذة","咒语的字符","Символы заклинания","Huruf mantra","Zeichen der Formel","Herufi za uchawi"],"spell-wrong":["じゅもんが ちがいます","That spell is not right","Cette formule n'est pas la bonne","Ese hechizo no es correcto","Esse feitiço não está certo","هذه التعويذة غير صحيحة","咒语不对","Заклинание неверное","Mantra itu salah","Die Formel stimmt nicht","Uchawi huo si sahihi"],"spell-failed":["復元できませんでした。元のデータは残っています","Restore failed. Original data was kept","Restauration impossible. Les données d’origine sont conservées","No se pudo restaurar. Se conservaron los datos originales","Não foi possível restaurar. Os dados originais foram mantidos","تعذرت الاستعادة. تم الاحتفاظ بالبيانات الأصلية","恢复失败。原有数据已保留","Не удалось восстановить. Исходные данные сохранены","Pemulihan gagal. Data asli tetap tersimpan","Wiederherstellung fehlgeschlagen. Die ursprünglichen Daten blieben erhalten","Urejeshaji umeshindwa. Data ya awali imehifadhiwa"],"spell-partial":["一部の値を元に戻せませんでした","Some values could not be rolled back","Certaines valeurs n’ont pas pu être rétablies","No se pudieron revertir algunos valores","Alguns valores não puderam ser revertidos","تعذّر التراجع عن بعض القيم","部分值无法回滚","Не удалось откатить некоторые значения","Beberapa nilai tidak dapat dikembalikan","Einige Werte konnten nicht zurückgesetzt werden","Baadhi ya thamani hazikuweza kurejeshwa"],"avatar":["絵文字を変える","Change emoji","Changer d'emoji","Cambiar emoji","Mudar emoji","تغيير الرمز التعبيري","更换表情","Сменить эмодзи","Ganti emoji","Emoji ändern","Badilisha emoji"],"zoom":["ズーム（回して拡大・縮小）","Zoom (turn to zoom in or out)","Zoom (tournez pour agrandir ou réduire)","Zoom (gira para acercar o alejar)","Zoom (gire para aproximar ou afastar)","التكبير (أدر للتكبير أو التصغير)","缩放（旋转以放大或缩小）","Масштаб (поверните, чтобы приблизить или отдалить)","Zum (putar untuk memperbesar atau memperkecil)","Zoom (drehen zum Vergrößern oder Verkleinern)","Kuza (zungusha kukuza au kupunguza)"],"overlay":["地図の上の操作類の透け具合","How see-through the controls over the map are","Transparence des commandes sur la carte","Transparencia de los controles sobre el mapa","Transparência dos controles sobre o mapa","شفافية عناصر التحكم فوق الخريطة","地图上控件的透明度","Прозрачность элементов управления над картой","Transparansi kontrol di atas peta","Durchsichtigkeit der Bedienelemente über der Karte","Uwazi wa vidhibiti juu ya ramani"],"names":["名前の層: 🏷️ 名前 / ● 点（近く・指先で名前） / ✖️ 点だけ","Name layer: 🏷️ names / ● dots (names near you or under the pointer) / ✖️ dots only","Couche des noms : 🏷️ noms / ● points (noms près de vous ou sous le pointeur) / ✖️ points seulement","Capa de nombres: 🏷️ nombres / ● puntos (nombres cerca de ti o bajo el puntero) / ✖️ solo puntos","Camada de nomes: 🏷️ nomes / ● pontos (nomes perto de você ou sob o ponteiro) / ✖️ só pontos","طبقة الأسماء: 🏷️ أسماء / ● نقاط (الأسماء قربك أو تحت المؤشر) / ✖️ نقاط فقط","名称层：🏷️ 名称 / ● 圆点（靠近或指向时显示名称） / ✖️ 仅圆点","Слой имён: 🏷️ имена / ● точки (имена рядом или под указателем) / ✖️ только точки","Lapisan nama: 🏷️ nama / ● titik (nama di dekatmu atau di bawah penunjuk) / ✖️ titik saja","Namensebene: 🏷️ Namen / ● Punkte (Namen nahe bei dir oder unter dem Zeiger) / ✖️ nur Punkte","Tabaka ya majina: 🏷️ majina / ● nukta (majina karibu nawe au chini ya kielekezi) / ✖️ nukta tu"],"me":["自分の場所","Find me","Où suis-je","Mi ubicación","Minha posição","موقعي","我的位置","Где я","Posisi saya","Mein Standort","Nilipo"],"walk":["ここへ歩く","Walk here","Aller ici","Caminar aquí","Caminhar até aqui","امشِ إلى هنا","走到这里","Идти сюда","Jalan ke sini","Hierhin gehen","Tembea hapa"],"floor":["フロアを移動","Go to floor","Aller à l'étage","Ir a la planta","Ir para o andar","الانتقال إلى طابق","前往楼层","Перейти на этаж","Pindah lantai","Zur Etage","Nenda ghorofa"],"move":["移動","Move","Déplacer","Mover","Mover","تحرك","移动","Движение","Gerak","Bewegen","Sogea"],"left":["左へ","Left","Gauche","Izquierda","Esquerda","يسار","左","Влево","Kiri","Links","Kushoto"],"right":["右へ","Right","Droite","Derecha","Direita","يمين","右","Вправо","Kanan","Rechts","Kulia"],"pick":["あなたの絵文字をえらんでください","Pick your emoji","Choisissez votre emoji","Elige tu emoji","Escolha seu emoji","اختر رمزك التعبيري","选择你的表情","Выберите свой эмодзи","Pilih emojimu","Wähle dein Emoji","Chagua emoji yako"],"other":["ほかの絵文字・文字（16文字まで）","Another emoji or text (up to 16)","Autre emoji ou texte (16 max)","Otro emoji o texto (hasta 16)","Outro emoji ou texto (até 16)","رمز أو نص آخر (حتى 16)","其他表情或文字（最多16个）","Другой эмодзи или текст (до 16)","Emoji atau teks lain (maks. 16)","Anderes Emoji oder Text (bis 16)","Emoji au maandishi mengine (hadi 16)"],"ok":["これにする","Use this","Choisir","Usar este","Usar este","استخدم هذا","就用这个","Выбрать","Pakai ini","Nehmen","Tumia hii"],"invalid":["1〜16文字の絵文字か文字を入力してください","Enter 1 to 16 emoji or characters","Saisissez 1 à 16 emoji ou caractères","Escribe de 1 a 16 emoji o caracteres","Digite de 1 a 16 emoji ou caracteres","أدخل من 1 إلى 16 رمزًا أو حرفًا","请输入1到16个表情或文字","Введите от 1 до 16 эмодзи или символов","Masukkan 1 sampai 16 emoji atau karakter","Gib 1 bis 16 Emoji oder Zeichen ein","Weka emoji au herufi 1 hadi 16"],"backdrop":["写真かカメラをうしろに映す","Show a photo or the camera behind","Afficher une photo ou la caméra derrière","Mostrar una foto o la cámara detrás","Mostrar uma foto ou a câmera atrás","عرض صورة أو الكاميرا في الخلفية","在背后显示照片或相机","Показать фото или камеру на фоне","Tampilkan foto atau kamera di belakang","Foto oder Kamera dahinter zeigen","Onyesha picha au kamera nyuma"],"camera":["カメラ","Camera","Caméra","Cámara","Câmera","الكاميرا","相机","Камера","Kamera","Kamera","Kamera"],"photo":["写真をえらぶ","Choose a photo","Choisir une photo","Elegir una foto","Escolher uma foto","اختر صورة","选择照片","Выбрать фото","Pilih foto","Foto wählen","Chagua picha"],"clear":["もとにもどす","Clear it","Effacer","Quitar","Remover","مسح","清除","Убрать","Hapus","Entfernen","Ondoa"],"unavailable":["つかえません（許可かカメラを確認）","Not available (check permission or camera)","Indisponible (vérifiez l'autorisation ou la caméra)","No disponible (revisa el permiso o la cámara)","Indisponível (verifique a permissão ou a câmera)","غير متاح (تحقق من الإذن أو الكاميرا)","无法使用（请检查权限或相机）","Недоступно (проверьте разрешение или камеру)","Tidak tersedia (periksa izin atau kamera)","Nicht verfügbar (Berechtigung oder Kamera prüfen)","Haipatikani (angalia ruhusa au kamera)"],"bag":["どうぐ","Bag","Sac","Bolsa","Bolsa","الحقيبة","道具","Сумка","Tas","Tasche","Mkoba"],"take":["どうぐに出し入れする","Add or remove item","Ajouter ou retirer l'objet","Añadir o quitar objeto","Adicionar ou remover item","إضافة أو إزالة أداة","放入或取出道具","Добавить или убрать предмет","Tambah atau hapus barang","Gegenstand hinzufügen oder entfernen","Ongeza au ondoa kifaa"],"self":["自分","Me","Moi","Yo","Eu","أنا","我","Я","Saya","Ich","Mimi"],"world":["ワールド","World","Monde","Mundo","Mundo","العالم","世界","Мир","Dunia","Welt","Ulimwengu"],"spaces":["空間一覧","Spaces","Espaces","Espacios","Espaços","المساحات","空间列表","Пространства","Ruang","Räume","Nafasi"],"adventure":["冒険ステータス","Adventure status","Statut d'aventure","Estado de la aventura","Status da aventura","حالة المغامرة","冒险状态","Статус приключения","Status petualangan","Abenteuerstatus","Hali ya safari"],"notebook":["冒険手帳（クエスト・実績・図鑑）","Adventure notebook (quests, achievements, field guide)","Carnet d'aventure (quêtes, succès, bestiaire)","Cuaderno de aventura (misiones, logros, guía)","Caderno de aventura (missões, conquistas, guia)","دفتر المغامرة (المهام والإنجازات والدليل)","冒险手册（任务、成就、图鉴）","Дневник приключений (квесты, достижения, справочник)","Buku petualangan (misi, pencapaian, ensiklopedia)","Abenteuerbuch (Quests, Erfolge, Lexikon)","Daftari la safari (kazi, mafanikio, viumbe)"],"dragonCare":["竜の育成手帳","Dragon care notebook","Carnet d'élevage des dragons","Cuaderno de crianza de dragones","Caderno de criação de dragões","دفتر تربية التنانين","龙的饲养手册","Дневник ухода за драконами","Buku pemeliharaan naga","Drachenzuchtheft","Daftari la kulea majoka"],"hunt":["この周辺で魔物をさがす","Look for monsters nearby","Chercher des monstres alentour","Buscar monstruos cerca","Procurar monstros por perto","ابحث عن الوحوش القريبة","在附近寻找怪物","Искать монстров рядом","Cari monster di sekitar","Monster in der Nähe suchen","Tafuta majini karibu"],"rescueStatus":["パリ消防ヒーローステータス","Paris firefighter status","Statut du pompier de Paris","Estado del bombero de París","Estado do bombeiro de Paris","حالة إطفائي باريس","巴黎消防员状态","Статус пожарного Парижа","Status pemadam Paris","Status der Pariser Feuerwehrfigur","Hali ya zimamoto wa Paris"],"rescueJournal":["ヒーロー手帳（ミッション・勲章・装備・緑化）","Firefighter journal (missions, medals, gear, greening)","Carnet du pompier (missions, médailles, équipement, végétalisation)","Cuaderno del bombero (misiones, medallas, equipo, vegetación)","Diário do bombeiro (missões, medalhas, equipamentos, arborização)","دفتر الإطفائي (المهام والأوسمة والمعدات والتخضير)","消防员手册（任务、勋章、装备、绿化）","Дневник пожарного (задания, медали, снаряжение, озеленение)","Jurnal pemadam (misi, medali, perlengkapan, penghijauan)","Feuerwehrtagebuch (Einsätze, Orden, Ausrüstung, Begrünung)","Daftari la zimamoto (misheni, medali, vifaa, upandaji mimea)"],"rescueRadar":["一番近い火災現場へ出動する","Go to the nearest fire","Intervenir sur le feu le plus proche","Ir al incendio más cercano","Ir ao incêndio mais próximo","اتجه إلى أقرب حريق","前往最近的火灾现场","Выехать к ближайшему пожару","Menuju kebakaran terdekat","Zum nächsten Brand ausrücken","Nenda kwenye moto ulio karibu zaidi"],"detectiveStatus":["浪速探偵ステータス","Osaka detective status","Statut du détective d’Osaka","Estado del detective de Osaka","Estado do detetive de Osaka","حالة محقق أوساكا","大阪侦探状态","Статус детектива Осаки","Status detektif Osaka","Status des Osaka-Detektivs","Hali ya mpelelezi wa Osaka"],"detectiveJournal":["浪速探偵手帳（事件ファイル・バッジ・どうぐ・緑化）","Osaka detective journal","Carnet du détective d’Osaka","Cuaderno del detective de Osaka","Diário do detetive de Osaka","دفتر محقق أوساكا","大阪侦探手册","Дневник детектива Осаки","Jurnal detektif Osaka","Tagebuch des Osaka-Detektivs","Daftari la mpelelezi wa Osaka"],"detectiveRadar":["一番近い謎・事件現場へ急行する","Go to the nearest case","Aller vers l’affaire la plus proche","Ir al caso más cercano","Ir ao caso mais próximo","انتقل إلى أقرب قضية","前往最近的案件现场","Перейти к ближайшему делу","Menuju kasus terdekat","Zum nächsten Fall gehen","Nenda kwenye kesi iliyo karibu zaidi"],"cat":["散歩猫","Strolling cat","Chat en balade","Gato paseando","Gato passeando","قطة تتنزه","散步的猫","Гуляющий кот","Kucing jalan-jalan","Spazierkatze","Paka anayetembea"],"watchdog":["村の番犬","Village watchdog","Chien de garde du village","Perro guardián del pueblo","Cão de guarda da vila","كلب حراسة القرية","村里的看门狗","Сторожевой пёс деревни","Anjing penjaga desa","Dorfwachhund","Mbwa mlinzi wa kijiji"],"pigeon":["伝令バト","Messenger pigeon","Pigeon messager","Paloma mensajera","Pombo-correio","حمامة زاجلة","信鸽","Почтовый голубь","Merpati pos","Brieftaube","Njiwa mjumbe"],"child":["こども","Child","Enfant","Niño","Criança","طفل","孩子","Ребёнок","Anak","Kind","Mtoto"],"dog":["いぬ","Dog","Chien","Perro","Cão","كلب","狗","Собака","Anjing","Hund","Mbwa"],"bird":["とり","Bird","Oiseau","Pájaro","Pássaro","طائر","鸟","Птица","Burung","Vogel","Ndege"],"pet":["ドラゴンをなでる","Pet the dragon","Caresser le dragon","Acariciar al dragón","Acariciar o dragão","داعب التنين","抚摸龙","Погладить дракона","Elus naga","Den Drachen streicheln","Mpapase joka"],"hue":["ドラゴンの体色","Dragon's color","Couleur du dragon","Color del dragón","Cor do dragão","لون التنين","龙的颜色","Цвет дракона","Warna naga","Farbe des Drachen","Rangi ya joka"],"fill":["背景の塗りつぶし","Background fill","Remplissage du fond","Relleno del fondo","Preenchimento do fundo","تعبئة الخلفية","背景填充","Заливка фона","Isi latar","Hintergrundfüllung","Ujazo wa mandhari"],"talk":["会話","Dialogue","Dialogue","Diálogo","Diálogo","حوار","对话","Диалог","Dialog","Dialog","Mazungumzo"],"ask":["何を聞いてみる？","What will you ask?","Que voulez-vous demander ?","¿Qué quieres preguntar?","O que você quer perguntar?","ماذا تريد أن تسأل؟","想问什么？","О чём спросить?","Mau tanya apa?","Was möchtest du fragen?","Ungependa kuuliza nini?"],"scroll":["竜の巻物","Dragon scroll","Parchemin du dragon","Pergamino del dragón","Pergaminho do dragão","لفيفة التنين","龙之卷轴","Свиток дракона","Gulungan naga","Drachenschriftrolle","Hati-kunjo ya joka"],"tools":["道具","Tools","Outils","Herramientas","Ferramentas","أدوات","工具","Инструменты","Alat","Werkzeuge","Zana"],"guide":["攻略ガイド","Strategy guide","Guide stratégique","Guía de estrategia","Guia de estratégia","دليل الاستراتيجية","攻略指南","Руководство","Panduan strategi","Lösungshilfe","Mwongozo wa mbinu"],"nothing":["まだありません","Nothing yet","Rien pour l'instant","Nada todavía","Nada ainda","لا شيء بعد","还没有","Пока ничего","Belum ada","Noch nichts","Bado hakuna"],"effect":["効果","Effect","Effet","Efecto","Efeito","التأثير","效果","Эффект","Efek","Wirkung","Athari"],"village":["村","Village","Village","Pueblo","Vila","القرية","村庄","Деревня","Desa","Dorf","Kijiji"],"school":["学校","School","École","Escuela","Escola","المدرسة","学校","Школа","Sekolah","Schule","Shule"],"tokyo":["パラレル東京","Parallel Tokyo","Tokyo parallèle","Tokio paralelo","Tóquio paralela","طوكيو الموازية","平行东京","Параллельный Токио","Tokyo Paralel","Paralleles Tokio","Tokyo sambamba"],"meadow":["草原","Meadow","Prairie","Pradera","Prado","المرج","草原","Луг","Padang rumput","Wiese","Uwanda"],"forest":["森","Forest","Forêt","Bosque","Floresta","الغابة","森林","Лес","Hutan","Wald","Msitu"],"mountain":["山","Mountain","Montagne","Montaña","Montanha","الجبل","山","Гора","Gunung","Berg","Mlima"],"desert":["砂漠","Desert","Désert","Desierto","Deserto","الصحراء","沙漠","Пустыня","Gurun","Wüste","Jangwa"],"seaside":["海辺","Seaside","Bord de mer","Costa","Beira-mar","الساحل","海边","Побережье","Pantai","Küste","Pwani"],"castle_town":["城下町","Castle town","Ville du château","Ciudad del castillo","Cidade do castelo","بلدة القلعة","城下町","Город у замка","Kota kastil","Burgstadt","Mji wa ngome"],"classroom":["教室","Classroom","Salle de classe","Aula","Sala de aula","الفصل","教室","Класс","Ruang kelas","Klassenzimmer","Darasa"],"schoolyard":["校庭","Schoolyard","Cour d'école","Patio","Pátio","ساحة المدرسة","操场","Школьный двор","Halaman sekolah","Schulhof","Uwanja wa shule"],"science_room":["理科室","Science room","Salle de sciences","Laboratorio de ciencias","Sala de ciências","غرفة العلوم","理科教室","Кабинет естествознания","Ruang sains","Naturkunderaum","Chumba cha sayansi"],"library":["図書室","Library","Bibliothèque","Biblioteca","Biblioteca","المكتبة","图书室","Библиотека","Perpustakaan","Bibliothek","Maktaba"],"computer_room":["情報実習室","Computer room","Salle informatique","Aula de informática","Sala de informática","غرفة الحاسوب","计算机教室","Компьютерный класс","Ruang komputer","Computerraum","Chumba cha kompyuta"],"holy_nagoya":["聖地ナゴヤ","Holy Nagoya","Nagoya, terre sacrée","Nagoya sagrada","Nagoya sagrada","ناغويا المقدسة","圣地名古屋","Священная Нагоя","Nagoya Suci","Heiliges Nagoya","Nagoya Takatifu"],"nagoya_walk":["名古屋の街歩き","Nagoya city walk","Balade à Nagoya","Paseo por Nagoya","Passeio por Nagoya","جولة في ناغويا","名古屋街头漫步","Прогулка по Нагое","Jalan-jalan di Nagoya","Stadtbummel in Nagoya","Matembezi ya Nagoya"],"real_space":["実空間×仮想","Real × virtual","Réel × virtuel","Real × virtual","Real × virtual","الواقع × الافتراضي","实景×虚拟","Реальность × виртуальность","Nyata × virtual","Real × virtuell","Halisi × pepe"],"progress":["学習手帳","Study log","Carnet d'étude","Cuaderno de estudio","Caderno de estudo","دفتر التعلم","学习手册","Дневник обучения","Catatan belajar","Lernheft","Daftari la masomo"],"next":["つぎへ","Next","Suivant","Siguiente","Próximo","التالي","下一句","Далее","Lanjut","Weiter","Inayofuata"],"open_chest":["宝箱をあける","Open chest","Ouvrir le coffre","Abrir el cofre","Abrir o baú","فتح الصندوق","打开宝箱","Открыть сундук","Buka peti","Truhe öffnen","Fungua sanduku"],"quiz":["クイズ","Quiz","Quiz","Cuestionario","Quiz","اختبار","问答","Викторина","Kuis","Quiz","Jaribio"]};
// 🌐 One catalogue word in a language ({0} filled in; a word missing there is the English one).
export const chromeWord=(lang,key,...a)=>{const row=CHROME_TEXT[key];return(row[CHROME_LANGS.indexOf(lang)]??row[1]).replace(/\{(\d)\}/g,(_,i)=>a[i])};
// ── The shell: what a world's header and side share with 🧰 the chrome of a tool page (chrome_html) ──
export function minutesUntil(now,at){return Math.ceil(((at-now)%1440+1440)%1440)}
export function boardClock(now,offset){const seconds=((now+offset*60)%86400+86400)%86400,whole=Math.floor(seconds);return{clock:[Math.floor(whole/3600),Math.floor(whole/60)%60,whole%60].map(v=>String(v).padStart(2,"0")).join(":"),minutes:seconds/60}}
export function boardSeconds(chars,cps=8){return Math.max(8,Math.round(chars/cps*10)/10)}
export function gaugeState(now,start,end,cells){const m=n=>((n%1440)+1440)%1440,span=m(end-start)||1440,el=m(now-start);if(el<span)return[Math.floor(el*cells/span),Math.floor(el*100/span),"active"];return m(start-now)<=m(now-end)?[0,0,"before"]:[cells,100,"after"]}
export function gaugeCells(filled,cells,done,todo){return done.repeat(filled)+todo.repeat(cells-filled)}
export function clockLabel(minutes){const h=Math.floor(minutes/60)%24,m=minutes%60;return String(h).padStart(2,"0")+":"+String(m).padStart(2,"0")}
export function zoneOffset(rows,t){let lo=0,hi=rows.length/2-1;while(lo<hi){const mid=(lo+hi+1)>>1;if(rows[2*mid]<=t)lo=mid;else hi=mid-1}return rows[2*lo+1]}
export function utcOffsetLabel(offset){if(offset===0)return"UTC";const a=Math.abs(offset),h=Math.floor(a/60),m=a%60;return"UTC"+(offset>0?"+":"-")+h+(m?":"+String(m).padStart(2,"0"):"")}
// The info board: its clock (HH:MM:SS, once a second), "in N min", gauges and zone clocks (HH:MM). Returns {tick, clockNow}.
export function bindBoard(board){const hm=t=>{const[h,m]=t.split(":").map(Number);return h*60+m},clockNow=()=>{const d=new Date(),off=board.dataset.offset===""?(-Math.round(d.getTimezoneOffset())||0):Number(board.dataset.offset);return{...boardClock(d.getTime()/1000,off),off}},chips=[...board.querySelectorAll("[data-zone-id]")].map(z=>({id:z.dataset.zoneId,rows:JSON.parse(z.dataset.rows),out:z.querySelector("[data-zone-clock]")})),tick=()=>{const clock=clockNow(),t=new Date().getTime()/1000,zones=new Map(chips.map(z=>{const c=boardClock(t,zoneOffset(z.rows,t));z.out.textContent=c.clock.slice(0,5);return[z.id,c]})),at=m=>(m.dataset.zone?zones.get(m.dataset.zone):clock).minutes,c=board.querySelector("[data-clock]");c.textContent=clock.clock+(board.dataset.offsetLabel!==undefined?" "+utcOffsetLabel(clock.off):"");for(const m of board.querySelectorAll("[data-at]")){const left=minutesUntil(at(m),hm(m.dataset.at));const lang=board.closest('[lang]')?.lang;m.textContent=left===0?chromeWord(lang,"now"):chromeWord(lang,"in",left)}for(const g of board.querySelectorAll(".ui-board-gauge")){const cells=Number(g.dataset.cells),[filled,pct]=gaugeState(Math.floor(at(g)),hm(g.dataset.from),hm(g.dataset.to),cells);g.querySelector(".ui-board-cells").textContent=gaugeCells(filled,cells,g.dataset.done,g.dataset.todo);g.querySelector(".ui-board-pct").textContent=pct+"%"}};
const run=board.querySelector(".ui-board-run");if(run)run.style.animationDuration=boardSeconds(Number(board.dataset.chars))+"s";   // also where a strict CSP drops the style attribute
tick();const timer=setInterval(()=>{if(board.isConnected)tick();else clearInterval(timer)},1000);return{tick,clockNow}}
// ☰ ⋯ ⭐ ⚙️ and the emoji of your own: the menus show once the script runs, one open at a time; the returned shut(keep) closes them all, but ``keep``.
function bindMenus(el){const menus=[...el.querySelectorAll('.ui-world-menu')];for(const m of menus){m.hidden=false;m.addEventListener('toggle',()=>{if(m.open)for(const o of menus)if(o!==m)o.open=false})}return keep=>{for(const m of menus)if(m!==keep)m.open=false}}
// A small cache in this browser, one key per world or chrome: [load, save(part)], kept by ui.js's keeper (its lines). Nothing else is written.
function keeper(key){
 const box=()=>{try{return globalThis.localStorage??null}catch{return null}};
 return[()=>{try{return box()?.getItem(key)??null}catch{return null}},
  text=>{try{const b=box();if(!b)return false;if(text==null)b.removeItem(key);else b.setItem(key,String(text));return true}catch{return false}}]}
const stored=slot=>{const[read,write]=keeper(slot),load=()=>{try{const v=JSON.parse(read());return v&&typeof v==='object'?v:{}}catch{return{}}};return[load,part=>write(JSON.stringify({...load(),...part}))]};
// 🌐 The words in one of eleven languages: aria-labels and tooltips (data-t names a catalogue word, data-labels carries a part's own
// words) and a text in its own languages (data-texts; dir=auto, so Arabic reads right to left in its place). ``mine`` keeps a node of
// another chrome or a world out. Then every other text and label (over several lines too) that is a catalogue word in any language,
// alone or with an emoji or an arrow around it ("🏠 ポートフォリオ", "地図へ →"), or a format by its shape (its {0} {1} kept),
// turns into this language: the words this module wrote into the page's body (a runbook, 🧩 the full list, the
// tabs every guide shares), whenever they were written. Code, a form's typing and translate=no stay as they are.
const WORD=new Map(),FORMS=[],SAID=['aria-label','title','placeholder','alt','data-ui-copied','data-ui-copy-failed','data-ui-msg-loaded','data-ui-msg-stale','data-ui-msg-bad'];
// More words join the catalogue: {key: [eleven words]}, or a site's names {ja: [the ten others]} (the chrome's data-words) under site:.
export function addWords(rows,site=false){for(const[k,r]of Object.entries(rows||{})){const key=site?'site:'+k:k,row=site?[k,...r]:r;CHROME_TEXT[key]=row;
 for(const w of row){const at=[...w.matchAll(/\{(\d)\}/g)].map(m=>+m[1]);if(at.length)FORMS.push([key,at,new RegExp('^'+w.replace(/[.*+?^$()|[\]\\]/g,'\\$&').replace(/\{\d\}/g,'(.+?)')+'$')]);else if(!WORD.has(w))WORD.set(w,key)}}}
addWords({...CHROME_TEXT});
const sayWord=(lang,text)=>{const t=text.trim();if(!t)return null;if(WORD.has(t))return text.replace(t,()=>chromeWord(lang,WORD.get(t)));
 const[,lead,core,trail]=t.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/su);if(core!==t&&WORD.has(core))return text.replace(t,()=>lead+chromeWord(lang,WORD.get(core))+trail);   // "🎞 GIF工房", "地図へ →"
 for(const[key,at,re]of FORMS){const m=t.match(re);if(m){const a=[];at.forEach((n,i)=>{a[n]=m[i+1]});return text.replace(t,()=>chromeWord(lang,key,...a))}}
 if(t.includes(' › ')){const names=t.split(' › '),said=names.map(n=>sayWord(lang,n));if(said.some(w=>w!==null))return text.replace(t,()=>said.map((w,i)=>w??names[i]).join(' › '))}   // "🌍 村 › 🌲 森": a path of names, name by name
 return null};
export const sayIn=(root,lang,mine=()=>true)=>{const pick=m=>m[lang]||m.en||m.ja;for(const n of root.querySelectorAll('[data-t],[data-labels],[data-texts]')){if(!mine(n))continue;
 if(n.dataset.t||n.dataset.labels){const w=n.dataset.labels?pick(JSON.parse(n.dataset.labels)):chromeWord(lang,n.dataset.t);n.setAttribute('aria-label',w);if(n.hasAttribute('title')||n.matches('button'))n.setAttribute('title',w)}
 if(n.dataset.texts){n.textContent=pick(JSON.parse(n.dataset.texts));n.dir='auto'}}
 const keep=n=>!mine(n)||n.closest('script,style,pre,code,textarea,[contenteditable],[translate=no],[data-texts]');
 if(root.createTreeWalker||root.ownerDocument?.createTreeWalker){const doc=root.createTreeWalker?root:root.ownerDocument,walk=doc.createTreeWalker(root.body??root,4);
  for(let t;(t=walk.nextNode());){const p=t.parentElement;if(!p||keep(p))continue;const w=sayWord(lang,t.nodeValue);if(w!==null&&w!==t.nodeValue)t.nodeValue=w}}
 for(const n of root.querySelectorAll(SAID.map(a=>'['+a+']').join(','))){if(keep(n)||n.dataset.t||n.dataset.labels)continue;for(const a of SAID){const v=n.getAttribute(a);if(v===null)continue;const w=sayWord(lang,v);if(w!==null&&w!==v)n.setAttribute(a,w)}}};
// 🌐 The site's parts around a chrome or a world follow a language: the door's foot says it, a door relabels its pull-down (its
// catalogue words and "(current)" in the language), and a page of its own hears ``ui-lang`` on document ({lang, word(key, …)}).
export function sayAround(lang,mine=()=>true){for(const f of document.querySelectorAll('.ui-door-foot'))if(mine(f))f.lang=lang;
 const words=JSON.stringify(Object.fromEntries(Object.entries(CHROME_TEXT).map(([k,row])=>[row[0],chromeWord(lang,k)])));
 for(const d of document.querySelectorAll('[data-ui-door]'))if(mine(d)){d.dataset.lang=lang;d.dataset.here=chromeWord(lang,'current');d.dataset.words=words;d.dispatchEvent(new CustomEvent('ui-lang'))}
 document.dispatchEvent(new CustomEvent('ui-lang',{detail:{lang,word:(key,...a)=>chromeWord(lang,key,...a)}}))}

if(typeof document!=="undefined")for(const n of document.querySelectorAll('.ui-world-head[data-words]'))addWords(JSON.parse(n.dataset.words),true);
/* A rotary dial over a range input (dial_html): drag around its centre, turn the wheel, or use the range's own keys. Value and events stay the input's. */
export function dialAngle(value,min,max){const span=max-min;const t=span>0?(Number(value)-min)/span:0;return -135+270*Math.min(1,Math.max(0,t))}
export function dialValue(angle,min,max,step){const t=(Math.min(135,Math.max(-135,angle))+135)/270,raw=min+t*(max-min),s=step>0?step:1;
 const v=min+Math.round((raw-min)/s)*s;return Math.min(max,Math.max(min,Number(v.toFixed(6))))}
export function bindDial(root=document){
 for(const dial of root.querySelectorAll("[data-ui-dial]")){const input=dial.querySelector('input[type="range"]');if(!input||dial.dataset.uiDialBound)continue;dial.dataset.uiDialBound="";
  const num=k=>Number(input[k])||0,paint=()=>dial.style.setProperty("--ui-dial-angle",dialAngle(input.value,num("min"),num("max"))+"deg");
  const turn=(x,y)=>{const r=dial.getBoundingClientRect(),a=Math.atan2(x-(r.left+r.width/2),(r.top+r.height/2)-y)*180/Math.PI;
   const v=dialValue(a,num("min"),num("max"),Number(input.step)||0);if(String(v)===input.value)return;input.value=v;input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))};
  dial.addEventListener("pointerdown",e=>{if(e.button)return;e.preventDefault();dial.setPointerCapture(e.pointerId);dial.dataset.uiDialDrag="";input.focus({preventScroll:true});turn(e.clientX,e.clientY)});
  dial.addEventListener("pointermove",e=>{if("uiDialDrag"in dial.dataset)turn(e.clientX,e.clientY)});
  for(const t of["pointerup","pointercancel","lostpointercapture"])dial.addEventListener(t,()=>{delete dial.dataset.uiDialDrag});
  dial.addEventListener("wheel",e=>{e.preventDefault();e.deltaY<0?input.stepUp():input.stepDown();input.dispatchEvent(new Event("input",{bubbles:true}));input.dispatchEvent(new Event("change",{bubbles:true}))},{passive:false});
  input.addEventListener("input",paint);paint()}}
if(typeof document!=="undefined")bindDial();
/* World: one page, a camera. Shots: scroll marks light up (data-lit). Map: drag, wheel and pinch move a camera; spots open a sheet. No page changes. */
const clamp=(v,lo,hi)=>Math.min(hi,Math.max(lo,v));
export function fitZoom(w,h,vw,vh){return Math.min(vw/w,vh/h)}
export function travelSeconds(x0,y0,x1,y1,speed){return Math.hypot(x1-x0,y1-y0)/speed}
export function clampFocus(fx,fy,z,w,h,vw,vh){const hw=vw/(2*z),hh=vh/(2*z);return[w>2*hw?clamp(fx,hw,w-hw):w/2,h>2*hh?clamp(fy,hh,h-hh):h/2]}
function bindShots(el){el.dataset.js="";const marks=[...el.querySelectorAll(".ui-shot-mark")];if(typeof IntersectionObserver==="undefined"){marks[0].dataset.lit="";return el}const io=new IntersectionObserver(es=>{for(const e of es){if(e.isIntersecting)e.target.dataset.lit="";else delete e.target.dataset.lit}},{root:el.querySelector(".ui-shots-scroll"),threshold:0.5});for(const m of marks)io.observe(m);return el}
// ⭐ the ★ of a place lists it in the header's ⭐ panel, on any floor. A row is known by its href.
function bindFavs(el,say,kept,save){const favs=el.querySelector('.ui-world-favs');if(!favs)return;const fav=new Set(),rows=()=>[...el.querySelectorAll('.ui-world-spots a')],key=a=>a.dataset.fav||a.getAttribute('href'),
 show=()=>{for(const a of rows()){const on=fav.has(key(a)),b=a.parentElement.querySelector('.ui-world-star');b.setAttribute('aria-pressed',String(on));b.textContent=on?'★':'☆'}
  favs.replaceChildren(...rows().filter(a=>fav.has(key(a))).map(a=>{const li=document.createElement('li'),b=document.createElement('button');b.type='button';b.className='ui-world-star';b.setAttribute('aria-pressed','true');b.dataset.t='star';b.textContent='★';li.append(a.cloneNode(true),b);return li}));say(favs)};
 el.addEventListener('click',e=>{const b=e.target.closest('.ui-world-star');if(!b)return;const h=key(b.parentElement.querySelector('a'));if(fav.has(h))fav.delete(h);else fav.add(h);show();save({fav:[...fav]})});
 for(const a of rows())if(Array.isArray(kept.fav)&&kept.fav.includes(key(a)))fav.add(key(a));if(fav.size)show()}
function bindMap(el){el.dataset.js="";const view=el.querySelector(".ui-world-view"),cam=el.querySelector(".ui-world-cam"),zmax=Number(el.dataset.zoomMax||4),pts=new Map();let fx=0,fy=0,z=1,moved=0,onFloor=()=>{};
// The floor and the category are radios (they work without JS): read the checked floor, tick a floor, or clear the category filter.
const shown=()=>el.querySelector('input[name$="-floor"]:checked'),radio=(kind,value)=>el.querySelector(`input[name$="-${kind}"][value="${value}"]`),
 allCategories=()=>{const all=radio('cat','');if(all)all.checked=true},
 setFloor=(value,notify)=>{const r=radio('floor',value);if(r){r.checked=true;const select=el.querySelector('.ui-world-goto');if(select)select.value=r.value;if(notify)r.dispatchEvent(new Event('change',{bubbles:true}))}};
const floor=()=>{const r=shown();return(r&&el.querySelector(`.ui-floor[data-floor="${r.value}"]`))||el.querySelector(".ui-floor")};
const size=()=>{const f=floor();return[Number(f.dataset.w),Number(f.dataset.h),view.clientWidth,view.clientHeight]};
// Reserve sheet space below the map too: the bottom-edge clamp must not undo the lift.
const sheetInset=()=>{const s=el.querySelector(".ui-sheet");return s&&el.querySelector(".ui-sheet-item[data-open]")?s.offsetHeight+16:0};
const zoomDial=el.querySelector('.ui-world-zoom input[type="range"]');
const apply=()=>{const[w,h,vw,vh]=size();if(!vw||!vh)return;z=clamp(z,fitZoom(w,h,vw,vh),zmax);[fx,fy]=clampFocus(fx,fy,z,w,h+sheetInset()/z,vw,vh);cam.style.setProperty("--fx",fx);cam.style.setProperty("--fy",fy);cam.style.setProperty("--z",z);
 if(zoomDial&&Math.abs(Number(zoomDial.value)-z)>.001){syncing=true;zoomDial.value=z.toFixed(2);zoomDial.dispatchEvent(new Event("input"));syncing=false}onFloor()};
// 🔍 the zoom dial (dial.js) turns the camera; the camera turns the dial back (syncing keeps the two from chasing each other across the clamp).
// 🫥 sets the opacity of the controls over the map (data-overlay).
let syncing=false;bindDial(el);zoomDial?.addEventListener("input",()=>{if(syncing)return;z=Number(zoomDial.value);apply()});
const alpha=el.querySelector("[data-alpha]"),setAlpha=v=>{v=Number(v);if(!(v>=.2&&v<=1))return;el.style.setProperty("--ui-overlay-alpha",v);if(alpha)alpha.value=v};
alpha?.addEventListener("input",()=>{setAlpha(alpha.value);save({alpha:Number(alpha.value)})});
const go=(x,y,zoom)=>{fx=x;fy=y;z=zoom;apply()};
const home=()=>{const[w,h,vw,vh]=size();go(w/2,h/2,vw&&vh?fitZoom(w,h,vw,vh):1)};
const confirmMove=el.dataset.move==='confirm';
if(confirmMove)for(const b of el.querySelectorAll('.ui-world-go'))b.hidden=false;
const open=id=>{for(const i of el.querySelectorAll(".ui-sheet-item"))i.toggleAttribute("data-open",i.id===id);for(const s of el.querySelectorAll(".ui-spot"))s.toggleAttribute("data-selected",Boolean(id)&&s.getAttribute("href")==="#"+id)};
// Side menus (☰ ⋯), the footer pulldown (door to door) and the arrows from the player to each listed spot.
const shut=bindMenus(el),goto=el.querySelector('.ui-world-goto'),rows='.ui-world-rows a';
// The spot the player stands by (the closest within 1.5 tiles) carries data-near: in the dots layer it alone shows its name.
const near=p=>{const f=floor(),t=(Number(f.dataset.tile)||16)*1.5;let best=null,bd=Infinity;for(const a of f.querySelectorAll(".ui-spot[data-x]")){const d=Math.max(Math.abs(Number(a.dataset.x)-p[0]),Math.abs(Number(a.dataset.y)-p[1]));if(d<=t&&d<bd){best=a;bd=d}}for(const a of f.querySelectorAll(".ui-spot[data-near]"))if(a!==best)a.removeAttribute("data-near");if(best&&!best.hasAttribute("data-near"))best.setAttribute("data-near","")};
const aim=p=>{near(p);for(const a of el.querySelectorAll(rows)){if(!a.offsetParent)continue;const out=a.querySelector('.ui-world-arrow'),f=floor(),g=a.dataset.floor===f.dataset.floor?direction(p,[Number(a.dataset.x),Number(a.dataset.y)],Number(f.dataset.tile)||16):'🛗';if(out&&out.textContent!==g)out.textContent=g}if(goto){const r=shown();if(r&&goto.value!==r.value)goto.value=r.value}if(el.hasAttribute('data-education'))el.dispatchEvent(new CustomEvent('world-move',{detail:p}))};
// While a sheet is open the camera aims below the player or the spot, so they stay in the view above the sheet.
const lift=()=>sheetInset()/(2*z);
let follow=false,lx,ly;const walk=bindPlayer(el,floor,p=>{if(follow&&(p[0]!==lx||p[1]!==ly)){lx=p[0];ly=p[1];go(p[0],p[1]+lift(),z)}aim(p)});
view.addEventListener('pointerdown',shut);
// ⭐ favourites, 🌐 language and 🏷️ the name layer are all a world's map keeps, as a small cache in this browser (one key per world; a world's
// 🧙 adventure keeps its own, ui-world-rpg:): the emoji you pick and the board messages you post stay in the page.
const slot='ui-world:'+el.id,[loadLocal,saveLocal]=stored(slot),unified=el.closest('[data-world-shell]');
const [readStars,saveStars]=stored('portfolio-world:favorites/1');
const load=()=>{const state=loadLocal(),all=unified&&readStars();
 if(!all)return state;
 if(Array.isArray(all[el.id]))return {...state,fav:all[el.id]};
 if(Array.isArray(state.fav))saveStars({[el.id]:state.fav});
 return state};
const save=patch=>{if(unified&&Array.isArray(patch.fav)){
 const {fav,...other}=patch;saveStars({[el.id]:fav});
 if(Object.keys(other).length)saveLocal(other);
 }else saveLocal(patch)};
// 🌐: aria-labels and tooltips in one of eleven languages (data-t names a catalogue word, data-labels carries a tool's own words).
let lang='ja';const sel=el.querySelector('[data-lang]'),
 say=root=>sayIn(root,lang),
 around=n=>!n.closest('[data-ui-world]')?.querySelector('[data-lang]'),   // the page around the scenes (the switcher, the way back, the site's foot) and a scene without a 🌐 of its own
 setLang=to=>{if(!CHROME_LANGS.includes(to))return;lang=to;el.lang=to;if(sel)sel.value=to;say(el);sayIn(document.body,to,around);sayAround(to,around)};
sel?.addEventListener('change',()=>{setLang(sel.value);save({lang})});
// 🎒 items collected from spots (kept in localStorage beside fav, lang, names, alpha).
const spotRows=()=>[...el.querySelectorAll('.ui-world-spots a')],bagList=el.querySelector('.ui-world-bag'),bag=new Set(),takeBtns=()=>[...el.querySelectorAll('.ui-sheet-item .ui-world-take')],
 showBag=()=>{for(const b of takeBtns()){const on=bag.has(b.dataset.itemId);b.setAttribute('aria-pressed',String(on));b.querySelector('.ui-world-take-mark').textContent=on?'✓':'＋'}
  window.dispatchEvent(new CustomEvent('world-bag-change'));
  el.dispatchEvent(new CustomEvent('world-bag-change'));
  if(!bagList)return;
  bagList.replaceChildren(...takeBtns().filter(b=>bag.has(b.dataset.itemId)).map(b=>{
   const id=b.dataset.itemId,src=spotRows().find(a=>a.getAttribute('href')==='#'+id),li=document.createElement('li');
   const a=src?src.cloneNode(true):document.createElement('a');
   if(!src){const sp=document.createElement('span');sp.className='ui-world-arrow';sp.setAttribute('aria-hidden','true');sp.textContent='📍';a.href='#'+id;a.append(sp,document.createTextNode(''))}
   a.lastChild.textContent=b.dataset.itemEmoji+' '+b.dataset.itemLabel;
   const rm=document.createElement('button');rm.type='button';rm.className='ui-world-bag-rm ui-world-take';rm.dataset.itemId=id;rm.setAttribute('aria-pressed','true');rm.dataset.t='take';rm.textContent='✕';
   li.append(a,rm);return li}));say(bagList)};
const takeItem=(id,on=!bag.has(id))=>{
 if(!takeBtns().some(b=>b.dataset.itemId===id))return false;
 if(!el.dispatchEvent(new CustomEvent('world-before-take',{cancelable:true,detail:{id,on}})))return false;
 if(on)bag.add(id);else bag.delete(id);showBag();save({bag:[...bag]});return true;};
if(bagList){for(const b of takeBtns())b.hidden=false;
 el.addEventListener('click',e=>{const b=e.target.closest('.ui-world-take');if(!b)return;takeItem(b.dataset.itemId)})}
const kept=load();
bindFavs(el,say,kept,save);
if(bagList){for(const b of takeBtns())if(Array.isArray(kept.bag)&&kept.bag.includes(b.dataset.itemId))bag.add(b.dataset.itemId);if(bag.size)showBag()}
if(typeof kept.lang==='string'&&kept.lang!=='ja')setLang(kept.lang);
// 🏷️ the name layer (names / dots / off) switches without a reload and is kept with the language.
const namesPick=el.querySelector('[data-names-pick]'),setNames=to=>{if(!['names','dots','off'].includes(to))return;el.dataset.names=to;if(namesPick)namesPick.value=to};
if(typeof kept.names==='string')setNames(kept.names);
if(typeof kept.alpha==='number')setAlpha(kept.alpha);
namesPick?.addEventListener('change',()=>{setNames(namesPick.value);save({names:namesPick.value})});
goto?.addEventListener('change',()=>setFloor(goto.value,true));
// Emoji picker: shown first (JS only); the choice replaces every floor's player emoji. Dragging the map stops the camera following.
const pick=el.querySelector('.ui-world-pick'),showPick=on=>{pick.hidden=!on;el.toggleAttribute('data-pick',on)},choose=g=>{for(const s of el.querySelectorAll('.ui-player span'))s.textContent=g;showPick(false);follow=true;view.focus({preventScroll:true})};
if(pick){showPick(true);pick.addEventListener('click',e=>{const b=e.target.closest('[data-emoji]');if(b)choose(b.dataset.emoji)});pick.querySelector('form').addEventListener('submit',e=>{e.preventDefault();const box=e.target.elements.emoji,g=cleanAvatar(box.value);if(g)choose(g);else{box.setCustomValidity(chromeWord(lang,'invalid'));box.reportValidity()}});pick.querySelector('input').addEventListener('input',e=>e.target.setCustomValidity(''));el.querySelector('[data-pick-open]')?.addEventListener('click',()=>showPick(true))}
// ask(glyph,choices,t): the world's one dialog for choosing or confirming. Icons in, the picked value out (a promise; null = ✖️, Esc or a tap outside).
// A choice is {glyph,t,value} with t naming a catalogue word; el.ask lets the page that embeds the world call it too.
let asking=null;
const ask=(glyph,choices,t)=>new Promise(done=>{asking?.(null);const box=document.createElement('div'),card=document.createElement('div'),head=document.createElement('h3'),grid=document.createElement('div');
 box.className='ui-world-pick ui-world-ask';card.setAttribute('role','dialog');card.setAttribute('aria-modal','true');if(t)card.dataset.t=t;
 head.setAttribute('aria-hidden','true');head.textContent=glyph;grid.className='ui-world-pick-grid';
 const end=v=>{asking=null;box.remove();el.removeAttribute('data-ask');view.focus({preventScroll:true});done(v)};
 for(const c of[...choices,{glyph:'✖️',t:'close',value:null}]){const b=document.createElement('button');b.type='button';b.textContent=c.glyph;b.dataset.t=c.t;b.addEventListener('click',()=>end(c.value));grid.append(b)}
 box.addEventListener('click',e=>{if(e.target===box)end(null)});box.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();end(null)}});
 card.append(head,grid);box.append(card);(pick?pick.parentElement:view.parentElement).append(box);say(box);el.setAttribute('data-ask','');asking=end;grid.querySelector('button').focus()});
el.ask=ask;
// 🖼️📷 a floor marked real can show a photo you pick or your camera behind its props. It is only shown (an object URL or a camera stream on an element of this page):
// never drawn, read back, stored or sent. 🧹, leaving the floor (camera) or closing the page lets it go.
const realBtn=el.querySelector('[data-real]'),file=realBtn&&document.createElement('input');
let back=null,lastFloor=null;
const unback=()=>{if(!back)return;back.stop();back.node.remove();back.floor.removeAttribute('data-backdrop');back=null},
 backdrop=(node,stop,live)=>{unback();const f=floor();node.className='ui-real';node.setAttribute('aria-hidden','true');f.prepend(node);f.setAttribute('data-backdrop','');back={node,stop,live,floor:f}},
 syncReal=()=>{const f=floor();if(f===lastFloor)return;lastFloor=f;if(realBtn)realBtn.hidden=!f.hasAttribute('data-real');if(back&&back.live&&back.floor!==f)unback()},
 camera=async()=>{try{const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false}),v=document.createElement('video');v.muted=true;v.autoplay=true;v.playsInline=true;v.srcObject=stream;
  backdrop(v,()=>{for(const t of stream.getTracks())t.stop();v.srcObject=null},true);v.play?.().catch(()=>{})}catch(e){ask('⚠️',[],'unavailable')}};
if(file){file.type='file';file.accept='image/*';file.hidden=true;el.append(file);
 file.addEventListener('change',()=>{const f=file.files[0];file.value='';if(!f||!f.type.startsWith('image/'))return;const url=URL.createObjectURL(f),img=new Image();img.alt='';img.draggable=false;img.src=url;backdrop(img,()=>URL.revokeObjectURL(url),false)})}
realBtn?.addEventListener('click',()=>{shut();ask('🖼️📷',[{glyph:'📷',t:'camera',value:'camera'},{glyph:'🖼️',t:'photo',value:'photo'},...(back?[{glyph:'🧹',t:'clear',value:'clear'}]:[])],'backdrop').then(v=>{if(v==='camera')camera();else if(v==='photo')file.click();else if(v==='clear')unback()})});
addEventListener('pagehide',unback);onFloor=syncReal;syncReal();
el.querySelector('[data-me]')?.addEventListener('click',()=>{const p=walk.where?.();if(p){follow=true;lx=ly=undefined;go(p[0],p[1],Math.max(z,2))}});

// A world's board also takes the lines a visitor posts (kept in the page) and, opted in, the shared section.
const board=el.querySelector(".ui-board");if(board){const{tick,clockNow}=bindBoard(board);bindIssueBulletin(board.querySelector(".ui-board-shared"));const form=board.querySelector(".ui-board-post");if(form){
const run=board.querySelector(".ui-board-run"),items=[...run.querySelectorAll(".ui-board-item")],base=items.slice(0,items.length/2).map(n=>n.cloneNode(true)),baseChars=Number(board.dataset.chars),notes=[];
form.addEventListener("submit",e=>{e.preventDefault();const input=form.elements.message,text=cleanMessage(input.value);if(!text)return;input.value="";notes.unshift({text,at:clockNow().clock.slice(0,5)});notes.splice(5);run.replaceChildren();
for(const hidden of [false,true]){for(const note of notes){const span=document.createElement("span");span.className="ui-board-item ui-board-note";if(hidden)span.setAttribute("aria-hidden","true");const stamp=document.createElement("span");stamp.className="ui-board-stamp";stamp.textContent=note.at;span.append(stamp,document.createTextNode(" "+note.text));run.append(span)}for(const item of base){const copy=item.cloneNode(true);if(hidden)copy.setAttribute("aria-hidden","true");run.append(copy)}}
const chars=baseChars+notes.reduce((n,note)=>n+[...note.text].length+6,0);board.dataset.chars=chars;run.style.animationDuration=boardSeconds(chars)+"s";tick()})}}
// 🏠 asks first (the shared dialog: 🏠 goes, ✖️ stays): home resets the floor, the filter and the sheet.
const goHome=()=>{shut();close();follow=false;allCategories();setFloor(el.querySelector('input[name$="-floor"]')?.value,true);home()};
el.querySelector('[data-home]')?.addEventListener('click',e=>{e.preventDefault();shut();ask('🏠❓',[{glyph:'🏠',t:'home',value:true}],'home').then(v=>{if(v)goHome()})});
const close=()=>{
 const hadSheet=!!el.querySelector(".ui-sheet-item[data-open]");open(null);
 // Removing the sheet changes the camera clamp. Settle it before the next marker click.
 if(hadSheet)cam.style.transition="none";
 apply();
 if(hadSheet){cam.getBoundingClientRect();cam.style.removeProperty("transition")}
 if([...el.querySelectorAll(".ui-sheet-item")].some(i=>"#"+i.id===location.hash))history.replaceState(null,"",location.pathname+location.search+(unified?.dataset.worldRoute?'#'+unified.dataset.worldRoute:''))};
const focusSpot=a=>{allCategories();setFloor(a.closest(".ui-floor").dataset.floor);const zoom=Math.max(z,2);go(Number(a.dataset.x),Number(a.dataset.y)+lift()*z/zoom,zoom)};
view.addEventListener("pointerdown",e=>{if(e.button!==0)return;pts.set(e.pointerId,[e.clientX,e.clientY]);if(pts.size===1)moved=0;else moved=9;el.dataset.drag=""});
view.addEventListener("pointermove",e=>{const p=pts.get(e.pointerId);if(!p)return;if(pts.size===1){const dx=e.clientX-p[0],dy=e.clientY-p[1];moved+=Math.abs(dx)+Math.abs(dy);if(moved>8){follow=false;if(!view.hasPointerCapture(e.pointerId))view.setPointerCapture(e.pointerId)}fx-=dx/z;fy-=dy/z;apply()}else if(pts.size===2){const q=[...pts].find(([id])=>id!==e.pointerId)[1],d0=Math.hypot(p[0]-q[0],p[1]-q[1]),d1=Math.hypot(e.clientX-q[0],e.clientY-q[1]);moved+=9;if(d0)z*=d1/d0;apply()}p[0]=e.clientX;p[1]=e.clientY});
const end=e=>{const tapping=pts.has(e.pointerId)&&pts.size===1&&moved<=8&&e.type==="pointerup"&&view.contains(e.target)&&!e.target.closest("a,button,input,[data-fire-id]");pts.delete(e.pointerId);if(!pts.size)delete el.dataset.drag;if(tapping&&walk&&!confirmMove){const f=floor(),r=f.getBoundingClientRect();walk((e.clientX-r.left)*Number(f.dataset.w)/r.width,(e.clientY-r.top)*Number(f.dataset.h)/r.height)}};
addEventListener("pointerup",end);addEventListener("pointercancel",end);view.addEventListener("lostpointercapture",end);
view.addEventListener("wheel",e=>{e.preventDefault();z*=e.deltaY<0?1.1:1/1.1;apply()},{passive:false});
el.addEventListener("click",e=>{const g=e.target.closest(".ui-world-go");if(g){e.preventDefault();shut();close();setFloor(g.dataset.goFloor,true);follow=true;lx=ly=undefined;walk(Number(g.dataset.goX),Number(g.dataset.goY));return}const l=e.target.closest(".ui-world-rows a"),a=l?[...el.querySelectorAll(".ui-spot")].find(s=>s.getAttribute("href")===l.getAttribute("href")):e.target.closest(".ui-spot,.ui-actor");if(e.target.closest(".ui-world-rows a,[data-me],[data-pick-open]"))shut();if(a){e.preventDefault();if(l)moved=0;if(e.detail!==0&&moved>8){moved=0;return}const id=a.getAttribute("href").slice(1);if(!l){const sg=a.dataset.sign!==undefined,two=a.dataset.flip;if(sg||two!==undefined){if(a.dataset.own===undefined)a.dataset.own=a.textContent;const cur=a.dataset.show||(sg?"":"label"),next=sg?(cur===""?"label":cur==="label"&&two?"flip":""):(cur==="label"?"flip":"label");if(next)a.dataset.show=next;else delete a.dataset.show;a.textContent=next==="flip"?two:a.dataset.own}}open(id);history.replaceState(null,"","#"+id);if(unified)unified.dispatchEvent(new Event("world-location"));if(a.dataset.x!==undefined){focusSpot(a);if(!confirmMove)walk(Number(a.dataset.x),Number(a.dataset.y))}}else if(e.target.closest(".ui-sheet-close")){e.preventDefault();close()}});
const KEYS={ArrowUp:[0,-1],w:[0,-1],ArrowDown:[0,1],s:[0,1],ArrowLeft:[-1,0],a:[-1,0],ArrowRight:[1,0],d:[1,0]};
el.addEventListener("keydown",e=>{if(e.key==="Escape"){close();shut()}const k=KEYS[e.key.length>1?e.key:e.key.toLowerCase()];if(k&&walk.step&&!(e.altKey||e.ctrlKey||e.metaKey)&&!e.target.closest("input,textarea,select,button,a")&&!el.hasAttribute("data-pick")&&!el.hasAttribute("data-ask")&&walk.step(...k))e.preventDefault()});
el.addEventListener("change",e=>{if(e.target.name&&e.target.name.endsWith("-floor"))home()});
if(typeof ResizeObserver!=="undefined")new ResizeObserver(apply).observe(view);
const fromHash=()=>{const hash=location.hash.slice(1),a=hash&&el.querySelector(`.ui-spot[href="#${CSS.escape(hash)}"],.ui-actor[href="#${CSS.escape(hash)}"]`);if(a){open(hash);if(a.dataset.x!==undefined)focusSpot(a)}else open(null)};
addEventListener("hashchange",fromHash);home();fromHash();
// Behaviors consume the same controller instead of copying the camera, movement or inventory.
el.world={floor,where:()=>walk.where?.(),load,save,close,
 open(id){shut();open(id);const mark=[...el.querySelectorAll('.ui-spot,.ui-actor')].find(a=>a.getAttribute('href')==='#'+id);if(mark?.dataset.x!==undefined)focusSpot(mark);history.replaceState(null,'','#'+id);if(unified)unified.dispatchEvent(new Event('world-location'));},
 bag:{has:id=>bag.has(id),take:takeItem}};
return el}
export function bindWorlds(root=document){return[...root.querySelectorAll("[data-ui-world]")].map(el=>el.hasAttribute("data-js")?el:el.dataset.uiWorld==="shots"?bindShots(el):bindMap(el))}
globalThis.webUiWorld={fitZoom,clampFocus,travelSeconds,minutesUntil,boardClock,boardSeconds,bindBoard,gaugeState,gaugeCells,clockLabel,utcOffsetLabel,zoneOffset,cleanMessage,motionWalk,motionSample,motionRoute,routeSample,gridPath,gridRoute,direction,cleanAvatar,bindWorlds};
bindWorlds();
