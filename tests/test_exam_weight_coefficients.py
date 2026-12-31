"""The weight examples match their cited arithmetic, not clinical use."""
import math
import re
from fractions import Fraction
from html import unescape
from pathlib import Path

from scripts import pocket_lab
from tools import rich_markdown

ROOT = Path(__file__).resolve().parents[1]
BMI_SOURCE = "https://kennet.mhlw.go.jp/information/food/e-02-001.html"
BROCA_SOURCE = "https://www.mhlw.go.jp/web/t_doc?dataId=00tc1120&dataType=1&pageNo=1"
BROCA_VARIANTS_SOURCE = "https://www.jstct.or.jp/uploads/files/guideline/02_01_zenshochi.pdf#page=19"
ABW_VARIANTS_SOURCE = "https://www.jstct.or.jp/uploads/files/guideline/02_01_zenshochi.pdf#page=20"
ADJUSTED_SOURCE = "https://jstdm.jp/content/files/guidelines/2022AntibTDMGLExSum.pdf#page=45"


def _note(name):
    return (ROOT / f"docs/{name}-exam-formulas.md").read_text(encoding="utf-8")


def _expression(text, name, values):
    # Read the existing educational TOON fence instead of copying its coefficients.
    matches = [row for row in re.findall(r"```toon\n([^\n]+)\n```", text)
               if row.startswith(f'"{name}"*') and " = " in row]
    row, = matches
    expr = row.replace("~~", "").split(" = ", 1)[1]
    return re.sub(r'"([^"]+)"', lambda m: f"({values[m[1]]})" if m[1] in values else m[1], expr)


def test_exam_weight_coefficient_references_distinguish_scope():
    for note in ("nursing", "pharmacist", "care-worker"):
        text = _note(note)
        shown = unescape(rich_markdown.render_fragment(text, build_time={}, raw_html=True))
        assert f'href="{BROCA_SOURCE}"' in shown
        assert f'href="{BROCA_VARIANTS_SOURCE}"' in shown and "男女共通の0.90式と男女別の0.90・0.85式" in shown
        assert "一般成人の BMI 22 による標準体重とは別" in text
        assert "臨床への一般化・投与量の判断は行いません" in text
        if note == "pharmacist":
            for source in ("https://pubmed.ncbi.nlm.nih.gov/19339088/",
                           "https://jsn.or.jp/jsn_new/iryou/kaiin/free/primers/pdf/CKDguide2009.pdf#page=35",
                           "https://jsnp.org/egfr/"):
                assert f'href="{source}"' in shown
            assert "18歳以上" in shown and "1.73m²" in shown and "eCCr と別" in shown
            assert "診断・投与量の判断には使いません" in shown
        if note != "pharmacist":
            assert f'href="{BMI_SOURCE}"' in shown and "女性一般の標準体重を意味しません" in shown
        if note != "care-worker":
            assert f'href="{ADJUSTED_SOURCE}"' in shown and "任意の肥満や薬剤に使えるという意味ではなく" in shown
            assert f'href="{ABW_VARIANTS_SOURCE}"' in shown and "ABW25・ABW40・ABW50" in shown and "補正体重 ABW40" in shown
    site = (ROOT / "docs/site.md").read_text(encoding="utf-8")
    about = site.split("## ⚖️ BMI と標準体重\n", 1)[1].split("```toon", 1)[0]
    shown = unescape(rich_markdown.render_fragment(about, build_time={}, raw_html=True))
    assert f'href="{BMI_SOURCE}"' in shown and "薬剤ごとの理想体重・補正体重や小児の評価とは別" in shown


def test_exam_note_weight_coefficients_are_exact_in_aoi():
    uc = rich_markdown._equation_unitcalc()
    reg = uc.Reg()

    def check(text, label, values, result):
        expr = _expression(text, label, values)
        expected = f"({result.numerator}/{result.denominator}) kg"
        assert uc.run(f"({expr}) = {expected}", reg)[1]["equal"] is True

    for note in ("nursing", "pharmacist", "care-worker"):
        text = _note(note)
        for height in (160, 170, 180):
            check(text, "標準体重", {"身長": height}, Fraction(height - 100) * Fraction(9, 10))
            if note != "pharmacist":
                check(text, "女性標準体重", {"身長": height}, Fraction(height - 100) * Fraction(17, 20))
        if note != "care-worker":
            # Synthetic values only: independent published algebra, not a dosage or patient recommendation.
            for ideal, actual in ((55, 55), (60, 90), (65, 100)):
                check(text, "補正体重", {"標準体重": ideal, "体重": actual},
                      Fraction(ideal) + Fraction(2, 5) * (actual - ideal))


def test_workshop_adult_bmi_22_matches_aoi():
    spec = next(topic["spec"] for topic in pocket_lab.topics() if topic["id"] == "bmi")
    uc = rich_markdown._equation_unitcalc()
    reg = uc.Reg()
    # 160 cm is a synthetic arithmetic comparison, not a prescribed weight.
    for expression, reference in (("22 kg/m^2 * (160 cm)^2", "56.32 kg"),
                                  ("0.90 * (160 - 100) kg", "54 kg"),
                                  ("0.85 * (160 - 100) kg", "51 kg")):
        assert uc.run(f"{expression} = {reference}", reg)[1]["equal"] is True
    for height, mass in ((160, 60), (170, 65), (180, 80)):
        names, _ = pocket_lab.worked(spec, {"身長": height, "体重": mass})
        for key, expr, unit in (
            ("標準", f"22 kg/m^2 * ({height} cm)^2", "kg"),
            ("BMI", f"{mass} kg / ({height} cm)^2", "kg/m^2"),
        ):
            reference = uc.evaluate(expr, reg)[0] / uc.evaluate(unit, reg)[0]
            assert reference.d == uc.DIM0 and reference.r == 0
            assert math.isclose(names[key], float(reference.m), rel_tol=1e-12)
