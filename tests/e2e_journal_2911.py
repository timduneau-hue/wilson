"""Journal du 29/11/26 (tablette, 1.45.36) — corrections de la 1.45.37.
 1. 10h47:49 à 10h50:34 : « Vision : plus de réponse de l'analyse depuis 8 s → analyse relancée » 20 fois de suite, puis plus
    rien : la limite de 20 relances était atteinte, et Wilson n'a plus vu qu'on le regardait jusqu'à 15h27 (discussion ouverte
    en touchant l'écran à 15h26, puis page rechargée à 15h27:26 : regard aussitôt revenu).
    → relances de suite sans résultat : 8 s pour les 3 premières, puis 1 min, sans jamais abandonner ; à la 2e, la caméra est
      rouverte aussi ; à la 5e, la page est rechargée dès que Wilson est en veille (une fois par 30 min au plus) ; le premier
      résultat remet tout à zéro.
 2. 15h28:57 : « baisse un peu » → volume_moins sur la grande lumière du salon (« n'a pas de volume ») : vérifié dans
    e2e_maison.py (luminosité baissée de 10 % par cran ; lampe sur prise : dit qu'elle ne se règle pas).
Pas de modèle de vision : l'analyse est remplacée par un faux worker qui se dit prêt mais ne rend rien (fausse caméra de Chromium).
"""
import asyncio, os
from playwright.async_api import async_playwright

S = os.path.dirname(os.path.abspath(__file__))
results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('✅' if ok else '❌'), name, '' if ok else detail, flush=True)

FAUX = """(() => {
  window.__repond = false; window.__workers = 0;
  class FauxWorker {
    constructor() { window.__workers++; setTimeout(() => this.onmessage && this.onmessage({ data: { type: 'ready', mode: 'regard', delegate: 'CPU', gazeReady: true } }), 20); }
    postMessage(m) { try { m.bmp && m.bmp.close(); } catch (_) {}
      if (window.__repond) setTimeout(() => this.onmessage && this.onmessage({ data: { type: 'result', ms: 5, light: 0.5, mn: 0, boxes: [], faces: [] } }), 5); }
    terminate() {}
  }
  window.FauxWorker = FauxWorker;
})();"""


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

        # 1. Analyse prête mais sans aucun résultat : relances espacées, caméra rouverte, jamais d'abandon.
        await page.evaluate("""async () => {
          const { Vision } = await import('/js/vision.js');
          window.Worker = window.FauxWorker;
          const v = new Vision(); window.__v = v; window.__infos = []; window.__bloq = [];
          v.delais = { relance: 300, lente: 1500 }; v.restarts = 30;          // déjà 30 relances dans la journée : plus de limite
          v.onInfo = (m) => __infos.push(m); v.onBloquee = (n) => __bloq.push(n);
          await v.start();
        }""")
        await page.wait_for_function('__bloq.length >= 1', timeout=20000)
        r = await page.evaluate("({ infos: __infos, bloq: __bloq, suite: __v._suite, bloquee: __v.bloquee, restarts: __v.restarts, workers: __workers })")
        relances = [m for m in r['infos'] if 'analyse relancée' in m]
        check('10h47-10h50 : analyse sans résultat → relancée, même après 30 relances dans la journée (plus d\'abandon à 20)', r['restarts'] >= 35 and len(relances) >= 5, str(r)[:400])
        check('… 3 relances rapprochées, puis espacées (« prochain essai dans 1 min »)', 'prochain essai dans 1 min' in relances[2] and 'prochain essai' not in relances[1], str(relances)[:400])
        check('… à la 2e relance de suite, la caméra est rouverte aussi', any('analyse toujours sans résultat après une relance → caméra rouverte' in m for m in r['infos']), str(r['infos'])[:400])
        check('… à la 5e, l\'appli est prévenue que la vision reste bloquée (une seule fois)', r['bloq'] == [5] and r['bloquee'], str(r)[:300])

        # 2. Wilson : la page est rechargée, mais seulement en veille, une fois par 30 min au plus.
        res = await page.evaluate("""async () => {
          const W = wilson, attendre = (ms) => new Promise((ok) => setTimeout(ok, ms)), out = {};
          window.__recharges = 0; W._rechargerPage = () => { __recharges++; };
          try { sessionStorage.removeItem('wilson.visionRecharge'); } catch (_) {}
          // (état figé pour l'essai : sans ça, la boucle de l'appli le change toute seule)
          const etat0 = W.state; window.__etat = 'conversation';
          Object.defineProperty(W, 'state', { get: () => window.__etat, set: () => {}, configurable: true });
          W.vision = __v;
          W._rechargerVision(); await attendre(2500); out.pendantDiscussion = __recharges;
          __etat = 'veille'; await attendre(7000); out.enVeille = __recharges;
          W._visionRecharge = false; W._rechargerVision(); await attendre(2500); out.deuxieme = __recharges;
          try { sessionStorage.removeItem('wilson.visionRecharge'); } catch (_) {}
          W._visionRecharge = false; __etat = 'conversation'; W._rechargerVision(); __v.delais = { relance: 1e9, lente: 1e9 }; __v._suite = 0;
          __etat = 'veille'; await attendre(6500); out.revenue = __recharges;
          W.vision = null; delete W.state; W.state = etat0; return out; }""")
        check('… page jamais rechargée pendant une discussion', res['pendantDiscussion'] == 0, str(res))
        check('… rechargée une fois revenu en veille, noté au journal', res['enVeille'] == 1 and any('rechargement de la page' in l for l in logs), str(res))
        check('… pas une 2e fois dans les 30 min', res['deuxieme'] == 1 and any('déjà rechargée il y a moins de 30 min' in l for l in logs), str(res))
        check('… vision revenue toute seule avant la veille : pas de rechargement', res['revenue'] == 1, str(res))

        # 3. Le premier résultat remet tout à zéro.
        await page.evaluate("__v._suite = 2; __v._lastResult = performance.now(); __v.delais = { relance: 8000, lente: 60000 }; window.__repond = true")
        await page.wait_for_function("__infos.some((m) => m.includes('de nouveau active'))", timeout=15000)
        r = await page.evaluate("({ suite: __v._suite, bloquee: __v.bloquee, d: __infos.find((m) => m.includes('de nouveau active')) })")
        check('Analyse revenue : noté au journal, compteur de relances de suite remis à zéro', r['suite'] == 0 and not r['bloquee'] and '2 relances de suite' in r['d'], str(r))
        await page.evaluate("__v.stop()")

        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript', not errs, '; '.join(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications OK")
    if not all(results): raise SystemExit(1)

asyncio.run(main())
