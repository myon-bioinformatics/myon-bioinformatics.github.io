#!/usr/bin/env python3
"""⚛️ 分子ビューアの 📏: 原子は 3Dmol、計測は 🧬 SSIS の geometry → 📊 DRAgoWing の bar_figure → plotly_min の SVG。

ページ（tools/#molecule）では MAKIMONO の Pyodide 別室（PySaiyanWeBoo の async-task.js の ``pythonRoom``）が、このファイルを
SSIS の ssislib/ と DRAgoWing の dragowing.py（plotly_min は隣の vendor/tools/stdlib_min/）の隣で動かす
（tools/molecule/python.json、project_pages.molecule_python_sources）。テストでも同じソース束を CPython に渡す。

``measure(text, format)`` → JSON ``{"figures": [SVG, …], "summary": {…}, "lines": [{kind, distance, ends}], "colors": {…}}``。
距離分布は DRAgoWing の contact_distance_figure（SSIS の distance_histogram そのもの）。SVG の文字は currentColor・背景は透明で、
ページのテーマ（☀️ / 🌙）にそのまま合う。🔗 ⚡ 🟡 🧲 の候補は SSIS の labels で最短から LINES 本まで、3Dmol が点線で重ねる。
🎯 ``contact_atoms(bin_index, label)``: 押した 📏 の棒（SSIS の bin_index）・🏷️ の種類（labels）に当てはまる接触の原子を、
3Dmol が光らせる座標で返す（kinds は 🏷️ の棒の順の [label, 名前]）。
接触は SSIS の幾何だけの候補（結合の証明ではない）。
"""
from __future__ import annotations

import json

import dragowing as dw
from ssislib import structure_tools as tools

# 🏷 SSIS の contact_types を図の行に（この順、0 件は出さない）。色つきは 3Dmol に点線でも重ねる候補（同じ色）。
LABELS = (('geometry-contact', '📏 すべて', None), ('hydrogen-bond-candidate', '🔗 水素結合', '#2da44e'),
          ('salt-bridge-candidate', '⚡ 塩橋', '#db6d28'), ('disulfide-candidate', '🟡 S–S', '#bf8700'),
          ('metal-contact', '🧲 金属', '#8250df'), ('water-contact', '💧 水', None),
          ('hetero-contact', '🧪 HETATM', None), ('interface-contact', '🤝 鎖間', None))
BAR = '#2f81f7'   # ☀️ / 🌙 どちらの背景でも 3:1 以上
LINES = 300       # 🔗 3Dmol に重ねる候補・🎯 光らせる接触は、最短からこの件数まで（多すぎて原子が見えなくならないように）
_SHOWN = {}       # 🗂 measure() が最後に読んだ構造（📏 / 🏷️ の棒を押すと contact_atoms() がその接触を引く）


def _svg(spec: dict, *, height: int) -> str:
    """DRAgoWing の図を、テーマに従う SVG に（文字 currentColor・背景透明・薄い格子）。"""
    layout = spec['layout']
    layout.update(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', width=480, height=height)
    layout['font']['color'] = 'currentColor'
    for axis in ('xaxis', 'yaxis'):
        layout[axis]['gridcolor'] = 'rgba(128,128,128,0.3)'
    for trace in spec['data']:
        trace.setdefault('marker', {'color': BAR})
    return dw.figure_svg(spec).decode('utf-8')


def measure(text: str, format: str) -> str:
    """📏 SSIS の geometry（0.1 Å ごとの全接触の距離分布つき）→ DRAgoWing の図 2 枚と、3Dmol に重ねる 🔗 候補の線。"""
    overlay = tuple(key for key, _, color in LABELS if color)
    _SHOWN['structure'] = structure = tools.parse_structure(text, format=format)
    report = tools.geometry(structure, distance_bin=0.1, labels=overlay, top=LINES)
    figures = [_svg(dw.contact_distance_figure(report), height=320)]
    kinds = [(key, name, report['contact_types'][key], color or BAR) for key, name, color in LABELS
             if report['contact_types'].get(key)]
    if kinds:
        bars = dw.bar_figure([n for _, n, _, _ in kinds], [c for _, _, c, _ in kinds], title='🏷️ 候補の種類', x_title='件数',
                             orientation='h')
        bars['data'][0]['marker'] = {'color': [color for *_, color in kinds]}
        figures.append(_svg(bars, height=96 + 40 * len(kinds)))
    atoms = report['atom_references']
    lines = [{'kind': next(key for key in overlay if key in contact['labels']), 'distance': contact['distance_angstrom'],
              'ends': [[atoms[str(i)][axis] for axis in 'xyz'] for i in contact['atoms']]} for contact in report['contacts']]
    summary = {key: report[key] for key in ('atom_count', 'residue_count', 'chain_count', 'contact_count', 'cutoff_angstrom')}
    summary.update(models=len(report['models']), interfaces=report['interfaces'], interpretation=report['interpretation'],
                   candidates=report['listed_contacts'])
    return json.dumps({'figures': figures, 'summary': summary, 'lines': lines, 'kinds': [[key, name] for key, name, *_ in kinds],
                       'colors': {key: color for key, _, color in LABELS if color}}, ensure_ascii=False)


def contact_atoms(bin_index: int | None = None, label: str | None = None) -> str:
    """🎯 光らせる原子: 📏 の棒（SSIS の bin_index）と 🏷️ の種類（SSIS の labels）の、選んだほうに当てはまる接触の原子の座標。
    両方なら両方に当てはまる接触だけ。3Dmol が光らせるのは最短から LINES 件の接触まで。"""
    if bin_index is None and label is None:
        raise ValueError('pick a 📏 bar or a 🏷️ kind')
    report = tools.geometry(_SHOWN['structure'], distance_bin=0.1, top=LINES,
                            bin_index=None if bin_index is None else int(bin_index), labels=None if label is None else (label,))
    return json.dumps({'bin': report.get('listed_bin'), 'label': label, 'contacts': report['listed_contacts'],
                       'listed': len(report['contacts']),
                       'atoms': [[atom[axis] for axis in 'xyz'] for atom in report['atom_references'].values()]})
