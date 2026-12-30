// The workshop's explanatory manuscript, not its live app or user data.
// The build places this module alongside the source JSON. It is imported only
// after an explicit request. The editor shares the document renderer and save
// provider; none of a workshop's operational data is copied or replaced.
import {pythonRoom} from '../vendor/pswb/js/async-task.js';
import {downloadText} from '../vendor/pswb/js/records.js';

let editor, room, booting, selected, initial, revision = 0, loading;
const el = (tag, text, attributes = {}) => {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text) node.textContent = text;
  return node;
};
const button = text => el('button', text, {type:'button', class:'ui-button'});
const render = async text => {
  room ??= pythonRoom({runtime: CONFIG.pyodide, sources: CONFIG.sources, module:'makimono_pyodide'});
  if (!room.ready) await (booting ??= room.boot().finally(() => { booting = undefined; }));
  return JSON.parse(await room.call('invoke_json', ['rich_markdown', 'preview', JSON.stringify({args:[text, CONFIG.languages, false]})]));
};
const check = text => {
  if (new TextEncoder().encode(text).length > CONFIG.manuscript_mib * 2 ** 20)
    throw new Error(CONFIG.manuscript_mib + ' MiB');
};
const draw = async () => {
  const {box, status, frame, dialog} = editor;
  const text = box.value, request = ++revision, tool = selected;
  status.textContent = '原稿を描画中（端末内のみ）';
  try {
    check(text);
    const drawn = await render(text);
    if (revision !== request || selected !== tool || box.value !== text || !dialog.open) return;
    // The existing renderer handles escaped source and refuses unfinished
    // fences. Keep its result in a scriptless, opaque-origin preview. Links
    // are visible as text but cannot navigate or submit input.
    const template = document.createElement('template');
    template.innerHTML = drawn;
    for (const a of template.content.querySelectorAll('a')) a.removeAttribute('href');
    frame.srcdoc = '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data: blob:; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
      + '<meta name="viewport" content="width=device-width, initial-scale=1"><style>'
      + CONFIG.css + '</style><article>' + template.innerHTML + '</article>';
    frame.hidden = false;
    status.textContent = 'プレビューを更新しました。工房本体への反映は行いません。';
  } catch (error) {
    if (revision === request) status.textContent = '⚠️ ' + String(error?.message ?? error);
  }
};
function create() {
  const dialog = el('dialog', '', {class:'local-manuscript-dialog', 'aria-labelledby':'local-manuscript-title'});
  const title = el('h2', '', {id:'local-manuscript-title'});
  const note = el('p', '公開されている説明原稿の編集・プレビュー・保存です。入力済みの計算式、曲、様式、ゲーム等の操作データには反映しません。変更は送信されません。');
  const box = el('textarea', '', {id:'local-manuscript-source', class:'ui-input', spellcheck:'false', autocomplete:'off',
    autocapitalize:'off', 'aria-label':'説明原稿（Markdown＋TOON）', 'data-chrome-private':''});
  const frame = el('iframe', '', {title:'説明原稿のプレビュー', sandbox:'', referrerpolicy:'no-referrer'});
  frame.hidden = true;
  const actions = el('div', '', {class:'ui-studio-row'});
  const preview = button('プレビュー'), save = button('Markdownを保存'), close = button('閉じる');
  const status = el('p', '', {role:'status', 'aria-live':'polite'});
  actions.append(preview, save, close);
  dialog.append(title, note, box, actions, status, frame);
  document.body.append(dialog);
  box.addEventListener('input', () => {
    ++revision; frame.hidden = true; status.textContent = '編集中。プレビューで確認できます。';
  });
  preview.addEventListener('click', draw);
  save.addEventListener('click', () => {
    try { check(box.value); downloadText(selected + '-manuscript.md', box.value, 'text/markdown;charset=utf-8');
      status.textContent = 'Markdownを保存しました。'; }
    catch (error) { status.textContent = '⚠️ ' + String(error?.message ?? error); }
  });
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    ++revision; frame.hidden = true; frame.removeAttribute('srcdoc');
    loading?.controller.abort();
    loading = undefined;
    box.disabled = preview.disabled = save.disabled = selected === undefined;
  });
  return {dialog,title,box,status,preview,save,frame};
}
export function closeForRoute(tool) {
  if (editor?.dialog.open && (loading?.tool || selected) !== tool) editor.dialog.close();
}
export async function openManuscript(tool) {
  if (!Object.hasOwn(CONFIG.files, tool)) return;
  editor ??= create();
  const {dialog,title,box,status,preview,save,frame} = editor;
  if (loading) return;
  if (selected === tool && initial !== undefined) {
    if (!dialog.open) dialog.showModal();
    return;
  }
  if (selected && box.value !== initial &&
      !confirm('編集中の説明原稿を別の工房の原稿で置き換えますか？')) return;
  const controller = new AbortController();
  const task = loading = {tool, controller};
  const timer = setTimeout(() => controller.abort(), 15000);
  const request = ++revision;
  if (!dialog.open) dialog.showModal();
  box.disabled = preview.disabled = save.disabled = true;
  status.textContent = '公開原稿を読み込み中';
  title.textContent = '工房の説明原稿を編集';
  frame.hidden = true; frame.removeAttribute('srcdoc');
  try {
    const response = await fetch(new URL(CONFIG.files[tool], location.href), {signal: controller.signal});
    if (!response.ok) throw new Error('公開原稿を読み込めませんでした。');
    const {text} = await response.json();
    if (typeof text !== 'string') throw new Error('公開原稿を読み込めませんでした。');
    if (request !== revision || loading !== task || !dialog.open) return;
    check(text);
    initial = text; selected = tool;
    box.value = text;
    title.textContent = text.split('\n', 1)[0].replace(/^#\s+/, '') + '：説明原稿を編集';
    status.textContent = '編集またはプレビューを選択してください。';
  } catch (error) {
    if (request === revision) {
      status.textContent = '⚠️ ' + String(error?.message ?? error) + (selected ? ' 元の原稿を保持しました。' : '');
      if (selected) title.textContent = initial.split('\n', 1)[0].replace(/^#\s+/, '') + '：説明原稿を編集';
    }
  } finally {
    clearTimeout(timer);
    if (loading === task) {
      loading = undefined;
      box.disabled = preview.disabled = save.disabled = selected === undefined;
    }
  }
}
