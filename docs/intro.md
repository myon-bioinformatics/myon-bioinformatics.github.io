## 👋 Hello

I started in bioinformatics and moved into security and backend development. I build practical command-line and browser tools, mostly in standard-library Python. I focus on reusing tools across projects and verifying that they work together.

## 🗺️ Page

The front page in reading order (`layout`): the built-in sections (`intro`, `profile`, `projects`, `ai-highlights`, `tools`, each once) and up to eight Markdown documents (a row with `source`, a reviewed `docs/*.md`), each with its heading (`title`, and `title_ja` when the Japanese differs) and an optional line under it (`note`, `note_ja`). The intro's heading is its own first line. A table's number columns in a document are drawn as 📊 bars. `view` is the first display mode of Profile and Projects (`modern`, `xml-like`, `json`, `markdown`, `github-like`); 🎛️ switches it.

```toon
view: modern
layout[6]{id,title,title_ja,note,note_ja,source}:
  intro,"","","","",""
  profile,🧑‍💻 Profile,🧑‍💻 プロフィール,"","",""
  projects,🚀 Projects,🚀 プロジェクト,"Each card is a public repository: the title opens GitHub, 🌐 Pages opens the live site when there is one, and 📄 opens a recorded example on this portfolio.",カードは公開リポジトリです。タイトルでGitHub、🌐 Pagesで公開サイト、📄でこのポートフォリオに記録した見本を開けます。,""
  ai-highlights,🤖 AI & Tech Highlights,🤖 AI・技術の注目例,"","",""
  tools,🧰 Tools,🧰 ツール,"Browser tools. 🧩 shows their source repositories; find guides, checks and GIFs under 🌐 Pages in Projects.",ブラウザで使う道具。🧩 は作りに使ったリポジトリ（それぞれの使い方・検証・GIF は 🚀 プロジェクトの 🌐 Pages）。,""
  weekly,🗓️ 週次ノート,"",前の週にマージした PR を、毎週月曜に Markdown（docs/weekly-view.md）へ書き出しています。表の数値の列は 📊 棒になります。,"",docs/weekly-view.md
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

## 📦 Projects

Curated descriptions and extra topics for the Projects cards (`name`, `desc`, `topics`). Membership and URLs come from the GitHub catalog (`api/repos.json`); `projects.json` is written from this table (`scripts/project_pages.py --refresh-lock`).

```toon
projects[21]:
  - name: SciSeqInfSuites
    desc: "Standard-library Python CLI for DNA and protein sequences: finds patterns whose front and back are fixed while the spacer in between varies, and writes CSV/JSONL. Also reads FASTA/FASTQ/GenBank, compares and translates sequences, gives RNA-fold and protein hints, and fetches from NCBI/PDB. CI-tested on Python 3.12–3.14."
    topics[4]: bioinformatics,dna,protein,cli
  - name: Aoi
    desc: "Baseball (NPB) research framework that looks for better questions rather than answers: starting from unexplained long-term outcomes, it observes, measures and tests the limits of models, metrics and evaluation. Parent of the six research subprojects below (git subtree)."
    topics[3]: baseball,research,statistics
  - name: QueRyu
    desc: "Reproducible, polite fetching of NPB pages with conditional-GET caching and provenance, used to build observation datasets for Aoi."
    topics[3]: baseball,data-acquisition,reproducibility
  - name: BlueProbe
    desc: "Observes and extracts the HTML/CSS/DOM structure of NPB pages before any interpretation (observe first, interpret later)."
    topics[3]: baseball,html,data-extraction
  - name: SakAnalytics
    desc: "Team-season metrics, remaining-game and clinch magic-number simulation, and synthetic-league experiments from NPB game records."
    topics[3]: baseball,simulation,statistics
  - name: PythDRagoras
    desc: "Treats explanations as propositions and tests them against counterexamples, with rule search and sensitivity analysis for NPB outcomes."
    topics[3]: baseball,hypothesis-testing,rule-search
  - name: DRAgoWing
    desc: "Renders research records as Plotly.js HTML reports and proposition tables from one standard-library file, with optional SVG drawn by the parent's standard-library plotly_min (no browser) and no Python plotting libraries."
    topics[3]: baseball,visualization,plotly
  - name: NagoyAction
    desc: "Defines a research pipeline once in TOML and runs it with the same standard-library command locally and on GitHub Actions, with run receipts, Markdown link checks and publication gates."
    topics[3]: pipeline,github-actions,reproducibility
  - name: gh_identity
    desc: "Single-file, standard-library Python interface over the GitHub CLI for observing repositories, pull requests, checks and workflow runs, with explicit identity and bounded output."
    topics[3]: github,cli,single-file
  - name: xprobe
    desc: "Single-file, standard-library toolkit for text search, boundary-case probing and failure-oriented test support, including convention-driven discovery of files and production symbols."
    topics[3]: testing,cli,single-file
  - name: yourself
    desc: "Single-file, standard-library tool that reports host, OS and runtime facts read-only, as concise copyable text for troubleshooting and AI context."
    topics[3]: diagnostics,cli,single-file
  - name: cli_args
    desc: "Single-file, standard-library toolkit for reusable CLI argument definitions, validation, command construction, execution and JSON/text output."
    topics[3]: cli,validation,single-file
  - name: markdown
    desc: "Lightweight, function-focused Markdown utilities built with the Python standard library only."
    topics[3]: markdown,library,single-file
  - name: ascii_artist
    desc: "Python utilities for ASCII art generation, conversion, layout and text-based diagrams. CI-tested on Python 3.12–3.14."
    topics[3]: ascii-art,diagram,single-file
  - name: Err-o-RoadRunner
    desc: "Error-triggered triage for Python, Node and CI failures: does nothing until something fails, then prints FOUND / NOT FOUND / HINT reports. Python standard library only."
    topics[3]: debugging,ci,cli
  - name: nvd_nist_known_vulns
    desc: "Single-file, standard-library client for the NVD CVE API 2.0: fetches known vulnerabilities for CPE 2.3 names and emits deterministic JSON Lines. CI-tested on Python 3.12–3.14."
    topics[3]: security,cve,cli
  - name: BrowserTestKit
    desc: "Cross-browser testing reference kit: Playwright Node and Python lanes on Chromium, Firefox and WebKit (desktop and mobile), screenshot evidence and OS/browser matrices on GitHub Actions, plus standard-library engineering utilities."
    topics[3]: playwright,cross-browser,testing
  - name: PySaiyanWeBoo
    desc: "One standard-library Python module that builds the shared CSS themes, UI components and small browser modules for the static pages of these projects (all kept as Python data, build-free), including layout presets that switch without reloading."
    topics[3]: css,ui-components,static-site
  - name: MAKIMONO
    desc: Cross-runtime capability integration. Summon the tools you need.
    topics[3]: llm,mcp,open-webui
  - name: Ironmate
    desc: "Python toolkit for converting documents and images: a Markdown-to-PPTX pipeline, text and color editing of existing PPTX, browser-based Image Studio and Slide Studio, and pixel-grid art prototypes."
    topics[3]: pptx,markdown,image
  - name: TalkCompress
    desc: "Experiments in short expressions that keep their meaning for a given reader: which shared knowledge or rules make them understandable. Measures characters, UTF-8 bytes and LLM tokens across shared machine-to-machine rulebooks, human-readable shorthand and multilingual layers."
    topics[4]: llm,compression,tokenizer,multilingual
```

## 🧰 Tools

The 🧰 Tools cards, in shelf order: `title` (an emoji, then its one name), `text` and `text_en` (70 characters at most). A row with `in` is a tool held by that card (its own #panel, switched by the shared tabs). `words` are each name in 🌐's other languages. Every tool is a page in `pages`: its Markdown＋TOON manuscript (`source`: the card's `# ` title, then prose and figures; `gather:` fills in what the notes hold) and the repositories in `from`. A tool that is a working app also has a row in `scripts/front_page.py` (`WIRING`: `make` or `build`, saves, links), and its manuscript says where the app sits with one `app: <id>` fence, its words around it; any other page is the manuscript alone, so making or remaking it touches no Python. 🪐 adds its places' emoji and names from the world. 📗 書き方の手引き (`docs/tools-rich-markdown.md`) shows how to write each part.

```toon
tools[14]{id,in,title,text,text_en}:
  documents,"",📝 文書生成工房,"",""
  rich-markdown,documents,📝 リッチMarkdown,文章・表・図・数式を Markdown で打って表示。💾 Word・PowerPoint・Excel、📂 Word も開く。,"Write prose, tables, diagrams, and math in Markdown; export to Word, PowerPoint, and Excel, or open Word files."
  html-import,documents,📄 HTML文書取込,HTML を貼るかファイルを選び、本文・見出し・リンクを端末の中で抽出。,"Paste HTML or pick a file to extract body text, headings, and links locally in your browser."
  format-lab,documents,🗃️ 形式変換・検証,ファイルや貼った原文を静的検査し、Base64 の復元差分と検証記録を確認。CaChereCyCle の資産は SHA-256 も照合。,"Inspect files or pasted text statically, check Base64 round-trips and verification logs, and verify CaChereCyCle SHA-256."
  handbook,documents,📗 書き方の手引き,原稿の書き方と出来上がりを並べた手引き。どのページをどの原稿で直すかも一覧に。,Sources beside results and which manuscript makes each page.
  maps,"",📍 地図URL・座標ピン留め,実在の緯度・経度から Apple Maps と Google Maps の URL を作り、地点をピン留め・共有。,"Build Apple Maps and Google Maps URLs from real coordinates, then pin and share locations."
  worlds,"",🪐 仮想・拡張エリア,緯度・経度ではなく、歩いて回る空間。,Walkable virtual spaces beyond coordinates.
  slide-studio,"",📽️ 画像・スライド工房,画像とスライドを1画面で編集。ヒートマップのシーン JSON を取り込み、PNG・SVG・PPTX に出力。,"Edit images and slides in one view; import heatmap scene JSON and export to PNG, SVG, or PPTX."
  heatmap,"",🌡️ ヒートマップ,数値行列か Plotly の heatmap を描き、SVG・PNG・CSV・Excel・シーン JSON に。工房で編集できる。,"Plot numeric matrices or Plotly heatmaps and export SVG, PNG, CSV, Excel, or scene JSON for the studio."
  chat,"",💬 横断チャット,Markdown・ASCII アート・圧縮・索引・🧯 triage・🔌 MCP・🧾 テスト結果の相談を Python と 🤖 LLM で。,"Cross-repo chat for Markdown, ASCII art, compression, search, triage, MCP, and test results with Python and LLMs."
  gif,"",🎞 GIF工房,手持ちの画像を並べて GIF に。端末の中で完結し、画像はどこにも送らず保存もしない。,Assemble local images into a GIF entirely in your browser; nothing is uploaded or stored.
  simulation,"",🪄 4次元ポケットシミュレーション,槽と弁の同じ回路で、薬・原子核・熱・地球の炭素・体・電気を計算して並べる。ノートに回路を足すと図が増える。,"One tank-and-valve circuit computes drugs, nuclei, heat, ocean carbon, body and circuits; notes add charts."
  listen,"",🎵 音楽スタジオ,歌詞・コード進行・曲順を組んで作曲。4 種の試験音を無加工・LPF・HPF・BPF で聴き比べる。,"Compose with lyrics, chord progressions, and song order; compare 4 test tones raw or with LPF, HPF, and BPF."
  molecule,"",⚛️ 分子ビューア,PDB・mmCIF・SDF・XYZ か PDB ID の原子を 3Dmol で回し、📏 SSIS が距離を数え図に。ファイルは端末の中だけ。,Rotate PDB/mmCIF/SDF/XYZ structures in 3Dmol and measure atomic contacts with SSIS locally in your browser.
words[16]{tool,ja,en,fr,es,pt,ar,zh,ru,id,de,sw}:
  documents,文書生成工房,Document tools,Outils de documents,Herramientas de documentos,Ferramentas de documentos,أدوات المستندات,文档工具,Инструменты для документов,Alat dokumen,Dokumentwerkzeuge,Zana za hati
  rich-markdown,リッチMarkdown,Rich Markdown,Markdown enrichi,Markdown enriquecido,Markdown enriquecido,ماركداون غني,富 Markdown,Расширенный Markdown,Markdown kaya,Rich Markdown,Markdown tajiri
  html-import,HTML文書取込,HTML import,Import HTML,Importar HTML,Importar HTML,استيراد HTML,HTML 导入,Импорт HTML,Impor HTML,HTML-Import,Kuingiza HTML
  format-lab,形式変換・検証,Format conversion & checks,Conversion et vérification de formats,Conversión y verificación de formatos,Conversão e verificação de formatos,تحويل الصيغ والتحقق منها,格式转换与校验,Преобразование и проверка форматов,Konversi dan pemeriksaan format,Formatumwandlung und Prüfung,Ubadilishaji na ukaguzi wa miundo
  handbook,書き方の手引き,Writing guide,Guide de rédaction,Guía de redacción,Guia de escrita,دليل الكتابة,写作指南,Руководство по написанию,Panduan menulis,Schreibleitfaden,Mwongozo wa kuandika
  maps,地図URL・座標ピン留め,Map URLs & coordinate pins,URL de carte et épingles de coordonnées,URL de mapa y chinchetas de coordenadas,URL de mapa e alfinetes de coordenadas,روابط الخرائط ودبابيس الإحداثيات,地图 URL 与坐标图钉,URL карт и метки координат,URL peta dan penanda koordinat,Karten-URLs und Koordinaten-Pins,URL za ramani na pini za kuratibu
  worlds,仮想・拡張エリア,Virtual & extended areas,Espaces virtuels et étendus,Áreas virtuales y extendidas,Áreas virtuais e estendidas,مناطق افتراضية وموسّعة,虚拟与扩展区域,Виртуальные и расширенные области,Area virtual dan perluasan,Virtuelle und erweiterte Bereiche,Maeneo pepe na yaliyopanuliwa
  slide-studio,画像・スライド工房,Image & slide studio,Atelier image et diapositive,Taller de imágenes y diapositivas,Estúdio de imagens e slides,استوديو الصور والشرائح,图像和幻灯片工坊,Студия изображений и слайдов,Studio gambar dan slide,Bild- und Folienstudio,Studio ya picha na slaidi
  heatmap,ヒートマップ,Heatmap,Carte de chaleur,Mapa de calor,Mapa de calor,خريطة حرارية,热图,Тепловая карта,Peta panas,Heatmap,Ramani ya joto
  heatmap,画像・スライド工房で編集,Edit in the image & slide studio,Modifier dans l’atelier image et diapositive,Editar en el taller de imágenes y diapositivas,Editar no estúdio de imagens e slides,حرّر في استوديو الصور والشرائح,在图像和幻灯片工坊中编辑,Редактировать в студии изображений и слайдов,Edit di studio gambar dan slide,Im Bild- und Folienstudio bearbeiten,Hariri katika studio ya picha na slaidi
  chat,横断チャット,Cross-repo chat,Chat inter-dépôts,Chat entre repositorios,Chat entre repositórios,دردشة عبر المستودعات,跨仓库聊天,Чат по всем репозиториям,Obrolan lintas repo,Repo-übergreifender Chat,Gumzo la hazina zote
  chat,テスト結果,Test results,Résultats de tests,Resultados de pruebas,Resultados de testes,نتائج الاختبار,测试结果,Результаты тестов,Hasil pengujian,Testergebnisse,Matokeo ya majaribio
  gif,GIF工房,GIF studio,Atelier GIF,Taller GIF,Oficina GIF,استوديو GIF,GIF 工坊,Студия GIF,Studio GIF,GIF-Werkstatt,Studio ya GIF
  simulation,4次元ポケットシミュレーション,4D Pocket Simulation,Simulation de poche 4D,Simulación de bolsillo 4D,Simulação de bolso 4D,محاكاة الجيب رباعية الأبعاد,四次元口袋模拟,Карманная симуляция 4D,Simulasi Saku 4D,4D-Taschensimulation,Uigaji wa Mfukoni wa 4D
  listen,音楽スタジオ,Music studio,Studio de musique,Estudio de música,Estúdio de música,استوديو الموسيقى,音乐工作室,Музыкальная студия,Studio musik,Musikstudio,Studio ya muziki
  molecule,分子ビューア,Molecule viewer,Visionneuse de molécules,Visor de moléculas,Visualizador de moléculas,عارض الجزيئات,分子查看器,Просмотр молекул,Penampil molekul,Molekülbetrachter,Kitazamaji cha molekuli
pages[13]{tool,source,from}:
  rich-markdown,docs/tool-rich-markdown.md,markdown ascii_artist DRAgoWing Ironmate PySaiyanWeBoo
  html-import,docs/tool-html-import.md,PySaiyanWeBoo
  format-lab,docs/tool-format-lab.md,myon-bioinformatics PySaiyanWeBoo
  handbook,docs/tools-rich-markdown.md,markdown ascii_artist DRAgoWing PySaiyanWeBoo
  maps,docs/tool-maps.md,PySaiyanWeBoo
  worlds,docs/tool-worlds.md,PySaiyanWeBoo OnTautoLogy
  slide-studio,docs/tool-slide-studio.md,PySaiyanWeBoo Ironmate
  heatmap,docs/tool-heatmap.md,DRAgoWing Ironmate
  chat,docs/tool-chat.md,markdown ascii_artist cli_args xprobe TalkCompress MAKIMONO Err-o-RoadRunner PySaiyanWeBoo
  gif,docs/tool-gif.md,PySaiyanWeBoo
  simulation,docs/simulation.md,FluidFullSpeedSimulation PySaiyanWeBoo
  listen,docs/tool-listen.md,SciSeqInfSuites DRAgoWing PySaiyanWeBoo
  molecule,docs/tool-molecule.md,MAKIMONO SciSeqInfSuites DRAgoWing PySaiyanWeBoo
```
