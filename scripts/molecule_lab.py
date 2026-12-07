#!/usr/bin/env python3
"""⚛️ 分子ビューアの 📏: 原子は 3Dmol、計測は 🧬 SSIS の geometry → 📊 DRAgoWing の bar_figure → plotly_min の SVG。

ページ（tools/#molecule）では MAKIMONO の Pyodide 別室（PySaiyanWeBoo の async-task.js の ``pythonRoom``）が、このファイルを
SSIS の ssislib/ と DRAgoWing の dragowing.py（plotly_min は隣の vendor/tools/stdlib_min/）の隣で動かす
（tools/molecule/python.json、project_pages.molecule_python_sources）。テストでは CPython が vendor/ の同じものを動かす。

``measure(text, format)`` → JSON ``{"figures": [SVG, …], "summary": {…}}``。SVG の文字は currentColor・背景は透明なので、
ページのテーマ（☀️ / 🌙）にそのまま合う。接触は SSIS の幾何だけの候補（結合の証明ではない）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# 🏷 SSIS の contact_types を、図の行に（この順で、0 件は出さない）
LABELS = (('geometry-contact', '📏 すべて'), ('hydrogen-bond-candidate', '🔗 水素結合'), ('salt-bridge-candidate', '⚡ 塩橋'),
          ('disulfide-candidate', '🟡 S–S'), ('metal-contact', '🧲 金属'), ('water-contact', '💧 水'),
          ('hetero-contact', '🧪 HETATM'), ('interface-contact', '🤝 鎖間'))
BAR = '#2f81f7'   # ☀️ / 🌙 どちらの背景でも 3:1 以上


def _providers():
    """(SSIS structure_tools, DRAgoWing): beside this file in Pyodide (/py), from vendor/ in a checkout."""
    if 'pyodide' not in sys.modules:
        vendor = Path(__file__).resolve().parents[1] / 'vendor'
        sys.path[:0] = [p for p in (str(vendor / 'dragowing'), str(vendor)) if p not in sys.path]
    import dragowing
    from ssislib import structure_tools
    return structure_tools, dragowing


def _svg(dw, spec: dict, *, height: int) -> str:
    """DRAgoWing の図を、テーマに従う SVG に（文字 currentColor・背景透明・薄い格子）。"""
    layout = spec['layout']
    layout.update(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', width=480, height=height)
    layout['font']['color'] = 'currentColor'
    for axis in ('xaxis', 'yaxis'):
        layout[axis]['gridcolor'] = 'rgba(128,128,128,0.3)'
    for trace in spec['data']:
        trace['marker'] = {'color': BAR}
    return dw.figure_svg(spec).decode('utf-8')


def measure(text: str, format: str) -> str:
    """📏 SSIS の geometry（0.1 Å ごとの全接触の距離分布つき）と、候補の種類の件数を図にする。"""
    tools, dw = _providers()
    report = tools.geometry(tools.parse_structure(text, format=format), distance_bin=0.1)
    histogram = report['distance_histogram']
    width = histogram['bin_angstrom']
    bins = [f'{i * width:.1f}' for i in range(len(histogram['counts']))]
    distance = dw.bar_figure(bins, histogram['counts'], title='📏 原子間の距離（接触候補）',
                             x_title=f'Å（{width:g} Å ごとの下端）', y_title='件数')
    distance['layout']['xaxis']['tickvals'] = bins[::5]             # 🏷 0.5 Å ごと（40 本の名前は重なる）
    if max(histogram['counts']) <= 6:
        distance['layout']['yaxis']['dtick'] = 1                       # 件数は整数（少ないときに 0.5 の目盛りを出さない）
    for trace in distance['data']:                                  # 40 本の棒に数字は載せない（値はホバーの文字）
        trace.pop('textposition', None)
        trace['hovertext'] = trace.pop('text')
    figures = [_svg(dw, distance, height=320)]
    kinds = [(name, report['contact_types'][key]) for key, name in LABELS if report['contact_types'].get(key)]
    if kinds:
        figures.append(_svg(dw, dw.bar_figure([n for n, _ in kinds], [c for _, c in kinds], title='🏷️ 候補の種類',
                                              x_title='件数', orientation='h'), height=96 + 40 * len(kinds)))
    summary = {key: report[key] for key in ('atom_count', 'residue_count', 'chain_count', 'contact_count', 'cutoff_angstrom')}
    summary.update(models=len(report['models']), interfaces=report['interfaces'], interpretation=report['interpretation'])
    return json.dumps({'figures': figures, 'summary': summary}, ensure_ascii=False)
