"""🖼️ #866: the front shelf's moving GIF thumbnails show a still first frame when the reader asks for reduced motion.

CSS (animation-duration, animation-play-state) cannot stop a GIF, so each thumbnail is wrapped in <picture> whose
<source media="(prefers-reduced-motion: reduce)"> is the GIF's own first frame, stored beside it as 01.png."""
import importlib.util
import os
import re
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GIF = re.compile(r'<img src="\./(media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.gif)"[^>]*>')
WRAPPED = re.compile(r'<picture><source media="\(prefers-reduced-motion: reduce\)" srcset="\./(media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.png)"[^>]*>'
                     r'<img src="\./(media/guide-demos/[a-z0-9_.-]+/[0-9]{2}\.gif)"[^>]*></picture>')


@pytest.fixture(scope='module')
def pages():
    spec = importlib.util.spec_from_file_location('project_pages', ROOT / 'scripts/project_pages.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='module')
def site(pages):
    folder = Path(tempfile.mkdtemp(prefix='reduced-motion-'))
    return pages.stage_once(folder)


def test_every_stored_poster_is_the_first_frame_of_its_gif():
    image_module = pytest.importorskip('PIL.Image')
    gifs = sorted((ROOT / 'media/guide-demos').glob('*/01.gif'))
    assert gifs
    for gif in gifs:
        poster = gif.with_suffix('.png')
        assert poster.is_file(), poster
        with image_module.open(gif) as animation:
            animation.seek(0)
            first = animation.convert('RGB')
        with image_module.open(poster) as still:
            assert still.format == 'PNG' and still.size == first.size
            assert still.convert('RGB').tobytes() == first.tobytes(), poster
        assert not getattr(image_module.open(poster), 'is_animated', False)


def test_front_shelf_thumbnails_offer_the_still_poster_for_reduced_motion(site):
    page = (site / 'index.html').read_text(encoding='utf-8')
    gifs = GIF.findall(page)
    assert gifs, 'the front shelf shows guide GIF thumbnails'
    wrapped = WRAPPED.findall(page)
    assert len(wrapped) == len(gifs)
    for poster, gif in wrapped:
        assert poster == gif.removesuffix('.gif') + '.png'
        assert (site / poster).is_file() and (site / gif).is_file()
    # every thumbnail sits inside its picture: no bare GIF <img> is left on the shelf
    assert page.count('<picture><source media="(prefers-reduced-motion: reduce)"') == len(gifs)
    # intrinsic width/height match the actual published PNG/GIF dimensions (no 144x96 aspect mismatch, #853)
    import struct
    for match in re.finditer(r'<picture><source media="\(prefers-reduced-motion: reduce\)" srcset="\./(media/guide-demos/[^"]+\.png)"([^>]*)>'
                             r'<img src="\./(media/guide-demos/[^"]+\.gif)"([^>]*)></picture>', page):
        poster, src_attrs, _, img_attrs = match.groups()
        head = (site / poster).read_bytes()[:24]
        w, h = struct.unpack('>II', head[16:24])
        assert f'width="{w}" height="{h}"' in src_attrs, (poster, src_attrs)
        assert f'width="{w}"' in img_attrs and f'height="{h}"' in img_attrs, (poster, img_attrs)


def test_a_thumbnail_without_a_published_poster_stays_a_plain_gif(pages, tmp_path):
    tag = '<span class="ui-console-screen"><img src="./media/guide-demos/onto/01.gif" alt="" width="144" height="96" loading="lazy" decoding="async"></span>'
    assert pages.reduced_motion_posters(tag, tmp_path) == tag
    (tmp_path / 'media/guide-demos/onto').mkdir(parents=True)
    (tmp_path / 'media/guide-demos/onto/01.png').write_bytes(b'\x89PNG')
    wrapped = pages.reduced_motion_posters(tag, tmp_path)
    assert wrapped.startswith('<span class="ui-console-screen"><picture><source media="(prefers-reduced-motion: reduce)" '
                              'srcset="./media/guide-demos/onto/01.png"><img src="./media/guide-demos/onto/01.gif"')
    assert wrapped.endswith('</picture></span>')
    # valid PNG IHDR header updates both <source> and <img> to the actual intrinsic ratio
    import struct
    ihdr = b'\x89PNG\r\n\x1a\n' + struct.pack('>I4sII5B', 13, b'IHDR', 720, 512, 8, 2, 0, 0, 0)
    (tmp_path / 'media/guide-demos/onto/01.png').write_bytes(ihdr)
    sized = pages.reduced_motion_posters(tag, tmp_path)
    assert 'srcset="./media/guide-demos/onto/01.png" width="720" height="512">' in sized
    assert 'width="720"' in sized and 'height="512"' in sized and 'width="144"' not in sized and 'height="96"' not in sized


def test_reduced_motion_browser_loads_the_poster_and_default_loads_the_gif(site):
    from btk import serve_static
    sync_api = pytest.importorskip('playwright.sync_api')
    with serve_static(site) as origin, sync_api.sync_playwright() as playwright:
        chrome = os.environ.get('STUDIO_CHROME')
        browser = (playwright.chromium.launch(executable_path=chrome) if chrome
                   else playwright.chromium.launch(channel='chromium'))
        try:
            for motion, suffix in (('reduce', '.png'), ('no-preference', '.gif')):
                page = browser.new_page(viewport={'width': 1280, 'height': 900}, reduced_motion=motion)
                page.goto(origin + '/index.html')
                images = page.locator('#projects-shelf .ui-console-screen picture img')
                if images.count() == 0:
                    images = page.locator('.ui-console-screen picture img')
                assert images.count() > 0
                for i in range(images.count()):
                    images.nth(i).scroll_into_view_if_needed()
                page.wait_for_function("suffix => [...document.querySelectorAll('.ui-console-screen picture img')]"
                                       ".every(img => img.complete && img.currentSrc.endsWith(suffix))", arg=suffix)
                page.close()
        finally:
            browser.close()
