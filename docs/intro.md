## 👋 Hello

I started in bioinformatics and moved into security and backend development. I build practical command-line and browser tools, mostly in standard-library Python. I focus on reusing tools across projects and verifying that they work together.

## 🗺️ Page

The front page is three pages of this one manuscript, split by `---`: this first page (👋, 🐦 and 🧑‍💻 the profile), then 🚀 the repositories (📦 Projects) and 🧰 the tools, each a 🎮 row of consoles swiped sideways that open their own long screens (GitHub, Pages, a tool). `layout` gives each built-in section (`profile`, `projects`, `tools`, each once, and `intro` if the 👋 above should also stand on the page) its heading (`title`, and `title_ja` when the Japanese differs) and an optional line under it (`note`, `note_ja`); a row with `source` places a reviewed `docs/*.md` (up to eight). Repository search, topic filtering, full descriptions, all GIF links and AI highlights remain available in compact disclosures; the weekly note links to its parent repository. `view` is the first display mode of the profile (`modern`, `xml-like`, `json`, `markdown`, `github-like`); ⚙️ 🎛️ switches it.

```toon
view: modern
layout[3]{id,title,title_ja,note,note_ja,source}:
  profile,🧑‍💻 Profile,🧑‍💻 プロフィール,"","",""
  projects,🚀 Repositories,🚀 リポジトリ,"Swipe sideways: each console is a public repository and opens its Pages (or GitHub).",左右にスワイプ。ゲーム機ひとつが公開リポジトリで、押すと Pages（なければ GitHub）が開きます。,""
  tools,🧰 Tools,🧰 ツール,"Swipe sideways: each console is a browser tool and opens its own screen.",左右にスワイプ。ゲーム機ひとつがブラウザの道具で、押すとその道具の画面が開きます。,""
```

## 🐦 About

The 🐦 at the foot of every page opens a card: the 👋 above (docs/intro.ja.md in Japanese) and these links (`label` is its emoji and name).

```toon
about:
  label: About
  links[4]{label,href}:
    🐙 GitHub,"https://github.com/myon-bioinformatics"
    🔆 lit.link,"https://lit.link/myon123"
    🌳 Linktree,"https://linktr.ee/myon123"
    🐦 X (Twitter),"https://twitter.com/myonitbusiness"
```

## 🧑‍💻 Profile

Headline, about, links, skills, career and current focus for the Profile section. `profile.json` is written from this table (`scripts/project_pages.py --refresh-lock`); the parent repository's `sync_readme.py` reads that file, so its URL and shape stay as they are. Skill levels follow [docs/skills.md](skills.md).

```toon
profile:
  name: myon-bioinformatics
  headline: "Practical tools for security, backend development, and data analysis"
  about: "Bioinformatics was my starting point. My background includes genomic data pipelines, network security tooling, and backend development."
  motto: "I build practical tools and templates you can run today."
  links:
    github: "https://github.com/myon-bioinformatics"
    twitter: "https://twitter.com/myonitbusiness"
    litlink: "https://lit.link/myon123"
    linktree: "https://linktr.ee/myon123"
    portfolio: "https://myon-bioinformatics.github.io/"
  skills[3]:
    - category: Languages
      items[5]:
        - name: Python
          level: 90
        - name: Node.js
          level: 70
        - name: Bash
          level: 70
        - name: TypeScript
          level: 45
        - name: Go
          level: 35
    - category: Domain
      items[4]:
        - name: Bioinformatics
          level: 85
        - name: "Network Security"
          level: 75
        - name: "Backend / API"
          level: 65
        - name: "GUI / Desktop"
          level: 80
    - category: "Tools & Infra"
      items[7]:
        - name: "Linux / CLI"
          level: 85
        - name: Docker
          level: 60
        - name: AWS
          level: 70
        - name: Azure
          level: 70
        - name: "Git / GitHub"
          level: 80
        - name: "Wireshark / Scapy / Ghidra"
          level: 70
        - name: "Flutter / Dart"
          level: 60
  career[5]:
    - year: "2020"
      title: "Started Bioinformatics"
      desc: "Began working with genomic data pipelines and sequence analysis tools."
    - year: "2021"
      title: "Python GUI Tooling"
      desc: "Built beginner-friendly GUI wrappers for network security tools (Nmap, Scapy)."
    - year: "2022"
      title: "Security / Backend Focus"
      desc: "Shifted focus toward security tooling and backend service development."
    - year: "2023"
      title: "Multi-language Engineering"
      desc: "Expanding into Go and TypeScript for backend APIs and developer tooling."
    - year: "2026–"
      title: "Single-file Tools & Verified Workflows"
      desc: "Building standard-library Python tools shared across repositories, cross-browser verification in CI, LLM/MCP tool-call experiments, and question-driven baseball data analysis."
  currentFocus[5]: "Single-file, standard-library Python tools shared across repositories (gh_identity, xprobe, yourself, cli_args, markdown)","Question-driven baseball data analysis (Aoi and its subprojects)","Cross-browser verification with Playwright and CI evidence (BrowserTestKit)","Cross-runtime capability integration, summoning the tools you need (MAKIMONO), and document conversion (Ironmate)","DNA / protein sequence search and analysis (SciSeqInfSuites)"
```

---

## 📦 Projects

Curated descriptions, extra topics and the emoji on each 🚀 console's screen (`name`, `desc`, `topics`, `emoji`; a recorded GIF demo of the repository takes the screen when there is one). Membership and URLs come from the GitHub catalog (`api/repos.json`); `projects.json` is written from this table (`scripts/project_pages.py --refresh-lock`). The optional `project_labels` table gives a console a short name (full names, descriptions and topics stay in Repository details, not on the shelf); canonical names and public JSON remain unchanged.

```toon
projects[21]:
  - name: SciSeqInfSuites
    emoji: 🧬
    desc: "Standard-library Python CLI for DNA and protein sequences: finds patterns whose front and back are fixed while the spacer in between varies, and writes CSV/JSONL. Also reads FASTA/FASTQ/GenBank, compares and translates sequences, gives RNA-fold and protein hints, and fetches from NCBI/PDB. CI-tested on Python 3.12–3.14."
    topics[4]: bioinformatics,dna,protein,cli
  - name: Aoi
    emoji: ⚾
    desc: "Baseball (NPB) research framework that looks for better questions rather than answers: starting from unexplained long-term outcomes, it observes, measures and tests the limits of models, metrics and evaluation. Parent of the six research subprojects below (git subtree)."
    topics[3]: baseball,research,statistics
  - name: QueRyu
    emoji: 📥
    desc: "Reproducible, polite fetching of NPB pages with conditional-GET caching and provenance, used to build observation datasets for Aoi."
    topics[3]: baseball,data-acquisition,reproducibility
  - name: BlueProbe
    emoji: 🔍
    desc: "Observes and extracts the HTML/CSS/DOM structure of NPB pages before any interpretation (observe first, interpret later)."
    topics[3]: baseball,html,data-extraction
  - name: SakAnalytics
    emoji: 📈
    desc: "Team-season metrics, remaining-game and clinch magic-number simulation, and synthetic-league experiments from NPB game records."
    topics[3]: baseball,simulation,statistics
  - name: PythDRagoras
    emoji: 📐
    desc: "Treats explanations as propositions and tests them against counterexamples, with rule search and sensitivity analysis for NPB outcomes."
    topics[3]: baseball,hypothesis-testing,rule-search
  - name: DRAgoWing
    emoji: 🐉
    desc: "Renders research records as Plotly.js HTML reports and proposition tables from one standard-library file, with optional SVG drawn by the parent's standard-library plotly_min (no browser) and no Python plotting libraries."
    topics[3]: baseball,visualization,plotly
  - name: NagoyAction
    emoji: 🏭
    desc: "Defines a research pipeline once in TOML and runs it with the same standard-library command locally and on GitHub Actions, with run receipts, Markdown link checks and publication gates."
    topics[3]: pipeline,github-actions,reproducibility
  - name: gh_identity
    emoji: 🐙
    desc: "Single-file, standard-library Python interface over the GitHub CLI for observing repositories, pull requests, checks and workflow runs, with explicit identity and bounded output."
    topics[3]: github,cli,single-file
  - name: xprobe
    emoji: 🧪
    desc: "Single-file, standard-library toolkit for text search, boundary-case probing and failure-oriented test support, including convention-driven discovery of files and production symbols."
    topics[3]: testing,cli,single-file
  - name: yourself
    emoji: 🪪
    desc: "Single-file, standard-library tool that reports host, OS and runtime facts read-only, as concise copyable text for troubleshooting and AI context."
    topics[3]: diagnostics,cli,single-file
  - name: cli_args
    emoji: ⌨️
    desc: "Single-file, standard-library toolkit for reusable CLI argument definitions, validation, command construction, execution and JSON/text output."
    topics[3]: cli,validation,single-file
  - name: markdown
    emoji: 📝
    desc: "Lightweight, function-focused Markdown utilities built with the Python standard library only."
    topics[3]: markdown,library,single-file
  - name: ascii_artist
    emoji: 🎨
    desc: "Python utilities for ASCII art generation, conversion, layout and text-based diagrams. CI-tested on Python 3.12–3.14."
    topics[3]: ascii-art,diagram,single-file
  - name: Err-o-RoadRunner
    emoji: 🧯
    desc: "Error-triggered triage for Python, Node and CI failures: does nothing until something fails, then prints FOUND / NOT FOUND / HINT reports. Python standard library only."
    topics[3]: debugging,ci,cli
  - name: nvd_nist_known_vulns
    emoji: 🛡️
    desc: "Single-file, standard-library client for the NVD CVE API 2.0: fetches known vulnerabilities for CPE 2.3 names and emits deterministic JSON Lines. CI-tested on Python 3.12–3.14."
    topics[3]: security,cve,cli
  - name: BrowserTestKit
    emoji: 🌐
    desc: "Cross-browser testing reference kit: Playwright Node and Python lanes on Chromium, Firefox and WebKit (desktop and mobile), screenshot evidence and OS/browser matrices on GitHub Actions, plus standard-library engineering utilities."
    topics[3]: playwright,cross-browser,testing
  - name: PySaiyanWeBoo
    emoji: 🧩
    desc: "One standard-library Python module that builds the shared CSS themes, UI components and small browser modules for the static pages of these projects (all kept as Python data, build-free), including layout presets that switch without reloading."
    topics[3]: css,ui-components,static-site
  - name: MAKIMONO
    emoji: 📜
    desc: Cross-runtime capability integration. Summon the tools you need.
    topics[3]: llm,mcp,open-webui
  - name: Ironmate
    emoji: 🛠️
    desc: "Python toolkit for converting documents and images: a Markdown-to-PPTX pipeline, text and color editing of existing PPTX, browser-based Image Studio and Slide Studio, and pixel-grid art prototypes."
    topics[3]: pptx,markdown,image
  - name: TalkCompress
    emoji: 🗜️
    desc: "Experiments in short expressions that keep their meaning for a given reader: which shared knowledge or rules make them understandable. Measures characters, UTF-8 bytes and LLM tokens across shared machine-to-machine rulebooks, human-readable shorthand and multilingual layers."
    topics[4]: llm,compression,tokenizer,multilingual
project_labels[20]{name,label}:
  SciSeqInfSuites,SSIS
  PySaiyanWeBoo,PSWB
  FluidFullSpeedSimulation,FFSS
  BrowserTestKit,BTK
  OneLaunchNumerousModules,OLNM
  Err-o-RoadRunner,EoRR
  nvd_nist_known_vulns,NVD
  myon-bioinformatics,myon
  myon-bioinformatics.github.io,Portfolio
  DRAgoWing,DRAW
  MAKIMONO,makimono
  ascii_artist,ASCIIart
  CaChereCyCle,CaChere
  gh_identity,gh_id
  NagoyAction,NagoyAct
  OnTautoLogy,OnTauto
  PythDRagoras,PythDR
  SakAnalytics,SakAna
  TalkCompress,TalkComp
  TopOntoLogy,TopOnto
```

---

## 🧰 Tools

The 🧰 Tools cards, in shelf order: `title` (an emoji, then its one name), `text` and `text_en` (70 characters at most). A row with `in` is a tool held by that card (its own #panel, switched by the shared tabs). `words` are each name in 🌐's other languages (a row with no `tool` is the site's own: 開く, the header's skip link, a repository's 🎥 Pages and the weekly changes; 💾 📂's MusicXML words are the music studio's, in `docs/tool-listen.md`). `site` is what the one 🧰 screen says of itself (`about`, its home-screen `label`), a card picture's line when its page could not be recorded, and README's table (`readme` heading, `this_site`). Every tool is a page in `pages`: its Markdown＋TOON manuscript (`source`: the card's `# ` title, then prose and figures; `gather:` fills in what the notes hold) and the repositories in `from`. A tool that is a working app also has a row in `scripts/front_page.py` (`WIRING`: `make` or `build`, saves, links), and its manuscript says where the app sits with one `app: <id>` fence, its words around it; any other page is the manuscript alone, so making or remaking it touches no Python. 🪐 adds its places' emoji and names from the world. 📗 書き方の手引き (`docs/handbook.md`) shows how to write each part.

```toon
tools[14]{id,in,title,text,text_en}:
  documents,"",📝 文書生成工房,"",""
  better-than-word,documents,📝 Better than Word,文章・表・図・数式を Markdown＋TOON で打って表示。📂 と 💾 に同じ形式が並び、Base64 もそろう。,"Write prose, tables, diagrams, and math in Markdown+TOON; open and save the same formats, Base64 included."
  handbook,documents,📗 書き方の手引き,原稿の書き方と出来上がりを並べた手引き。どのページをどの原稿で直すかも一覧に。,Sources beside results and which manuscript makes each page.
  maps,"",📍 地図URL・座標ピン留め,実在の緯度・経度から Apple Maps と Google Maps の URL を作り、地点をピン留め・共有。,"Build Apple Maps and Google Maps URLs from real coordinates, then pin and share locations."
  worlds,"",🪐 仮想・拡張エリア,緯度・経度ではなく、歩いて回る空間。,Walkable virtual spaces beyond coordinates.
  slide-studio,"",📽️ 画像・スライド工房,画像とスライドを1画面で編集。ヒートマップのシーン JSON を取り込み、PNG・SVG・PPTX に出力。,"Edit images and slides in one view; import heatmap scene JSON and export to PNG, SVG, or PPTX."
  simplex-cells,"",🧮 表作成工房,セルの数値・数式を編集。CSV・Excel・Markdown 表とヒートマップを作成し画像工房へ渡せる。,"Edit cells and formulas; export CSV, Excel, Markdown tables and heatmaps for the image studio."
  model-studio,"",🧊 3D工房,頂点と三角形の面を編集して立体を回転・拡大。Plotly のメッシュ JSON を開いて保存。,"Edit vertices and triangular faces, rotate and zoom the model, and open or save Plotly mesh JSON."
  chat,"",💬 横断チャット,Markdown・ASCII アート・圧縮・索引・🧯 triage・🔌 MCP・🧾 テスト結果の相談を Python と 🤖 LLM で。,"Cross-repo chat for Markdown, ASCII art, compression, search, triage, MCP, and test results with Python and LLMs."
  gif,"",🎞 GIF工房,手持ちの画像を並べて GIF に。端末の中で完結し、画像はどこにも送らず保存もしない。,Assemble local images into a GIF entirely in your browser; nothing is uploaded or stored.
  video,"",🎬 動画工房,読み上げ・効果音・GIF をタイムラインで組む。要るときだけ WebM を書き出し、ファイルは端末の中だけ。,"Timeline speech, SFX, and GIF clips; export WebM only when needed, all locally in the browser."
  simulation,"",🪄 4次元ポケットシミュレーション,槽と弁の同じ回路で、薬・原子核・熱・地球の炭素・体・電気を計算して並べる。ノートに回路を足すと図が増える。,"One tank-and-valve circuit computes drugs, nuclei, heat, ocean carbon, body and circuits; notes add charts."
  listen,"",🎵 音楽スタジオ,歌詞・コード進行・曲順を組んで作曲。4 種の試験音を無加工・LPF・HPF・BPF で聴き比べる。,"Compose with lyrics, chord progressions, and song order; compare 4 test tones raw or with LPF, HPF, and BPF."
  molecule,"",⚛️ 分子ビューア,PDB・mmCIF・SDF・XYZ か PDB ID の原子を 3Dmol で回し、📏 SSIS が距離を数え図に。ファイルは端末の中だけ。,Rotate PDB/mmCIF/SDF/XYZ structures in 3Dmol and measure atomic contacts with SSIS locally in your browser.
words[20]{tool,ja,en,fr,es,pt,ar,zh,ru,id,de,sw}:
  documents,文書生成工房,Document tools,Outils de documents,Herramientas de documentos,Ferramentas de documentos,أدوات المستندات,文档工具,Инструменты для документов,Alat dokumen,Dokumentwerkzeuge,Zana za hati
  better-than-word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word,Better than Word
  handbook,書き方の手引き,Writing guide,Guide de rédaction,Guía de redacción,Guia de escrita,دليل الكتابة,写作指南,Руководство по написанию,Panduan menulis,Schreibleitfaden,Mwongozo wa kuandika
  maps,地図URL・座標ピン留め,Map URLs & coordinate pins,URL de carte et épingles de coordonnées,URL de mapa y chinchetas de coordenadas,URL de mapa e alfinetes de coordenadas,روابط الخرائط ودبابيس الإحداثيات,地图 URL 与坐标图钉,URL карт и метки координат,URL peta dan penanda koordinat,Karten-URLs und Koordinaten-Pins,URL za ramani na pini za kuratibu
  worlds,仮想・拡張エリア,Virtual & extended areas,Espaces virtuels et étendus,Áreas virtuales y extendidas,Áreas virtuais e estendidas,مناطق افتراضية وموسّعة,虚拟与扩展区域,Виртуальные и расширенные области,Area virtual dan perluasan,Virtuelle und erweiterte Bereiche,Maeneo pepe na yaliyopanuliwa
  slide-studio,画像・スライド工房,Image & slide studio,Atelier image et diapositive,Taller de imágenes y diapositivas,Estúdio de imagens e slides,استوديو الصور والشرائح,图像和幻灯片工坊,Студия изображений и слайдов,Studio gambar dan slide,Bild- und Folienstudio,Studio ya picha na slaidi
  simplex-cells,表作成工房,Table studio,Atelier de tableaux,Taller de tablas,Estúdio de tabelas,استوديو الجداول,表格工坊,Студия таблиц,Studio tabel,Tabellenwerkstatt,Studio ya jedwali
  model-studio,3D工房,3D studio,Atelier 3D,Taller 3D,Estúdio 3D,استوديو ثلاثي الأبعاد,3D 工坊,3D-студия,Studio 3D,3D-Werkstatt,Studio ya 3D
  simplex-cells,画像・スライド工房で編集,Edit in the image & slide studio,Modifier dans l’atelier image et diapositive,Editar en el taller de imágenes y diapositivas,Editar no estúdio de imagens e slides,حرّر في استوديو الصور والشرائح,在图像和幻灯片工坊中编辑,Редактировать в студии изображений и слайдов,Edit di studio gambar dan slide,Im Bild- und Folienstudio bearbeiten,Hariri katika studio ya picha na slaidi
  chat,横断チャット,Cross-repo chat,Chat inter-dépôts,Chat entre repositorios,Chat entre repositórios,دردشة عبر المستودعات,跨仓库聊天,Чат по всем репозиториям,Obrolan lintas repo,Repo-übergreifender Chat,Gumzo la hazina zote
  chat,テスト結果,Test results,Résultats de tests,Resultados de pruebas,Resultados de testes,نتائج الاختبار,测试结果,Результаты тестов,Hasil pengujian,Testergebnisse,Matokeo ya majaribio
  gif,GIF工房,GIF studio,Atelier GIF,Taller GIF,Oficina GIF,استوديو GIF,GIF 工坊,Студия GIF,Studio GIF,GIF-Werkstatt,Studio ya GIF
  video,動画工房,Video studio,Atelier vidéo,Taller de vídeo,Estúdio de vídeo,استوديو الفيديو,视频工坊,Видеостудия,Studio video,Videostudio,Studio ya video
  simulation,4次元ポケットシミュレーション,4D Pocket Simulation,Simulation de poche 4D,Simulación de bolsillo 4D,Simulação de bolso 4D,محاكاة الجيب رباعية الأبعاد,四次元口袋模拟,Карманная симуляция 4D,Simulasi Saku 4D,4D-Taschensimulation,Uigaji wa Mfukoni wa 4D
  listen,音楽スタジオ,Music studio,Studio de musique,Estudio de música,Estúdio de música,استوديو الموسيقى,音乐工作室,Музыкальная студия,Studio musik,Musikstudio,Studio ya muziki
  molecule,分子ビューア,Molecule viewer,Visionneuse de molécules,Visor de moléculas,Visualizador de moléculas,عارض الجزيئات,分子查看器,Просмотр молекул,Penampil molekul,Molekülbetrachter,Kitazamaji cha molekuli
  "",開く,Open,Ouvrir,Abrir,Abrir,افتح,打开,Открыть,Buka,Öffnen,Fungua
  "",本文へ移動,Skip to content,Aller au contenu,Saltar al contenido,Ir para o conteúdo,انتقل إلى المحتوى,跳到主要内容,Перейти к содержимому,Langsung ke konten,Zum Inhalt springen,Nenda kwenye maudhui
  "",🎥 {0} の Pages,🎥 {0} Pages,🎥 Pages de {0},🎥 Pages de {0},🎥 Pages de {0},🎥 Pages {0},🎥 {0} 的 Pages,🎥 Pages {0},🎥 Pages {0},🎥 Pages von {0},🎥 Pages za {0}
  "",週次差分,Weekly changes,Changements hebdomadaires,Cambios semanales,Mudanças semanais,التغييرات الأسبوعية,每周变更,Еженедельные изменения,Perubahan mingguan,Wöchentliche Änderungen,Mabadiliko ya kila wiki
pages[13]{tool,source,from}:
  better-than-word,docs/tool-better-than-word.md,markdown ascii_artist DRAgoWing Ironmate PySaiyanWeBoo myon-bioinformatics
  handbook,docs/handbook.md,markdown ascii_artist DRAgoWing PySaiyanWeBoo
  maps,docs/tool-maps.md,PySaiyanWeBoo
  worlds,docs/tool-worlds.md,PySaiyanWeBoo OnTautoLogy
  slide-studio,docs/tool-slide-studio.md,PySaiyanWeBoo Ironmate
  simplex-cells,docs/tool-simplex-cells.md,DRAgoWing Ironmate PySaiyanWeBoo
  model-studio,docs/tool-model-studio.md,MAKIMONO PySaiyanWeBoo
  chat,docs/tool-chat.md,markdown ascii_artist cli_args xprobe TalkCompress MAKIMONO Err-o-RoadRunner PySaiyanWeBoo
  gif,docs/tool-gif.md,PySaiyanWeBoo
  video,docs/tool-video.md,PySaiyanWeBoo
  simulation,docs/simulation.md,FluidFullSpeedSimulation PySaiyanWeBoo
  listen,docs/tool-listen.md,SciSeqInfSuites DRAgoWing PySaiyanWeBoo
  molecule,docs/tool-molecule.md,MAKIMONO SciSeqInfSuites DRAgoWing PySaiyanWeBoo
site:
  about: myon-bioinformatics の道具を 1 つの画面で。🚪 で道具を選び、🏠 で一覧へ。
  label: 🧰 道具
  not_recorded: このページはまだ撮れていません。次の公開で撮り直します。
  this_site: このサイト
  readme[5]: 🏷️ 道具,📝 説明,🛠️ 組み立てる場所,🧩 部品の提供元,🔗 開く
```

## ❓ 使い方

トップと 🧰 Tools の 🏠 の使い方です。

| 操作 | できること |
| --- | --- |
| ☰ | このページの節へ |
| 🏠 の一覧 | 🧰 Tools では、道具の名前を押すとその道具の画面へ |
| 🚪 | 下の一覧から、ほかの道具やページへ |
| 💬 | どのページからでも、道具やリポジトリのことを聞ける |
| 🐦 | どのページでも、下の 🐦 で自己紹介とリンク（GitHub・X など）が開く |
| ❓ 💡 | どのページでも、そのページの使い方とヒントがここに出る |

## 💡 ヒント

```toon
hints[4]{target,title,text}:
  ".ui-chrome [data-menu=spots] > summary",☰ このページの中,ページの目次（見出し）が並び、押すとそこへ移ります。
  ".ui-chrome [data-menu=chat] > summary",💬 チャット,道具やリポジトリのことを聞けます。
  "#door",🚪 ほかのページへ,ここから、ほかの道具やページへ移れます。
  ".ui-door-card-open",🐦 自己紹介,作った人のメッセージと、GitHub・X などへのリンクが開きます。
```
