"""Journal du 03/12/26 (1.46.5, téléphone en voiture) — corrections de la 1.46.6.
 1. 15h28:37 : « C'est quoi mon planning ce soir ? » à 15h28 → « trois rendez-vous sans heure et six tâches » : le rendez-vous
    de 16h00 oublié. → pour aujourd'hui, crm_agenda dit aussi ce qui reste à venir à l'heure qu'il est.
 2. 15h28:50 : « Indique-moi mes rendez-vous » pris pour une écriture : crm_noter exigé par le verrou de vérité, et Gemini a
    préparé une « Visite » chez un client « Inconnu », puis s'est tu. → une question sur sa journée exige crm_agenda.
 3. 10h40:41 : deux fois sans outil, l'appli a posé à l'analyste du CRM la question « Ce n'est pas ça. » (sa dernière phrase),
    et Claude a dû redemander « tu cherchais quoi exactement ? ». → ses phrases d'avant dans la discussion l'accompagnent.
"""
import asyncio
from playwright.async_api import async_playwright

results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('✅' if ok else '❌'), name, '' if ok else detail, flush=True)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream', '--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(bypass_csp=True, viewport={'width': 1280, 'height': 800}, permissions=['microphone', 'camera'])
        await ctx.add_init_script("localStorage.setItem('wilson.settings', JSON.stringify({apiKey:'AIzaTESTTESTTESTTESTTESTTESTTEST', camera:false, listenMode:'toujours', v:3}));")
        page = await ctx.new_page(); logs = []
        page.on('console', lambda m: logs.append(m.text)); page.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))
        await page.route('**/generativelanguage.googleapis.com/**', lambda r: asyncio.ensure_future(r.abort()))
        await page.goto('http://127.0.0.1:8765/index.html')
        await page.wait_for_function('window.wilson && wilson.state === "veille"', timeout=20000)

        # ---------- 1. crm_agenda d'aujourd'hui : ce qui reste à venir à l'heure qu'il est ----------
        r = await page.evaluate("""(async () => { const W = wilson, C = W.crm, a0 = C.agenda;
          const rdv = [{ heure: '0h00', contact: 'M A', societe: 'SOC A' }, { heure: '23h59', contact: 'M B', societe: 'SOC B' }, { heure: '', contact: 'M C', societe: 'SOC A' }];
          C.agenda = async () => ({ ok: true, rdv, texte: "Aujourd'hui : 3 rendez-vous." });
          try {
            const auj = await W._journee("aujourd'hui"), dem = await W._journee('demain');
            const n = new Date(); return { auj: auj.texte, dem: dem.texte, bord: n.getHours() === 0 && n.getMinutes() === 0 || n.getHours() === 23 && n.getMinutes() === 59 };
          } finally { C.agenda = a0; } })()""")
        check('15h28:37 : aujourd\'hui, la journée dit l\'heure et ce qui reste à venir (rendez-vous de 23h59), et ce qui est passé (0h00)', r['bord'] or ('Il est ' in r['auj'] and "encore à venir aujourd'hui : 23h59 M B (SOC B)" in r['auj'] and 'Déjà passés : 0h00 M A (SOC A)' in r['auj'] and 'Sans heure : 1' in r['auj']), r['auj'])
        check('… pour un autre jour, rien d\'ajouté', 'encore à venir' not in r['dem'], r['dem'])

        # ---------- 2. « Indique-moi mes rendez-vous » sans outil → crm_agenda, plus crm_noter ----------
        r = await page.evaluate("""(() => { const W = wilson, out = [], s0 = W.brain.sendText;
          W.brain.sendText = (t) => out.push(t);
          try {
            W._sansOutil = null; W._vvForcer('Oui, ben donne-moi mon rendez-moi mes Indique-moi mes rendez-vous.', 'À 16h, tu as rendez-vous avec monsieur Duroselle chez Hemery Hervieux, et trois autres sans heure sont prévus dans la journée.');
            const agenda = out.slice(); out.length = 0;
            W._sansOutil = null; W._vvForcer('Ajoute une tâche pour Monsieur Martin demain.', 'Je regarde.');
            return { agenda, tache: out.slice() };
          } finally { W.brain.sendText = s0; W._sansOutil = null; } })()""")
        check('15h28:50 : « Indique-moi mes rendez-vous » sans outil → crm_agenda exigé, plus crm_noter', any('Appelle maintenant crm_agenda' in t for t in r['agenda']) and not any('crm_noter' in t for t in r['agenda']), str(r['agenda'])[:300])
        check('… une vraie écriture exige toujours crm_noter', any('Appelle maintenant crm_noter' in t for t in r['tache']), str(r['tache'])[:300])

        # ---------- 3. Deux fois sans outil : la question à l'analyste garde ses phrases d'avant ----------
        r = await page.evaluate("""(() => { const W = wilson, s0 = W.brain.sendText, a0 = W._analyseDirecte, h0 = W._heard, c0 = W._convAt, q = [];
          Object.defineProperty(W.crm, 'on', { get: () => true, configurable: true });
          W.brain.sendText = () => {}; W._analyseDirecte = (x) => q.push(x);
          try {
            const t = performance.now(); W._convAt = t - 60000;
            W._heard = [{ t: t - 90000, text: 'Phrase d\\'une autre discussion.', n: 1 },
              { t: t - 30000, text: 'Il y a un client qui s\\'appelle David, à la prison de Rennes, mais ce n\\'est pas écrit prison dans le CRM.', n: 2 },
              { t: t - 10000, text: 'Bah, je vais te le dire. J\\'ai des sorties, quelque chose comme ça.', n: 3 },
              { t: t - 1000, text: 'Ce n\\'est pas ça.', n: 4 }];
            W._sansOutil = null; W._vvForcer('Ce n\\'est pas ça.', 'D\\'accord.'); W._vvForcer('Ce n\\'est pas ça.', 'Je cherche.');
            W._heard = [{ t: performance.now(), text: 'Quels clients ont commandé du joint ce mois-ci ?', n: 5 }];
            const seule = W._questionAvecSuite('Quels clients ont commandé du joint ce mois-ci ?');
            return { q, seule };
          } finally { W.brain.sendText = s0; W._analyseDirecte = a0; W._heard = h0; W._convAt = c0; delete W.crm.on; W._sansOutil = null; } })()""")
        q = r['q'][0] if r['q'] else ''
        check('10h40:41 : « Ce n\'est pas ça. » part à l\'analyste avec ses phrases d\'avant (David, prison de Rennes)', q.startswith("Ce n'est pas ça.") and 'David' in q and 'prison de Rennes' in q and 'sorties' in q, q)
        check('… sans les phrases d\'une autre discussion', 'autre discussion' not in q, q)
        check('… une question seule reste telle quelle', r['seule'] == 'Quels clients ont commandé du joint ce mois-ci ?', r['seule'])

        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur de page', not errs, str(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications réussies")
    raise SystemExit(0 if all(results) else 1)

asyncio.run(main())
