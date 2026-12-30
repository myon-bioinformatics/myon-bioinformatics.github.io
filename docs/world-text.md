# 🌐 ワールドの文言

ワールドの chrome（ヘッダー・サイド・フッターと場面のボタン）の、ワールド自身の言葉です。
画面にはアイコンが出て、ここに書いた言葉は `aria-label` とツールチップになります。
🌐 で選ぶ11言語（`ja`・`en`・`fr`・`es`・`pt`・`ar`・`zh`・`ru`・`id`・`de`・`sw`）の順に、
1行が1つの言葉（`key`）です。ページ自身の言葉は `ja` で、🌐 を切り替えるまでマークアップに残ります。

道具ページの chrome と共通の言葉（🏠 ⭐ ⚙️ 🌐 🗒️ ⋯、🫧 🚪 📦、「あとN分」）は
PySaiyanWeBoo のカタログ（`chrome_word`）が正本で、ここには書きません。
`ownHome`・`ownSettings` は、サイトのヘッダーの 🏠 ⚙️ と並ぶ画面（`embedded`）でのワールド自身の 🛖 🕹️ です。
言葉を直す・足すときはこの表だけを直します。`scripts/world.py` の `world_text` が読み、
形（キーの重複なし、全言語そろっていること）を確かめて `WORLD_TEXT` になります。

```toon
text[71]{key,ja,en,fr,es,pt,ar,zh,ru,id,de,sw}:
  avatar,絵文字を変える,Change emoji,Changer d'emoji,Cambiar emoji,Mudar emoji,تغيير الرمز التعبيري,更换表情,Сменить эмодзи,Ganti emoji,Emoji ändern,Badilisha emoji
  zoom,ズーム（回して拡大・縮小）,Zoom (turn to zoom in or out),Zoom (tournez pour agrandir ou réduire),Zoom (gira para acercar o alejar),Zoom (gire para aproximar ou afastar),التكبير (أدر للتكبير أو التصغير),缩放（旋转以放大或缩小）,"Масштаб (поверните, чтобы приблизить или отдалить)",Zum (putar untuk memperbesar atau memperkecil),Zoom (drehen zum Vergrößern oder Verkleinern),Kuza (zungusha kukuza au kupunguza)
  overlay,地図の上の操作類の透け具合,How see-through the controls over the map are,Transparence des commandes sur la carte,Transparencia de los controles sobre el mapa,Transparência dos controles sobre o mapa,شفافية عناصر التحكم فوق الخريطة,地图上控件的透明度,Прозрачность элементов управления над картой,Transparansi kontrol di atas peta,Durchsichtigkeit der Bedienelemente über der Karte,Uwazi wa vidhibiti juu ya ramani
  names,"名前の層: 🏷️ 名前 / ● 点（近く・指先で名前） / ✖️ 点だけ","Name layer: 🏷️ names / ● dots (names near you or under the pointer) / ✖️ dots only","Couche des noms : 🏷️ noms / ● points (noms près de vous ou sous le pointeur) / ✖️ points seulement","Capa de nombres: 🏷️ nombres / ● puntos (nombres cerca de ti o bajo el puntero) / ✖️ solo puntos","Camada de nomes: 🏷️ nomes / ● pontos (nomes perto de você ou sob o ponteiro) / ✖️ só pontos","طبقة الأسماء: 🏷️ أسماء / ● نقاط (الأسماء قربك أو تحت المؤشر) / ✖️ نقاط فقط",名称层：🏷️ 名称 / ● 圆点（靠近或指向时显示名称） / ✖️ 仅圆点,"Слой имён: 🏷️ имена / ● точки (имена рядом или под указателем) / ✖️ только точки","Lapisan nama: 🏷️ nama / ● titik (nama di dekatmu atau di bawah penunjuk) / ✖️ titik saja","Namensebene: 🏷️ Namen / ● Punkte (Namen nahe bei dir oder unter dem Zeiger) / ✖️ nur Punkte","Tabaka ya majina: 🏷️ majina / ● nukta (majina karibu nawe au chini ya kielekezi) / ✖️ nukta tu"
  me,自分の場所,Find me,Où suis-je,Mi ubicación,Minha posição,موقعي,我的位置,Где я,Posisi saya,Mein Standort,Nilipo
  walk,ここへ歩く,Walk here,Aller ici,Caminar aquí,Caminhar até aqui,امشِ إلى هنا,走到这里,Идти сюда,Jalan ke sini,Hierhin gehen,Tembea hapa
  floor,フロアを移動,Go to floor,Aller à l'étage,Ir a la planta,Ir para o andar,الانتقال إلى طابق,前往楼层,Перейти на этаж,Pindah lantai,Zur Etage,Nenda ghorofa
  move,移動,Move,Déplacer,Mover,Mover,تحرك,移动,Движение,Gerak,Bewegen,Sogea
  left,左へ,Left,Gauche,Izquierda,Esquerda,يسار,左,Влево,Kiri,Links,Kushoto
  right,右へ,Right,Droite,Derecha,Direita,يمين,右,Вправо,Kanan,Rechts,Kulia
  pick,あなたの絵文字をえらんでください,Pick your emoji,Choisissez votre emoji,Elige tu emoji,Escolha seu emoji,اختر رمزك التعبيري,选择你的表情,Выберите свой эмодзи,Pilih emojimu,Wähle dein Emoji,Chagua emoji yako
  other,ほかの絵文字・文字（16文字まで）,Another emoji or text (up to 16 characters),Autre emoji ou texte (16 caractères max),Otro emoji o texto (hasta 16 caracteres),Outro emoji ou texto (até 16 caracteres),رمز أو نص آخر (حتى 16 حرفًا),其他表情或文字（最多16个）,Другой эмодзи или текст (до 16 символов),Emoji atau teks lain (maks. 16 karakter),Anderes Emoji oder Text (bis 16 Zeichen),Emoji au maandishi mengine (hadi herufi 16)
  ok,これにする,Use this,Choisir,Usar este,Usar este,استخدم هذا,就用这个,Выбрать,Pakai ini,Nehmen,Tumia hii
  invalid,1〜16文字の絵文字か文字を入力してください,Enter 1 to 16 emoji or characters,Saisissez 1 à 16 emoji ou caractères,Escribe de 1 a 16 emoji o caracteres,Digite de 1 a 16 emoji ou caracteres,أدخل من 1 إلى 16 رمزًا أو حرفًا,请输入1到16个表情或文字,Введите от 1 до 16 эмодзи или символов,Masukkan 1 sampai 16 emoji atau karakter,Gib 1 bis 16 Emoji oder Zeichen ein,Weka emoji au herufi 1 hadi 16
  backdrop,写真かカメラをうしろに映す,Show a photo or the camera behind,Afficher une photo ou la caméra derrière,Mostrar una foto o la cámara detrás,Mostrar uma foto ou a câmera atrás,عرض صورة أو الكاميرا في الخلفية,在背后显示照片或相机,Показать фото или камеру на фоне,Tampilkan foto atau kamera di belakang,Foto oder Kamera dahinter zeigen,Onyesha picha au kamera nyuma
  camera,カメラ,Camera,Caméra,Cámara,Câmera,الكاميرا,相机,Камера,Kamera,Kamera,Kamera
  photo,写真をえらぶ,Choose a photo,Choisir une photo,Elegir una foto,Escolher uma foto,اختر صورة,选择照片,Выбрать фото,Pilih foto,Foto wählen,Chagua picha
  clear,もとにもどす,Clear it,Effacer,Quitar,Remover,مسح,清除,Убрать,Hapus,Entfernen,Ondoa
  unavailable,つかえません（許可かカメラを確認）,Not available (check permission or camera),Indisponible (vérifiez l'autorisation ou la caméra),No disponible (revisa el permiso o la cámara),Indisponível (verifique a permissão ou a câmera),غير متاح (تحقق من الإذن أو الكاميرا),无法使用（请检查权限或相机）,Недоступно (проверьте разрешение или камеру),Tidak tersedia (periksa izin atau kamera),Nicht verfügbar (Berechtigung oder Kamera prüfen),Haipatikani (angalia ruhusa au kamera)
  bag,どうぐ,Bag,Sac,Bolsa,Bolsa,الحقيبة,道具,Сумка,Tas,Tasche,Mkoba
  take,どうぐに出し入れする,Add or remove item,Ajouter ou retirer l'objet,Añadir o quitar objeto,Adicionar ou remover item,إضافة أو إزالة أداة,放入或取出道具,Добавить или убрать предмет,Tambah atau hapus barang,Gegenstand hinzufügen oder entfernen,Ongeza au ondoa kifaa
  self,自分,Me,Moi,Yo,Eu,أنا,我,Я,Saya,Ich,Mimi
  world,ワールド,World,Monde,Mundo,Mundo,العالم,世界,Мир,Dunia,Welt,Ulimwengu
  spaces,空間一覧,Spaces,Espaces,Espacios,Espaços,المساحات,空间列表,Пространства,Ruang,Räume,Nafasi
  adventure,冒険ステータス,Adventure status,Statut d'aventure,Estado de la aventura,Status da aventura,حالة المغامرة,冒险状态,Статус приключения,Status petualangan,Abenteuerstatus,Hali ya safari
  notebook,冒険手帳（クエスト・実績・図鑑）,"Adventure notebook (quests, achievements, field guide)","Carnet d'aventure (quêtes, succès, bestiaire)","Cuaderno de aventura (misiones, logros, guía)","Caderno de aventura (missões, conquistas, guia)",دفتر المغامرة (المهام والإنجازات والدليل),冒险手册（任务、成就、图鉴）,"Дневник приключений (квесты, достижения, справочник)","Buku petualangan (misi, pencapaian, ensiklopedia)","Abenteuerbuch (Quests, Erfolge, Lexikon)","Daftari la safari (kazi, mafanikio, viumbe)"
  dragonCare,竜の育成手帳,Dragon care notebook,Carnet d'élevage des dragons,Cuaderno de crianza de dragones,Caderno de criação de dragões,دفتر تربية التنانين,龙的饲养手册,Дневник ухода за драконами,Buku pemeliharaan naga,Drachenzuchtheft,Daftari la kulea majoka
  hunt,この周辺で魔物をさがす,Look for monsters nearby,Chercher des monstres alentour,Buscar monstruos cerca,Procurar monstros por perto,ابحث عن الوحوش القريبة,在附近寻找怪物,Искать монстров рядом,Cari monster di sekitar,Monster in der Nähe suchen,Tafuta majini karibu
  rescueStatus,パリ消防ヒーローステータス,Paris firefighter status,Statut du pompier de Paris,Estado del bombero de París,Estado do bombeiro de Paris,حالة إطفائي باريس,巴黎消防员状态,Статус пожарного Парижа,Status pemadam Paris,Status der Pariser Feuerwehrfigur,Hali ya zimamoto wa Paris
  rescueJournal,ヒーロー手帳（ミッション・勲章・装備・緑化）,"Firefighter journal (missions, medals, gear, greening)","Carnet du pompier (missions, médailles, équipement, végétalisation)","Cuaderno del bombero (misiones, medallas, equipo, vegetación)","Diário do bombeiro (missões, medalhas, equipamentos, arborização)",دفتر الإطفائي (المهام والأوسمة والمعدات والتخضير),消防员手册（任务、勋章、装备、绿化）,"Дневник пожарного (задания, медали, снаряжение, озеленение)","Jurnal pemadam (misi, medali, perlengkapan, penghijauan)","Feuerwehrtagebuch (Einsätze, Orden, Ausrüstung, Begrünung)","Daftari la zimamoto (misheni, medali, vifaa, upandaji mimea)"
  rescueRadar,一番近い火災現場へ出動する,Go to the nearest fire,Intervenir sur le feu le plus proche,Ir al incendio más cercano,Ir ao incêndio mais próximo,اتجه إلى أقرب حريق,前往最近的火灾现场,Выехать к ближайшему пожару,Menuju kebakaran terdekat,Zum nächsten Brand ausrücken,Nenda kwenye moto ulio karibu zaidi
  detectiveStatus,浪速探偵ステータス,Osaka detective status,Statut du détective d’Osaka,Estado del detective de Osaka,Estado do detetive de Osaka,حالة محقق أوساكا,大阪侦探状态,Статус детектива Осаки,Status detektif Osaka,Status des Osaka-Detektivs,Hali ya mpelelezi wa Osaka
  detectiveJournal,浪速探偵手帳（事件ファイル・バッジ・どうぐ・緑化）,Osaka detective journal,Carnet du détective d’Osaka,Cuaderno del detective de Osaka,Diário do detetive de Osaka,دفتر محقق أوساكا,大阪侦探手册,Дневник детектива Осаки,Jurnal detektif Osaka,Tagebuch des Osaka-Detektivs,Daftari la mpelelezi wa Osaka
  detectiveRadar,一番近い謎・事件現場へ急行する,Go to the nearest case,Aller vers l’affaire la plus proche,Ir al caso más cercano,Ir ao caso mais próximo,انتقل إلى أقرب قضية,前往最近的案件现场,Перейти к ближайшему делу,Menuju kasus terdekat,Zum nächsten Fall gehen,Nenda kwenye kesi iliyo karibu zaidi
  cat,散歩猫,Strolling cat,Chat en balade,Gato paseando,Gato passeando,قطة تتنزه,散步的猫,Гуляющий кот,Kucing jalan-jalan,Spazierkatze,Paka anayetembea
  watchdog,村の番犬,Village watchdog,Chien de garde du village,Perro guardián del pueblo,Cão de guarda da vila,كلب حراسة القرية,村里的看门狗,Сторожевой пёс деревни,Anjing penjaga desa,Dorfwachhund,Mbwa mlinzi wa kijiji
  pigeon,伝令バト,Messenger pigeon,Pigeon messager,Paloma mensajera,Pombo-correio,حمامة زاجلة,信鸽,Почтовый голубь,Merpati pos,Brieftaube,Njiwa mjumbe
  child,こども,Child,Enfant,Niño,Criança,طفل,孩子,Ребёнок,Anak,Kind,Mtoto
  dog,いぬ,Dog,Chien,Perro,Cão,كلب,狗,Собака,Anjing,Hund,Mbwa
  bird,とり,Bird,Oiseau,Pájaro,Pássaro,طائر,鸟,Птица,Burung,Vogel,Ndege
  pet,ドラゴンをなでる,Pet the dragon,Caresser le dragon,Acariciar al dragón,Acariciar o dragão,داعب التنين,抚摸龙,Погладить дракона,Elus naga,Den Drachen streicheln,Mpapase joka
  fill,背景の塗りつぶし,Background fill,Remplissage du fond,Relleno del fondo,Preenchimento do fundo,تعبئة الخلفية,背景填充,Заливка фона,Isi latar,Hintergrundfüllung,Ujazo wa mandhari
  talk,会話,Dialogue,Dialogue,Diálogo,Diálogo,حوار,对话,Диалог,Dialog,Dialog,Mazungumzo
  ask,何を聞いてみる？,What will you ask?,Que voulez-vous demander ?,¿Qué quieres preguntar?,O que você quer perguntar?,ماذا تريد أن تسأل؟,想问什么？,О чём спросить?,Mau tanya apa?,Was möchtest du fragen?,Ungependa kuuliza nini?
  scroll,竜の巻物,Dragon scroll,Parchemin du dragon,Pergamino del dragón,Pergaminho do dragão,لفيفة التنين,龙之卷轴,Свиток дракона,Gulungan naga,Drachenschriftrolle,Hati-kunjo ya joka
  tools,道具,Tools,Outils,Herramientas,Ferramentas,أدوات,工具,Инструменты,Alat,Werkzeuge,Zana
  guide,攻略ガイド,Strategy guide,Guide stratégique,Guía de estrategia,Guia de estratégia,دليل الاستراتيجية,攻略指南,Руководство,Panduan strategi,Lösungshilfe,Mwongozo wa mbinu
  nothing,まだありません,Nothing yet,Rien pour l'instant,Nada todavía,Nada ainda,لا شيء بعد,还没有,Пока ничего,Belum ada,Noch nichts,Bado hakuna
  effect,効果,Effect,Effet,Efecto,Efeito,التأثير,效果,Эффект,Efek,Wirkung,Athari
  village,村,Village,Village,Pueblo,Vila,القرية,村庄,Деревня,Desa,Dorf,Kijiji
  tokyo,パラレル東京,Parallel Tokyo,Tokyo parallèle,Tokio paralelo,Tóquio paralela,طوكيو الموازية,平行东京,Параллельный Токио,Tokyo Paralel,Paralleles Tokio,Tokyo sambamba
  meadow,草原,Meadow,Prairie,Pradera,Prado,المرج,草原,Луг,Padang rumput,Wiese,Uwanda
  forest,森,Forest,Forêt,Bosque,Floresta,الغابة,森林,Лес,Hutan,Wald,Msitu
  mountain,山,Mountain,Montagne,Montaña,Montanha,الجبل,山,Гора,Gunung,Berg,Mlima
  desert,砂漠,Desert,Désert,Desierto,Deserto,الصحراء,沙漠,Пустыня,Gurun,Wüste,Jangwa
  seaside,海辺,Seaside,Bord de mer,Costa,Beira-mar,الساحل,海边,Побережье,Pantai,Küste,Pwani
  castle_town,城下町,Castle town,Ville du château,Ciudad del castillo,Cidade do castelo,بلدة القلعة,城下町,Город у замка,Kota kastil,Burgstadt,Mji wa ngome
  classroom,教室,Classroom,Salle de classe,Aula,Sala de aula,الفصل,教室,Класс,Ruang kelas,Klassenzimmer,Darasa
  schoolyard,校庭,Schoolyard,Cour d'école,Patio,Pátio,ساحة المدرسة,操场,Школьный двор,Halaman sekolah,Schulhof,Uwanja wa shule
  science_room,理科室,Science room,Salle de sciences,Laboratorio de ciencias,Sala de ciências,غرفة العلوم,理科教室,Кабинет естествознания,Ruang sains,Naturkunderaum,Chumba cha sayansi
  library,図書室,Library,Bibliothèque,Biblioteca,Biblioteca,المكتبة,图书室,Библиотека,Perpustakaan,Bibliothek,Maktaba
  computer_room,情報実習室,Computer room,Salle informatique,Aula de informática,Sala de informática,غرفة الحاسوب,计算机教室,Компьютерный класс,Ruang komputer,Computerraum,Chumba cha kompyuta
  holy_nagoya,聖地ナゴヤ,Holy Nagoya,"Nagoya, terre sacrée",Nagoya sagrada,Nagoya sagrada,ناغويا المقدسة,圣地名古屋,Священная Нагоя,Nagoya Suci,Heiliges Nagoya,Nagoya Takatifu
  nagoya_walk,名古屋の街歩き,Nagoya city walk,Balade à Nagoya,Paseo por Nagoya,Passeio por Nagoya,جولة في ناغويا,名古屋街头漫步,Прогулка по Нагое,Jalan-jalan di Nagoya,Stadtbummel in Nagoya,Matembezi ya Nagoya
  real_space,実空間×仮想,Real × virtual,Réel × virtuel,Real × virtual,Real × virtual,الواقع × الافتراضي,实景×虚拟,Реальность × виртуальность,Nyata × virtual,Real × virtuell,Halisi × pepe
  progress,学習手帳,Study log,Carnet d'étude,Cuaderno de estudio,Caderno de estudo,دفتر التعلم,学习手册,Дневник обучения,Catatan belajar,Lernheft,Daftari la masomo
  next,つぎへ,Next,Suivant,Siguiente,Próximo,التالي,下一句,Далее,Lanjut,Weiter,Inayofuata
  open_chest,宝箱をあける,Open chest,Ouvrir le coffre,Abrir el cofre,Abrir o baú,فتح الصندوق,打开宝箱,Открыть сундук,Buka peti,Truhe öffnen,Fungua sanduku
  quiz,クイズ,Quiz,Quiz,Cuestionario,Quiz,اختبار,问答,Викторина,Kuis,Quiz,Jaribio
  ownHome,このワールドのホーム,This world's home,Accueil de ce monde,Inicio de este mundo,Início deste mundo,بداية هذا العالم,本世界的首页,Начало этого мира,Beranda dunia ini,Start dieser Welt,Mwanzo wa ulimwengu huu
  ownSettings,このワールドの設定,This world's settings,Réglages de ce monde,Ajustes de este mundo,Configurações deste mundo,إعدادات هذا العالم,本世界的设置,Настройки этого мира,Pengaturan dunia ini,Einstellungen dieser Welt,Mipangilio ya ulimwengu huu
```

## 📜 会話の知識と探索の巻物

「もっと話す」がたどる関係と、探索の巻物の決まりです。`scripts/world_shell.py` の `dialogue_graph` が読みます。

- `terms` は呼び名（`aliases` は空白区切り）。並びは冒険に残る話題の番号なので、足すときは末尾へ。
- `relations` は関係と、その両側に来てよい `type`。
- `facts` の `text` が空なら `scroll` から作る説明、村人の id ならその人の `topic` の答え。`evidence` はその事実を書いた原稿で、空ならこの原稿です。

```toon
scroll:
  id: meadow-drop-scroll
  label: 探索の巻物
  reusable: true
  field:
    context: 移動中
    aliases: 移動 探索中 非戦闘
    target: 未取得のどうぐ
    radius_tiles: 6
    duration_seconds: 3
  battle:
    context: 戦闘中
    aliases: 戦闘 バトル
    target: やくそう
    item_id: meadow-drop-herb
    chance_percent: 30
    quantity: 1
    uses_turn: true
guide:
  tactics[3]: 巻物を持っていて薬草を補充したいとき、次が通常攻撃でHPに余裕があれば、薬草を探す手があります。,次が強攻撃なら、まずぼうぎょを優先します。,次の攻撃が分からなければ、敵の予告や「💡 ヒント」を確認します。
  links[1]{label,href}:
    攻略判断の検証例（GitHub）,"https://github.com/myon-bioinformatics/OnTautoLogy/pull/72"
terms[16]{name,type,aliases}:
  昼ヶ丘,場所,ヒルガオカ
  サツマイモ,道具,さつまいも おいも いも 🍠
  ドラゴン,住人,竜 りゅう 🐉
  木の看板,目印,看板 nogard
  リバースロンドン,場所,ロンドン London
  癒しの水,道具,いやしの水 マナのしずく
  火,地形,炎 🔥
  パリ,場所,Paris
  MP,能力,魔力
  設定,道具,⚙️ 歯車 セーブ
  復活の呪文,形式,呪文 じゅもん
  竜の巻物,道具,竜のまきもの
  探索の巻物,道具,探索のまきもの
  敵,相手,魔物
  未取得のどうぐ,道具,未取得のアイテム
  やくそう,道具,薬草
relations[10]{relation,from,to}:
  産物,場所,道具
  好物,住人,道具
  現れる,住人,目印
  所在地,目印 地形,場所
  消す,道具,地形
  回復,道具,能力
  保存形式,道具,形式
  発見対象,道具,道具
  呼べる,道具,住人
  攻撃対象,道具,相手
facts[12]{source,relation,target,text,evidence}:
  竜の巻物,呼べる,ドラゴン,ロンドンで初めてドラゴンをなでると竜の巻物を受け取る。旅先でも同じドラゴンを呼べる。,""
  探索の巻物,発見対象,未取得のどうぐ,"",""
  探索の巻物,発見対象,やくそう,"",""
  竜の巻物,攻撃対象,敵,戦闘中はドラゴンが敵1体を攻撃する。巻物は何度でも使える。,""
  昼ヶ丘,産物,サツマイモ,昼ヶ丘でサツマイモが育つ。,docs/world-overworld.md
  ドラゴン,好物,サツマイモ,meadow-npc-smith,docs/world-overworld.md
  ドラゴン,現れる,木の看板,木の看板の陰にドラゴンがいるらしい。,docs/world-cities.md
  木の看板,所在地,リバースロンドン,ロンドンには nogard と書かれた木の看板がある。,docs/world-cities.md
  癒しの水,消す,火,癒しの水は正面の火を一つ消す。,docs/world-overworld.md
  火,所在地,パリ,パリでは村で拾った水を火に使える。,docs/world-cities.md
  癒しの水,回復,MP,人に使うとMPを10回復する。,docs/world-overworld.md
  設定,保存形式,復活の呪文,冒険はこのブラウザに残る。⚙️ の 📜 復活の呪文がサイトの設定ごと写し、文字か 🔳 QRコードで渡して、別のブラウザで 🔮 すると戻る。,README.md
```
