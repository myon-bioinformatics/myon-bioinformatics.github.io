## 👋 Hello

I started in bioinformatics and moved into security and backend development. I build practical command-line and browser tools, mostly in standard-library Python. I focus on reusing tools across projects and verifying that they work together.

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
