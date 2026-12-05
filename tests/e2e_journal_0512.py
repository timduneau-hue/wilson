"""Journal du 05/12/26 (tablette, 1.46.7) — remarque de Timothée : « elle bug complètement en ce moment, reste figée, je suis
obligé de la redémarrer souvent ». Correction de la 1.46.8.
 1. 03/12/26 : 56 gels de la page de 10 à 75 s, appli au premier plan, rangés à tort en « Appli en arrière-plan ou écran
    éteint » (tout retard de plus de 10 s l'était) → maintenant « Tablette figée pendant … s », comptés dans l'onglet État.
 2. Les mêmes gels faisaient relancer l'analyse du regard (« plus de réponse de l'analyse depuis 8 s », 69 fois le 03/12) :
    chaque relance recharge ses modèles et charge encore plus la tablette → plus de relance après un gel de la page.
 3. 3 gels en 15 min → page rechargée dès qu'il est en veille (jamais en discussion), une fois par 30 min au plus.
 4. Onglet État : gels et mémoire de la page ; une ligne « Santé » toutes les 30 min.
Pas de modèle de vision : faux worker qui répond à chaque image (fausse caméra de Chromium).
"""
import asyncio, os
from playwright.async_api import async_playwright

results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('✅' if ok else '❌'), name, '' if ok else detail, flush=True)

FAUX = """(() => {
  window.__workers = 0;
  class FauxWorker {
    constructor() { window.__workers++; setTimeout(() => this.onmessage && this.onmessage({ data: { type: 'ready', mode: 'regard', delegate: 'CPU', gazeReady: true } }), 20); }
    postMessage(m) { try { m.bmp && m.bmp.close(); } catch (_) {}
      setTimeout(() => this.onmessage && this.onmessage({ data: { type: 'result', ms: 5, light: 0.5, mn: 0, boxes: [], faces: [] } }), 5); }
    terminate() {}
  }
  window.FauxWorker = FauxWorker;
})();"""

GELER = "(ms) => { const t = performance.now(); while (performance.now() - t < ms) {} }"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(bypass_csp=True, viewport={'width': 1280, 'height': 800}, permissions=['microphone', 'camera'])
        await ctx.add_init_script("localStorage.setItem('wilson.settings', JSON.stringify({apiKey:'AIzaTESTTESTTESTTESTTESTTESTTEST', camera:false, listenMode:'toujours', v:3}));")
        await ctx.add_init_script(FAUX)
        page = await ctx.new_page(); logs = []
        page.on('console', lambda m: logs.append(m.text)); page.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))
        await page.route('**/generativelanguage.googleapis.com/**', lambda r: asyncio.ensure_future(r.abort()))
        await page.goto('http://127.0.0.1:8765/index.html')
        await page.wait_for_function('window.wilson && wilson.state === "veille"', timeout=20000)
        await page.evaluate("""() => { wilson._rechargerPage = () => { window.__recharges = (window.__recharges || 0) + 1; }; wilson._shownAt = 0; try { sessionStorage.removeItem('wilson.gelRecharge'); } catch (_) {}
          // (état figé pour l'essai : sans ça, la boucle de l'appli le change toute seule)
          window.__etat = 'veille'; Object.defineProperty(wilson, 'state', { get: () => window.__etat, set: () => {}, configurable: true }); }""")

        # 2. Vision : une analyse qui répond, puis la page gelée 9 s → pas de relance de l'analyse.
        await page.evaluate("""async () => {
          const { Vision } = await import('/js/vision.js');
          window.Worker = window.FauxWorker;
          const v = new Vision(); window.__v = v; window.__infos = [];
          v.onInfo = (m) => __infos.push(m);
          await v.start();
        }""")
        await page.wait_for_timeout(1500)
        await page.evaluate(GELER, 9000)
        await page.wait_for_timeout(1500)
        r = await page.evaluate("({ infos: __infos, restarts: __v.restarts, gels: __v.gels || 0 })")
        check('03/12 : page gelée 9 s, analyse en bonne santé → pas relancée (elle rechargerait ses modèles)', r['restarts'] == 0 and not any('analyse relancée' in m for m in r['infos']), str(r)[:300])
        check('… le gel est vu par la vision', r['gels'] >= 1, str(r))
        await page.evaluate("() => __v.stop()")

        # 1. Gel de la page au premier plan : « Tablette figée », plus « écran éteint ».
        n0 = len(logs)
        await page.evaluate(GELER, 6000)
        await page.wait_for_timeout(1500)
        nouv = [l for l in logs[n0:] if 'Tablette figée' in l or 'arrière-plan' in l]
        check('03/12 : gel de 6 s au premier plan → « Tablette figée pendant 5 à 6 s »', any('Tablette figée pendant 5 s' in l or 'Tablette figée pendant 6 s' in l for l in nouv), str(nouv))
        check('… plus rangé en « appli en arrière-plan ou écran éteint »', not any('arrière-plan' in l for l in nouv), str(nouv))

        # Gel long (> 10 s) au premier plan : figée aussi (avant : « écran éteint »).
        n0 = len(logs)
        await page.evaluate(GELER, 11000)
        await page.wait_for_timeout(1500)
        nouv = [l for l in logs[n0:] if 'Tablette figée' in l or 'arrière-plan' in l]
        check('… gel de 11 s (plus de 10 s) : « Tablette figée », plus « écran éteint »', any('Tablette figée pendant 10 s' in l or 'Tablette figée pendant 11 s' in l for l in nouv), str(nouv))

        # 3. 3e gel → rechargement en veille, une fois par 30 min.
        await page.evaluate(GELER, 7000)
        await page.wait_for_timeout(3500)
        rech = await page.evaluate("window.__recharges || 0")
        check('3 gels en 15 min, en veille → page rechargée, noté au journal', rech == 1 and any('rechargement de la page' in l and 'figée' in l for l in logs), str(rech))
        await page.evaluate("() => { wilson._gelRecharge = false; }")
        await page.evaluate(GELER, 7000)
        await page.wait_for_timeout(3000)
        rech = await page.evaluate("window.__recharges || 0")
        check('… pas une 2e fois dans les 30 min, « c\'est la tablette elle-même » noté', rech == 1 and any('la tablette elle-même' in l for l in logs), str(rech) + str([l for l in logs if 'figée' in l]))

        # Jamais pendant une discussion.
        res = await page.evaluate("""async () => {
          const W = wilson, attendre = (ms) => new Promise((ok) => setTimeout(ok, ms));
          try { sessionStorage.removeItem('wilson.gelRecharge'); } catch (_) {}
          W._gelRecharge = false; window.__recharges = 0; window.__etat = 'conversation';
          W._rechargerGel(); await attendre(2500); const pendant = __recharges;
          __etat = 'veille'; await attendre(6500); const apres = __recharges;
          delete W.state; W.state = 'veille'; return { pendant, apres }; }""")
        check('… jamais pendant une discussion, seulement une fois revenu en veille', res['pendant'] == 0 and res['apres'] == 1, str(res))

        # 4. Onglet État.
        bil = await page.evaluate("wilson.bilan()")
        check('Onglet État : gels de la tablette comptés', 'Gels de la tablette' in bil and 'depuis le démarrage' in bil['Gels de la tablette'] and ('le plus long : 10 s' in bil['Gels de la tablette'] or 'le plus long : 11 s' in bil['Gels de la tablette']), str(bil.get('Gels de la tablette')))
        check('Onglet État : mémoire de la page', 'Mémoire de la page' in bil and 'Mo' in bil['Mémoire de la page'], str(bil.get('Mémoire de la page')))
        check('aucune erreur de page', not any(l.startswith('PAGEERROR') for l in logs), str([l for l in logs if l.startswith('PAGEERROR')])[:300])
        await b.close()

asyncio.run(main())
print(f"\n{sum(results)}/{len(results)} vérifications OK")
if not all(results): raise SystemExit(1)
