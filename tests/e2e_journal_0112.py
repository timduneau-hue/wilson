"""Journal du 01/12/26 (1.45.38) — corrections de la 1.46.3.
 1. 10h50 (téléphone, en voiture) : il demande s'il y a « un Dylan » chez un client, Wilson le trouve, puis « ajoute une
    note sur la carte » → la note est préparée au nom du contact habituel du client, une autre personne (« Pourquoi tu me
    parles de … ? Je t'ai pas parlé d'elle. Je te parlais de Dylan. »).
    → sans contact dans la demande, une seule personne de ce client nommée dans le texte ou dans ce qu'il vient de dire
      (même discussion, 5 min au plus) : c'est elle ; plusieurs, ou personne : le contact habituel, nommé à la relecture.
 2. 07h47 (tablette) : « Home Assistant ne répond pas, impossible de chauffer la voiture » suivi, dans la même réponse, des
    nouveautés de la mise à jour → « Quoi en fait ? ». La consigne les interdit dans une réponse qui annonce un échec.
Noms de sociétés et de personnes inventés.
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
        has = lambda t: any(t in l for l in logs)

        # ---------- 1. La personne dont il parlait, pas redite dans « ajoute une note » ----------
        r = await page.evaluate("""(async () => { const W = wilson, C = W.crm, out = {};
          const L = (societe, contact, fonction, tel) => [societe, contact, fonction, 'C' + societe.replace(/[^A-Z0-9]/g, ''), 'Nantes', '44000 Nantes', tel, '', ''];
          C.annuaire.charger({ ok: true, le: '01/12/2026 10h49', contacts: [
            L('ALUMINIUM DU CEDRE', 'MME RONDEAU Claire', 'Chargée d\\'affaires', '06 21 00 00 01'), L('ALUMINIUM DU CEDRE', 'M GARNIER Hugo', 'Acheteur', '02 40 00 00 02'),
            L('ALUMINIUM DU CEDRE', 'M FOURNEL Dylan', 'Responsable de production', '02 40 00 00 03'), L('ALUMINIUM DU CEDRE', 'M JANVIER Luc', 'BE', '02 40 00 00 04'),
            L('VERANDA OUEST', 'M PROVOST Yves', '', '02 40 00 00 05') ] });
          const on0 = Object.getOwnPropertyDescriptor(C, 'on'), aut0 = W._crmAutorise, conv0 = W._convAt, h0 = W._heard;
          const note = { type: 'note', client: 'Aluminium du Cèdre', texte: 'Le client va quitter l\\'entreprise le 12 janvier.' };
          const run = async (heard, a = note) => { const t = performance.now(); W._convAt = t - 60000; W._heard = heard.map(([ago, text]) => ({ t: t - ago, text, n: 1 }));
            C.pending = null; C.ecritRecent = null; const x = await W._crmRun('crm_noter', a, null, {}); return { info: x.info, relu: C.pending ? C.pending.relu : '' }; };
          try {
            Object.defineProperty(C, 'on', { value: true, configurable: true, writable: true }); W._crmAutorise = () => ({ ok: true });
            out.dylan = await run([[25000, 'Il doit y avoir un Dylan qui travaille dans l\\'entreprise du Cèdre.'], [10000, 'Et je voudrais que tu ajoutes une note sur la carte.']]);
            out.rien = await run([[10000, 'Ajoute une note sur la carte.']]);
            out.avant = await run([[90000, 'Il doit y avoir un Dylan chez eux.'], [10000, 'Ajoute une note.']]);   // dit avant cette discussion
            out.deux = await run([[10000, 'Ajoute une note pour Dylan et Hugo.']]);
            out.texte = await run([], { ...note, texte: 'Claire Rondeau part à la retraite en mars.' });
            out.dit = await run([[10000, 'Ajoute une note pour Dylan.']], { ...note, contact: 'Hugo' });
            out.janvier = await run([[10000, 'Il part au mois de janvier, note-le.']]);
            out.autreSoc = await run([[10000, 'Yves m\\'a dit que le client part.']]);
            out.libre = await run([[10000, 'Dylan, peu importe.']], { ...note, contact: 'peu importe' });
            return out;
          } finally { if (on0) Object.defineProperty(C, 'on', on0); else delete C.on; W._crmAutorise = aut0; W._convAt = conv0; W._heard = h0; C.pending = null; } })()""")
        s = r['dylan']
        check('10h50 : « un Dylan » demandé, puis « ajoute une note » sans nom → la note est pour M FOURNEL Dylan', 'M FOURNEL Dylan' in s['relu'] and 'RONDEAU' not in s['relu'], str(s)[:300])
        check('… la consigne dit à Wilson que c\'est la personne dont il venait de parler, et qu\'il peut la changer', 'il venait de parler de Dylan Fournel' in s['info'] and 'contact habituel' not in s['info'], s['info'][-300:])
        check('… noté au journal', has('personne citée juste avant, pas redite dans la demande : M FOURNEL Dylan'))
        check('Personne nommée : le contact habituel, nommé à la relecture (comme avant)', 'contact habituel' in r['rien']['info'] and 'FOURNEL' not in r['rien']['relu'], str(r['rien'])[:300])
        check('Nommé avant cette discussion : pas repris', 'contact habituel' in r['avant']['info'] and 'FOURNEL' not in r['avant']['relu'], str(r['avant'])[:300])
        check('Deux personnes du client dans la même phrase : on ne devine pas', 'contact habituel' in r['deux']['info'], str(r['deux'])[:300])
        check('La personne nommée dans le texte de la note : c\'est elle', 'MME RONDEAU Claire' in r['texte']['relu'] and 'il venait de parler de Claire Rondeau' in r['texte']['info'], str(r['texte'])[:300])
        check('Contact donné dans la demande : il passe avant ce qui a été dit', 'M GARNIER Hugo' in r['dit']['relu'], str(r['dit'])[:300])
        check('« janvier » (un mois) ne désigne jamais M JANVIER Luc', 'JANVIER Luc' not in r['janvier']['relu'] and 'contact habituel' in r['janvier']['info'], str(r['janvier'])[:300])
        check('Une personne d\'un autre client : ignorée', 'contact habituel' in r['autreSoc']['info'], str(r['autreSoc'])[:300])
        check('« Peu importe » : pas de personne devinée', 'FOURNEL' not in r['libre']['relu'], str(r['libre'])[:300])

        # ---------- 2. Nouveautés jamais collées à un échec ----------
        r = await page.evaluate("""(() => { const W = wilson, nv0 = W._nv, d0 = W.settings.nvDites, v0 = W.enVoiture;
          try { W._nv = { texte: 'Quelque chose a changé.', date: '01/12/26', aDire: true }; W.settings.nvDites = '';
            return W._nouveautes('live'); } finally { W._nv = nv0; W.settings.nvDites = d0; } })()""")
        check('07h47 : nouveautés à dire, mais jamais dans une réponse qui annonce un échec', 'première discussion depuis' in r and 'Jamais dans une réponse qui annonce un échec' in r, r[-300:])

        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript', not errs, '; '.join(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications OK")
    if not all(results): raise SystemExit(1)

asyncio.run(main())
