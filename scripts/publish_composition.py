"""Attach Portfolio's local Tone.js player to Ironmate's arrangement editor (the one screen's framed #browser-tools)."""
import argparse
from html import escape, unescape
from pathlib import Path
import re
import shutil

_FRAME = re.compile(r'(<section id="browser-tools"[^>]*><template><iframe[^>]*\bsrcdoc=")([^"]*)(")')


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
