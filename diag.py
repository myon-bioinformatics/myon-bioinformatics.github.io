import collections, json, re, sys, time
from playwright.sync_api import sync_playwright
STILL='@media screen{.ui-nav-all:not(:has(:checked))~.ui-nav-section:not([open]) *{animation:none!important}}'
MARK=re.compile(r'\.ui-nav-sections:has\(>\[data-ui-nav-at="\d+"\]\[open\]\)>\.ui-navbar li:nth-child\(\d+\)>a')
HEAVY='.ui-nav-sections:has(>.ui-nav-all>:checked)>.ui-nav-section::details-content{content-visibility:visible}'
def flat(t):   # the page as it was: no sections at all
    t=re.sub(r'<label class="ui-nav-all">.*?</label>','',t); t=re.sub(r'<details class="ui-nav-section"[^>]*><summary>.*?</summary>','<div>',t)
    return t
V={ 'after': (None,False), 'after+all': (None,True),
 'nostill': (lambda t:t.replace(STILL,''),False),
 'nomark': (lambda t:MARK.sub('.zzz',t),False),
 'nomark+all': (lambda t:MARK.sub('.zzz',t),True),
 'displaynone': (lambda t:t.replace(STILL,'.ui-nav-section:not([open])::details-content{display:none}'),False),
 'opened': (lambda t:t.replace('<details class="ui-nav-section" name=','<details open class="ui-nav-section" data-n='),False),
 'noname': (lambda t:t.replace('<details class="ui-nav-section" name=','<details class="ui-nav-section" data-n='),False),
 'noscrolltl': (lambda t:t.replace('</head>','<style>*{animation-timeline:auto!important;animation:none!important}</style></head>',1),False),
 'nosticky': (lambda t:t.replace('</head>','<style>.ui-navbar{position:static!important}</style></head>',1),False)}
def summary(path):
    d=collections.Counter(); n=collections.Counter()
    for e in json.load(open(path))['traceEvents']:
        if e.get('ph')=='X' and e.get('dur',0)>0: d[e['name']]+=e['dur']/1e6; n[e['name']]+=1
    return ' '.join(f'{k}={v:.1f}s/{n[k]}' for k,v in d.most_common(18))
with sync_playwright() as p:
    b=p.chromium.launch(channel='chromium'); print(b.version,flush=True)
    for name,(change,every) in V.items():
        g=b.new_page(viewport={'width':1280,'height':848}); g.set_default_timeout(25000)
        if change:
            def swap(r):
                q=r.fetch(); r.fulfill(response=q,body=change(q.text()))
            g.route(re.compile(r'/tools/(#.*)?$|\.css$|views/.*\.html$'),swap)
        r=[]; t=time.time()
        try:
            g.goto('http://127.0.0.1:8943/tools/#better-than-word'); g.wait_for_function("document.querySelector('.ui-chrome[data-js]')"); g.wait_for_timeout(1000)
            if name in('after','after+all'): b.start_tracing(page=g,path='/tmp/tr.json',categories=['devtools.timeline','blink','cc','toplevel'])
            t=time.time()
            if every: g.locator('.ui-nav-all > input').check(); r.append(('all',round(time.time()-t,1)))
            g.locator('#rich-markdown-workspace > details > summary').click(); r.append(('open',round(time.time()-t,1)))
            g.locator('#rich-markdown-source').press('Control+End'); r.append(('press',round(time.time()-t,1)))
            f=g.evaluate("async()=>{const t=performance.now();for(let i=0;i<30;i++)await new Promise(requestAnimationFrame);return Math.round(performance.now()-t)}"); r.append(('30frames ms',f))
            g.locator('#rich-markdown-source').click(timeout=25000); r.append(('click',round(time.time()-t,1)))
        except Exception as e: r.append(('ERR',round(time.time()-t,1),str(e).split('\n')[0][:80]))
        print(name,r,flush=True)
        if name in('after','after+all'):
            try: b.stop_tracing(); print('   ',summary('/tmp/tr.json'),flush=True)
            except Exception as e: print('trace',e)
        g.close()
