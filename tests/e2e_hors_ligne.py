"""« Hors ligne » à tort (remarque de Timothée du 01/12/26, tablette : « pas de réseau » alors qu'il y en a ; onglet État :
« Réseau : hors ligne »). Android dit parfois « hors ligne » (navigator.onLine faux) alors que le Wi-Fi marche : Wilson
demande alors à Google avant de croire à une coupure. Vraie coupure (Google injoignable) : comme avant."""
import asyncio, re, json, os
from playwright.async_api import async_playwright

S = os.path.dirname(os.path.abspath(__file__))
results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('✅' if ok else '❌'), name, detail, flush=True)

GAZE = """window.__look = false; window.__off = false;
Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => !window.__off });
setInterval(() => { const v = window.wilson && wilson.vision; if (!v) return;
  v.gazeReady = true; v.modelsDone = true; v.forceLook = false;
  v.looking = !!window.__look; if (window.__look) v.lookAt = v.sureAt = performance.now(); v.faceAt = performance.now(); v.hasPerson = true; }, 30);"""
SONDE = re.compile(r'^https://generativelanguage\.googleapis\.com/$')


async def ouvrir(ctx, google_repond, conns, sondes):
    page = await ctx.new_page(); logs = []
    await page.route(re.compile(r'.*/vendor/(face_detection|models|mediapipe)/.*'), lambda r: asyncio.ensure_future(r.abort()))
    page.on('console', lambda m: logs.append(m.text)); page.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))
    async def sonde(route):
        sondes.append(1)
        if google_repond['ok']: await route.fulfill(status=404, body='')
        else: await route.abort('internetdisconnected')
    await page.route(SONDE, sonde)
    def handler(ws):
        conn = {'ws': ws}; conns.append(conn)
        def on_msg(m):
            d = json.loads(m)
            if 'setup' in d: ws.send(json.dumps({'setupComplete': {}}))
        ws.on_message(on_msg)
    await page.route_web_socket(re.compile(r'.*generativelanguage\.googleapis\.com.*'), handler)
    await page.goto('http://127.0.0.1:8765/index.html')
    await page.wait_for_function('window.wilson && wilson.state === "veille"', timeout=20000)
    await page.wait_for_timeout(500)
    return page, logs


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
            f'--use-file-for-fake-audio-capture={S}/fixtures/bursts.wav', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(bypass_csp=True, viewport={'width': 1280, 'height': 800}, permissions=['microphone', 'camera'], service_workers='block')
        await ctx.add_init_script("localStorage.setItem('wilson.settings', JSON.stringify({apiKey:'AIzaTESTTESTTESTTESTTESTTESTTEST', listenMode:'regard', convTimeout: 12, v:3}));")
        await ctx.add_init_script(GAZE)

        # 1. Android dit « hors ligne », mais Google répond : Wilson ne le croit pas.
        g = {'ok': True}; conns = []; sondes = []
        page, logs = await ouvrir(ctx, g, conns, sondes)
        await page.evaluate("window.__off = true; window.dispatchEvent(new Event('offline'))")
        await page.wait_for_timeout(800)
        badge = await page.evaluate("document.getElementById('badge').hidden ? '' : document.getElementById('badge').textContent")
        check('Android dit « hors ligne » en veille, Google répond : pas de « Plus de réseau »', 'réseau' not in badge.lower() and len(sondes) >= 1 and any('mais Google répond' in l for l in logs), f'badge « {badge} », {len(sondes)} essai(s)')
        await page.evaluate("window.__look = true")
        await page.wait_for_function('wilson.state === "conversation"', timeout=10000)
        check('… regardé : la discussion s\'ouvre quand même (plus de « Pas d\'Internet »)', len(conns) == 1 and not await page.evaluate('wilson.netWait'), f'{len(conns)} connexion(s)')
        etat = await page.evaluate("JSON.stringify(wilson.santeLignes())")
        check('… onglet État : « hors ligne selon Android, mais Google répond »', 'mais Google répond' in etat, etat[:200])
        await page.wait_for_timeout(500)
        await page.evaluate("window.dispatchEvent(new Event('offline'))")
        await page.wait_for_timeout(800)
        check('… « hors ligne » pendant la discussion, Google répond : discussion gardée, pas de coupure', await page.evaluate('wilson.state === "conversation" && !wilson.netWait'))
        # La coupure (vraie ou non) arrive quand même : la reprise demande à Google au lieu d'attendre Android pour toujours.
        await page.evaluate("wilson._netLost('test')")
        await page.wait_for_function('!wilson.netWait', timeout=10000)
        check('… coupure en cours alors qu\'Android dit encore « hors ligne » : reprise dès que Google répond', len(conns) >= 2, f'{len(conns)} connexion(s)')
        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript', not errs, '; '.join(errs)[:300])
        await page.close()

        # 2. Vraie coupure : Android dit « hors ligne » et Google ne répond pas → comme avant.
        g = {'ok': False}; conns = []; sondes = []
        page, logs = await ouvrir(ctx, g, conns, sondes)
        await page.evaluate("window.__off = true; window.dispatchEvent(new Event('offline'))")
        await page.wait_for_function("!document.getElementById('badge').hidden && /réseau/i.test(document.getElementById('badge').textContent)", timeout=6000)
        check('Vraie coupure (Google injoignable) : « Plus de réseau », comme avant', True)
        await page.evaluate("window.__look = true")
        await page.wait_for_function("/Internet/.test(document.getElementById('badge').textContent)", timeout=8000)
        n = len(sondes); await page.wait_for_timeout(3000)
        check('… regardé : « Pas d\'Internet », aucune connexion tentée', len(conns) == 0 and await page.evaluate('wilson.state') == 'veille', f'{len(conns)} connexion(s)')
        check('… pas d\'essai à chaque regard (10 s entre deux essais ratés)', len(sondes) - n <= 1, f'+{len(sondes) - n} essai(s) en 3 s')
        etat = await page.evaluate("JSON.stringify(wilson.santeLignes())")
        check('… onglet État : « hors ligne »', 'hors ligne' in etat and 'Google répond' not in etat)
        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript (vraie coupure)', not errs, '; '.join(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications OK")
    if not all(results): raise SystemExit(1)

asyncio.run(main())
