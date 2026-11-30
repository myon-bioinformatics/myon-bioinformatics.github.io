"""Publish the music editor and Tone.js player around Ironmate’s composition model."""
import argparse
from html import escape, unescape
from pathlib import Path
import re
import shutil

_FRAME = re.compile(r'(<section id="browser-tools"[^>]*><template><iframe[^>]*\bsrcdoc=")([^"]*)(")')


EDITOR_HTML = """<section id="composition" data-music-editor data-ui-records>
        <h2>🎵 音楽工房</h2>

        <label>歌詞<textarea id="song-lyrics" data-ui-draft="ironmate-song-lyrics" rows="4"></textarea></label>
        <label>パート別コード進行（パート名 = ローマ数字）<textarea id="song-parts" data-ui-draft="ironmate-song-parts" rows="3">Aメロ = I V vi IV
サビ = IV V I I</textarea></label>
        <label>曲順（空白区切り）<input id="song-order" data-ui-draft="ironmate-song-order" value="Aメロ サビ サビ"></label>
        <button id="song-arrange">曲順に展開</button>
        <ol class="ui-current-items" id="song-sections" aria-label="曲順"></ol>
        <label>曲全体のコード進行<textarea id="song-progression" rows="2" readonly></textarea></label>
        <fieldset id="song-audio" hidden><legend>曲を試聴</legend>
          <label>キー<select id="song-key" data-ui-draft="ironmate-song-key"><option>C</option><option>D</option><option>E</option><option>F</option><option>G</option><option>A</option><option>B</option></select></label>
          <label>BPM<input type="number" id="song-bpm" data-ui-draft="ironmate-song-bpm" value="120" min="30" max="300" required></label>
          <button id="song-play">▶ 曲順で試聴</button><button id="song-stop">■ 停止</button>
        </fieldset>
        <p id="song-status" role="status"></p>
      </section>"""

_LISTEN = re.compile(r'(<section id="listen"[^>]*><template>)(.*?)(</template></section>)', re.DOTALL)
_LISTEN_ENTRY = ('<main class="ui-page"><a href="#composition">🎵 作曲する・試聴する</a></main>'
                 '<script>if (location.hash.split("?")[0] === "#listen") location.replace("#composition");</script>')


def join_listen(shell):
    """Put one listen panel after the existing Studio iframe, not in another copy of the Studio."""
    frame, listen = _FRAME.search(shell), _LISTEN.search(shell)
    if not frame or not listen or 'id="listen-lab"' not in listen[2]:
        raise ValueError("The staged Studio needs the generated listen panel")
    end = frame.end()
    close = "></iframe></template></section>"
    if not shell.startswith(close, end):
        raise ValueError("Unexpected staged Studio frame shape")
    insert = end + len("></iframe>")
    # The outer document owns the player and its relative URLs. The Studio's srcdoc and CSP stay untouched.
    edits = [(insert, insert, listen[2]), (listen.start(2), listen.end(2), _LISTEN_ENTRY)]
    for start, stop, replacement in sorted(edits, reverse=True):
        shell = shell[:start] + replacement + shell[stop:]
    return shell


def publish(site):
    """🎵 Returns True when the player was attached. ⏸ Until Ironmate's default branch has the arrangement editor (a pull
    request preview stages it from its branch), there is nothing to attach: the deploy goes on without audio. The editor is
    Browser Tools, framed in tools/index.html; the player loads from its folder (``/tools/browser-tools/audition.mjs``)."""
    directory, shell = site / "tools/browser-tools", site / "tools/index.html"
    html = shell.read_text(encoding="utf-8") if shell.is_file() else ""
    frame = _FRAME.search(html)
    page = unescape(frame[2]) if frame else ""
    # The standalone provider links to the hosted editor from this section.
    page = re.sub(r'<section id="composition" data-ironmate-composition>.*?</section>',
                  lambda _: EDITOR_HTML, page, count=1, flags=re.DOTALL)
    if 'id="song-audio"' not in page:
        print("⏸ 🎵 Ironmate's arrangement editor is not staged yet: no audition player")
        return False
    if not (directory / "async-task.js").is_file():
        raise ValueError("The staged Ironmate tools must include async-task.js")
    shutil.copyfile(Path(__file__).with_name("audition.mjs"), directory / "audition.mjs")
    page = page.replace("</body>", '<script type="module" src="/tools/browser-tools/audition.mjs"></script></body>', 1)
    # Keep the shared screen's title and listening panel in sync with in-frame navigation.
    page = re.sub(r'<a href="#(composition|digest|features|brand)">',
                  r'<a target="_top" href="/tools/#\1">', page)
    attached = html[:frame.start(2)] + escape(page) + html[frame.end(2):]
    shell.write_text(join_listen(attached), encoding="utf-8")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path, help="path to the staged site")
    publish(parser.parse_args().site)
