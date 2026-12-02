"""Journal du 02/12/26 (1.46.3, tablette) — corrections de la 1.46.4.
 1. 10h30:22-10h30:42 : « Wilson allume la lumière jaune » → allumée ; puis il demande de l'éteindre, mais la transcription
    n'a gardé que « jeune » : « éteindre » refusé au nom de la phrase d'avant (« sa dernière demande était … allume »),
    Wilson a dit « C'est éteint » sans rien éteindre, et il a dû redire « Non, éteins-la ».
    → une demande d'un tour précédent, déjà faite sur ce même appareil, ne s'oppose plus à une nouvelle commande pour lui ;
      le garde-fou du 05/11/26 (« éteins » puis « allumer » dans la même phrase) et celui d'un autre appareil restent.
 2. 10h21:17-10h21:40 : « Allume la télé Wilson » → télé allumée en 17 s (réveil par le réseau) ; l'outil demandé il y a plus
    de 15 s, « C'est fait » a été pris pour une annonce sans outil : commande refaite, « C'est fait » dit deux fois.
    → le résultat d'un outil rendu il y a moins de 15 s (ou un outil en cours) compte aussi.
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

        # ---------- 1. « Wilson allume la lumière jaune », puis l'éteindre (transcription « jeune ») ----------
        r = await page.evaluate("""(async () => { const W = wilson, out = {}, rep = [], cmd = [];
          const m0 = W.maison.commande, r0 = W.brain.respond, h0 = W._heard, n0 = W._turnN, f0 = W._maisonFaits;
          W.maison.commande = async (a) => { cmd.push(a.action + ' ' + a.appareil); return { ok: true, info: 'fait' }; };
          W.brain.respond = (x) => { rep.push(x[0].response.result); };
          const appel = async (id, appareil, action) => { const k = rep.length; await W._maisonCmd({ id, name: 'maison_commande', args: { appareil, action } }); return rep[k] || ''; };
          const J = 'light.lumiere_jaune_salon', G = 'light.grande_lumiere_salon';
          try {
            W._maisonFaits = []; W._turnN = 50; const t = performance.now();
            W._heard = [{ t, text: 'Wilson allume la lumière jaune.', n: 50 }];
            out.allume = await appel('a1', J, 'allumer');
            W._turnN = 51; W._heard.push({ t: performance.now(), text: 'Parle maintenant.', n: 51 });
            W._turnN = 52; W._heard.push({ t: performance.now(), text: 'jeune', n: 52 });
            out.eteint = await appel('a2', J, 'eteindre');
            W._turnN = 53;
            out.autre = await appel('a3', G, 'eteindre');                   // autre appareil : la phrase d'avant compte toujours
            // même tour : « allume » puis « éteindre » envoyé pour le même appareil → refusé (05/11/26)
            W._maisonFaits = []; W._turnN = 60; W._heard = [{ t: performance.now(), text: 'Allume la lumière jaune.', n: 60 }];
            out.meme1 = await appel('b1', J, 'allumer'); out.meme2 = await appel('b2', J, 'eteindre');
            // tour suivant, la commande d'avant pas faite (échec) : la phrase d'avant compte toujours
            W._maisonFaits = []; W._turnN = 70; W._heard = [{ t: performance.now(), text: 'Allume la lumière jaune.', n: 70 }];
            W.maison.commande = async (a) => { cmd.push(a.action + ' ' + a.appareil); return { ok: false, info: 'injoignable' }; };
            out.echec = await appel('c1', J, 'allumer');
            W.maison.commande = async (a) => { cmd.push(a.action + ' ' + a.appareil); return { ok: true, info: 'fait' }; };
            W._turnN = 71; W._heard.push({ t: performance.now(), text: 'jeune', n: 71 });
            out.apresEchec = await appel('c2', J, 'eteindre');
            out.cmd = cmd; return out;
          } finally { W.maison.commande = m0; W.brain.respond = r0; W._heard = h0; W._turnN = n0; W._maisonFaits = f0; } })()""")
        check('10h30:19 : « Wilson allume la lumière jaune » → allumée', r['allume'].startswith('OK'), r['allume'])
        check('10h30:30 : l\'éteindre au tour suivant (transcription « jeune ») → éteinte, plus refusée au nom de « allume » déjà fait', r['eteint'].startswith('OK') and 'eteindre light.lumiere_jaune_salon' in r['cmd'], str(r))
        check('… mais pour un autre appareil, « allume » dit juste avant compte toujours (refusé)', 'Refusé, RIEN n' in r['autre'], r['autre'])
        check('Même tour : « allume » puis « éteindre » pour la même lumière → toujours refusé (05/11/26)', r['meme1'].startswith('OK') and 'Refusé, RIEN n' in r['meme2'], str(r))
        check('« Allume » pas fait (échec) : « éteindre » au tour suivant reste refusé', r['echec'].startswith('Échec') and 'Refusé, RIEN n' in r['apresEchec'], str(r))

        # ---------- 2. « C'est fait » après un outil lent (17 s) : pas pris pour une annonce sans outil ----------
        r = await page.evaluate("""(() => { const W = wilson, out = {}, sent = [];
          const on0 = Object.getOwnPropertyDescriptor(W.maison, 'on'), s0 = W.brain.sendText;
          Object.defineProperty(W.maison, 'on', { get: () => true, configurable: true });
          W.brain.sendText = (t) => sent.push(t);
          try {
            const now = performance.now();
            W._toolAt = now - 20000; W._outilRepAt = now - 3000; W._maisonForceAt = -1e9;
            out.lent = W._maisonSansOutil('Allume la télé Wilson.', "C'est fait, j'ai allumé la télé !");
            W._toolAt = now - 20000; W._outilRepAt = now - 20000; W._maisonForceAt = -1e9; W._searches = new Map([['x', {}]]);
            out.enCours = W._maisonSansOutil('Allume la télé Wilson.', "C'est fait, j'ai allumé la télé !");
            W._searches = new Map(); W._maisonForceAt = -1e9;
            out.sans = W._maisonSansOutil('Allume la télé Wilson.', "C'est fait, j'ai allumé la télé !");
            out.sent = sent.length; return out;
          } finally { if (on0) Object.defineProperty(W.maison, 'on', on0); else delete W.maison.on; W.brain.sendText = s0; W._maisonForceAt = -1e9; } })()""")
        check('10h21:37 : outil demandé il y a 20 s, résultat rendu il y a 3 s → « C\'est fait » pas pris pour une annonce sans outil', r['lent'] is False, str(r))
        check('… ni pendant qu\'un outil tourne encore', r['enCours'] is False, str(r))
        check('… mais sans outil depuis 20 s, toujours signalé et refait pour de bon (25/11/26)', r['sans'] is True and r['sent'] == 1, str(r))

        check('Aucune erreur de page', not any(l.startswith('PAGEERROR') for l in logs), [l for l in logs if l.startswith('PAGEERROR')])
        await b.close()
    print(f'\n{sum(results)}/{len(results)} vérifications réussies')
    raise SystemExit(0 if all(results) else 1)

asyncio.run(main())
