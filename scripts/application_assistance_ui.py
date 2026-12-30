"""Anonymous local administration assistance, with Aoi's pinned rule as the only calculation source."""
import html


RECORD = "vendor/aoi_application_assistance.md"


def definition():
    from scripts.cli_support import rich_markdown as rich
    return rich.locked_record(RECORD, "application-assistance/1")


def panel(rule, source_link):
    esc = lambda v: html.escape(str(v), quote=True)
    sources = {row["id"]: row for row in rule["sources"]}
    fields = {row["id"]: row for row in rule["inputs"]}
    def amount(key, label):
        return (f'<fieldset class="application-cell"><legend>{esc(label)}（円）</legend>'
                f'<label>金額または下限<input type="number" step="1" class="ui-input" autocomplete="off" placeholder="不明なら空欄" data-assist-field="{key}-min" data-chrome-private></label>'
                f'<label>上限（幅がある場合）<input type="number" step="1" class="ui-input" autocomplete="off" placeholder="確定額なら空欄" data-assist-field="{key}-max" data-chrome-private></label></fieldset>')
    def choose(key, label, values):
        options = ''.join(f'<option value="{esc(value)}">{esc(name)}</option>' for value, name in values)
        return f'<label>{esc(label)}<select class="ui-input" data-assist-field="{key}" data-chrome-private>{options}</select></label>'
    unknown = ("", "わからない")
    source_html = ''.join(f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["label"])}</a> · {esc(s["revision"])}</li>' for s in sources.values())
    forms_html = ''.join(f'<li>{esc(row["label"])}：{esc(row["help"])} <a href="{esc(sources[row["source"]]["url"])}" target="_blank" rel="noopener noreferrer">書き方・根拠（{esc(sources[row["source"]]["label"])}）</a></li>' for row in rule["forms"])
    year = rule["tax_year"]
    # The official index, not the instruction HTML, is the destination for forms.
    # Do not infer a URL for unverified years.
    official_forms = ('<a href="https://www.nta.go.jp/taxes/shiraberu/shinkoku/syotoku/r08.htm" '
                      'target="_blank" rel="noopener noreferrer">令和8年分・国税庁の公式様式</a> · '
                      if year == 2026 else "")
    return (f'<details id="application-assistance" data-application-assistance class="ui-panel" data-chrome-private>'
            '<summary>🏛️ 行政手続の概算・必要書類</summary>'
            f'<h2>{esc(rule["title"])}</h2><p>医療費・保険金・所得など、手元の情報から対象の見込みと必要な書類を確認します。'
            '不明なら空欄のまま進められます。氏名・マイナンバーは不要です。入力・計算は端末内のみです。</p>'
            f'<p>全国共通・{year}年分 / 公式出典の確認日：{esc(rule["verified_at"])}。'
            '確認日時点の版に基づく概算であり、還付額・申告の可否・最新の法令適用を保証しません。</p>'
            '<form data-assist-form data-chrome-private><div class="application-grid">'
            + choose("year", fields["tax_year"]["label"], [unknown, (str(year), f"{year}年"), ("other", "それ以外")])
            + choose("method", fields["method"]["label"], [unknown, ("ordinary", "通常方式"), ("self-medication", "セルフメディケーション方式")])
            + amount("income", fields["total_income_yen"]["label"])
            + f'<p>{esc(fields["total_income_yen"]["help"])}</p></div>'
            '<p>対応する補填（保険金等）の目的ごとに支出を分けてください。別の支出の補填を流用しません。</p>'
            '<div data-assist-groups></div><template data-assist-template><fieldset class="application-cell" data-assist-group><legend>医療費のまとまり</legend>'
            + choose("eligible", "支払年・対象費用・負担者と生計の要件を満たすか", [unknown, ("yes", "確認済み・対象"), ("no", "対象外")])
            + amount("paid", fields["paid_yen"]["label"]) + amount("reimbursement", fields["reimbursement_yen"]["label"])
            + choose("reimbursement-status", fields["reimbursement_status"]["label"], [unknown, ("confirmed", "確定（補填なしは0円）"), ("estimated", "見込額")])
            + '<button type="button" class="ui-button" data-assist-remove>このまとまりを削除</button></fieldset></template>'
            '<button type="button" class="ui-button" data-assist-add>支出のまとまりを追加</button> '
            '<button type="submit" class="ui-button">▶ 該当・控除額を確認</button> '
            '<button type="button" class="ui-button" data-assist-clear>入力を消去</button>'
            '<p role="status" data-assist-status></p><output data-assist-result aria-live="polite"></output>'
            '<p data-assist-next></p><ul data-assist-worksheet></ul><ul data-assist-notes></ul>'
            '<button type="button" class="ui-button" data-assist-save disabled>💾 概算・根拠のメモを保存（Markdown）</button>'
            '</form><h3>必要書類と公式案内</h3><ul>' + forms_html + '</ul>'
            '<p>保存できるのは概算・根拠のメモです。工房では医療費控除の正式様式をまだ編集・出力できません。'
            '正式な書類は必要項目と確定額を確認し、国税庁の様式または作成コーナーで作成してください。</p><p>'
            + official_forms + '<a href="#better-than-word">文書生成工房（メモの編集）</a> · '
            f'<a href="{esc(rule["submission_url"])}" target="_blank" rel="noopener noreferrer">国税庁 確定申告書等作成コーナー</a></p>'
            f'<h3>公式出典</h3><ul>{source_html}</ul><a href="{esc(source_link)}" target="_blank" rel="noopener noreferrer">Aoi 正規定義・検証記録</a></details>')


SCRIPT = r"""
const application = panel.querySelector("[data-application-assistance]");
if (application) {
  const form = application.querySelector("[data-assist-form]"), groups = application.querySelector("[data-assist-groups]");
  const status = application.querySelector("[data-assist-status]"), result = application.querySelector("[data-assist-result]");
  const next = application.querySelector("[data-assist-next]"), worksheet = application.querySelector("[data-assist-worksheet]");
  const notes = application.querySelector("[data-assist-notes]"), save = application.querySelector("[data-assist-save]");
  const submit = form.querySelector("[type=submit]"), rule = config.application;
  const make = (tag, set) => Object.assign(document.createElement(tag), set);
  const field = (root, name) => root.querySelector('[data-assist-field="' + name + '"]').value;
  let generation = 0, current;
  const invalidate = () => {
    ++generation; current = undefined; save.disabled = true; submit.disabled = false;
    status.textContent = ""; result.textContent = ""; delete result.dataset.status;
    next.textContent = ""; worksheet.replaceChildren(); notes.replaceChildren();
  };
  const add = () => {
    if (groups.children.length >= 256) return;
    groups.append(application.querySelector("[data-assist-template]").content.cloneNode(true)); invalidate();
  };
  const amount = (root, name) => {
    const lo = field(root, name + "-min"), hi = field(root, name + "-max");
    if (!lo && !hi) return null;
    const parse = value => {
      if (!/^-?\d+$/.test(value) || !Number.isSafeInteger(Number(value))) throw new Error("円の整数を入力してください。");
      return Number(value);
    };
    if (!lo) throw new Error("上限を入力する場合は下限も入力してください。");
    const low = parse(lo);
    if (!hi) return low;
    const high = parse(hi);
    if (high < low) throw new Error("上限は下限以上にしてください。");
    return {min: low, max: high};
  };
  const answers = () => {
    const year = field(form, "year");
    return {tax_year: year === "other" ? 0 : year ? Number(year) : null,
      method: field(form, "method") || null, total_income_yen: amount(form, "income"),
      expense_groups: [...groups.children].map(group => {
        const eligible = field(group, "eligible");
        return {eligible: eligible ? eligible === "yes" : null, paid_yen: amount(group, "paid"),
          reimbursement_yen: amount(group, "reimbursement"), reimbursement_status: field(group, "reimbursement-status") || null};
      })};
  };
  const format = row => row.exact_integer ? row.minimum_yen.toLocaleString("ja-JP") + " 円" :
    row.minimum_yen.toLocaleString("ja-JP") + "〜" + row.maximum_yen.toLocaleString("ja-JP") + " 円";
  const applicability = {"positive-under-assumptions":"入力条件では控除額が正", "zero-under-assumptions":"入力条件では控除額なし",
    "depends-on-range":"条件・金額により控除の有無が変わる", "unknown":"未判定"};
  const states = {calculated:"入力条件に基づく計算", estimate:"条件付き概算", "needs-information":"情報不足",
    unsupported:"この年度・方式は未対応", "source-needs-review":"公式出典の再確認が必要"};
  const explanations = {"conditional-on-definition-year":"支払年が未確認。表示年度を仮定。",
    "conditional-on-ordinary-election":"通常方式を仮定。方式の選択が必要。",
    "benefit-unknown-bounded-by-purpose":"補填額が未確認のため目的別に幅を持たせました。",
    "benefit-estimated-recheck-when-final":"補填の見込額は確定後に再計算してください。",
    "income-unknown-threshold-bounded":"総所得金額等が未確認のため閾値に幅があります。",
    "fractional-yen-confirm-official-rounding":"円未満が生じています。公式端数処理をご確認ください。",
    "explicit-input-or-output-range":"幅を持つ入力または結果です。単一金額に確定していません。"};
  const show = got => {
    result.dataset.status = got.status;
    result.textContent = states[got.status] + " · " + applicability[got.applicability] +
      (got.worksheet.G ? "｜所得控除額 " + format(got.worksheet.G) + "（還付額ではない）" : "");
    for (const row of rule.outputs) {
      const value = got.worksheet[row.id];
      worksheet.append(make("li", {textContent: row.id + " " + row.label + "：" + (value ? format(value) : "未確認")}));
    }
    for (const note of got.notes) notes.append(make("li", {textContent: explanations[note] || note}));
    if (got.next_question) next.textContent = "次に確認：" + got.next_question.label + " — " + got.next_question.help;
    if (got.worksheet.G) {current = got; save.disabled = false;}
  };
  form.addEventListener("input", invalidate);
  form.addEventListener("change", invalidate);
  application.querySelector("[data-assist-add]").addEventListener("click", add);
  groups.addEventListener("click", event => {if (event.target.closest("[data-assist-remove]")) {
    event.target.closest("[data-assist-group]").remove(); invalidate();
  }});
  application.querySelector("[data-assist-clear]").addEventListener("click", () => {form.reset(); groups.replaceChildren(); add();});
  form.addEventListener("submit", async event => {
    event.preventDefault(); invalidate(); const mine = generation;
    try {
      const data = answers(); submit.disabled = true;
      status.textContent = "計算環境を準備中（端末内のみ）";
      const got = await askToon("application-assess", {rule, answers:data});
      if (mine !== generation || !panel.isConnected) return;
      status.textContent = ""; show(got);
    } catch (error) {
      if (mine !== generation || !panel.isConnected) return;
      status.textContent = "計算できません。入力金額・範囲と公式の条件を確認してください。";
    } finally {if (mine === generation) submit.disabled = false;}
  });
  save.addEventListener("click", () => {
    if (!current) return;
    const lines = ["# " + rule.title + " — 概算メモ（公式提出書類ではない）",
      rule.tax_year + "年分・公式出典確認 " + rule.verified_at, result.textContent,
      ...[...worksheet.children].map(item => "- " + item.textContent), ...[...notes.children].map(item => "- " + item.textContent),
      next.textContent, "## 公式出典", ...rule.sources.map(s => "- " + s.label + ": " + s.url)];
    downloadText("application-estimate.md", lines.join("\n") + "\n", "text/markdown");
  });
  add();
}
"""

CSS = ("[data-application-assistance]{margin-block:8px;min-width:0;overflow-wrap:anywhere}"
       "[data-application-assistance] .application-grid{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(min(100%,15rem),1fr))}"
       "[data-application-assistance] .application-cell{display:grid;gap:6px;min-width:0;border:1px solid var(--ui-border);border-radius:8px;padding:8px;margin-block:8px}"
       "[data-application-assistance] :is(label,input,select){display:block;width:100%;min-width:0;max-width:100%;box-sizing:border-box}")
