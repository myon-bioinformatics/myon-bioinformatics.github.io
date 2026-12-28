import re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
STILL='@media screen{.ui-nav-all:not(:has(:checked))~.ui-nav-section:not([open]) *{animation:none!important}}'
MARK=re.compile(r'\.ui-nav-sections:has\(>\[data-ui-nav-at="\d+"\]\[open\]\)>\.ui-navbar li:nth-child\(\d+\)>a')
DIV="""()=>{for(const d of document.querySelectorAll('.ui-nav-section')){const v=document.createElement('div');%s;v.append(...[...d.childNodes].slice(1));d.replaceWith(v)}}"""
css=lambda c:(lambda t:t.replace('</head>',f'<style>{c}</style></head>',1))
no=lambda s:(lambda t:t.replace(s,''))
STAR=':is(.dw-dot,.dw-cursor,.ui-tab-row){animation:none!important}'
V={ 'real': (None,None), 'real+all': (None,'ALL'),
 'nostill': (no(STAR),None), 'visible+all': (lambda t:t.replace('{content-visibility:auto;contain-intrinsic-size:auto 1000px}','{content-visibility:visible}'),'ALL'),
 'nomark': (lambda t:MARK.sub('.zzz',t),None),
 'displaynone': (lambda t:t.replace('@media screen{.ui-nav-every:checked','.ui-nav-every:not(:checked)~.ui-nav-section:not([open])::details-content{display:none}@media screen{.ui-nav-every:checked').replace(STAR,''),None),
}
def one(name):
    from playwright.sync_api import sync_playwright
    change,js=V[name]; r=[]
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chromium'); g=b.new_page(viewport={'width':1280,'height':848}); g.set_default_timeout(25000)
        if change:
            def swap(r):
                q=r.fetch(); r.fulfill(response=q,body=change(q.text()))
            g.route(re.compile(r'/tools/(#.*)?$|\.css$|views/.*\.html$'),swap)
        g.goto('http://127.0.0.1:8943/tools/#better-than-word'); g.wait_for_function("document.querySelector('.ui-chrome[data-js]')"); g.wait_for_timeout(500)
        if js: g.locator('.ui-nav-every').check(); g.wait_for_timeout(300)
        c=g.context.new_cdp_session(g); c.send('Performance.enable')
        met=lambda:{x['name']:x['value'] for x in c.send('Performance.getMetrics')['metrics']}
        a=met(); t=time.time()
        g.locator('#rich-markdown-workspace > details > summary').click(); print(name,'open',round(time.time()-t,1),end=' ',flush=True)
        g.locator('#rich-markdown-source').press('Control+End'); print('press',round(time.time()-t,1),end=' ',flush=True)
        for d in('review','standard'): g.evaluate("d=>{document.querySelector('#rich-markdown-panel').dataset.uiDesign=d;return new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}",d)
        print('designs',round(time.time()-t,1),end=' ',flush=True)
        g.locator('.ui-navbar[data-ui-look*=sections] a').nth(9).click(); print('link',round(time.time()-t,1),end=' ',flush=True); g.screenshot(); print('shot',round(time.time()-t,1),end=' ',flush=True)
        g.wait_for_timeout(700); print('top',g.evaluate("[...document.querySelectorAll('.ui-nav-section')].map(d=>d.querySelector(':scope>:is(h2,h3)')).find(h=>h.textContent.includes('グラフ'))?.getBoundingClientRect().top"),end=' ',flush=True)
        g.locator('#rich-markdown-source').fill('# a'); print('fill',round(time.time()-t,1),end=' ',flush=True)
        z=met(); print({k:round(z[k]-a[k],1) for k in('RecalcStyleCount','RecalcStyleDuration','LayoutCount','LayoutDuration')},flush=True); b.close()
def run(name):
    try: o=subprocess.run([sys.executable,__file__,name],capture_output=True,text=True,timeout=60); s=o.stdout+(o.stderr[-150:] if o.returncode else '')
    except subprocess.TimeoutExpired as e: s=(e.stdout or b'').decode()+' HUNG 60s'
    print('v_'+name,s.replace('\n',' '),flush=True)
if __name__=='__main__':
    if len(sys.argv)>1: one(sys.argv[1])
    else:
        with ThreadPoolExecutor(2) as ex: list(ex.map(run,V))
