"""Journal du 30/11/26 (téléphone en voiture, 1.45.37) — corrections de la 1.45.38.
 1. Remarque de 11h33 (« j'ai posé deux fois de suite la même question ») : la question de Claude sur le lustre posée à
    09h26, 11h32, 13h18 et 15h08, alors qu'il avait dit « Non non, laisse tomber » et « c'est même pas la peine de reposer »
    (09h26), « Oublie ça l'histoire du lustre… on garde tel que c'est » (11h33), « Plus en entendre parler » (13h19).
    → sa phrase juste après la question (ou qui en reprend un mot) qui dit qu'il ne veut plus en entendre parler = sa
      réponse, rangée tout de suite ; « plus tard » reste « plus tard ». (La question n'est plus glissée pendant une
      recherche en arrière-plan : vérifié dans e2e_memoire.py.)
 2. 10h31 : « Appelle mon prochain rendez-vous » → trois clients sans rapport proposés → la personne du prochain rendez-vous.
 3. 15h08 : « Appelle Paul Guerrif » (repertoire) → « il n'est pas dans le CRM » ; c'était le contact d'un client.
    → pas trouvé dans le répertoire (ou pas lisible) + prénom et nom d'un seul contact du CRM → ce contact.
 4. 13h34 : « Franck bon voisin » entendu, Wilson dit « Franck Bonvoisin » → cru inventé, « Pardon, je me suis trompé ».
    → deux mots qui se suivent dans ce qu'il a dit comptent aussi collés ; le message « il manque le jour » nomme le client.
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

        # ---------- 1. « Laisse tomber » juste après la question de Claude = sa réponse ----------
        r = await page.evaluate("""(async () => { const Q = wilson.questions, out = {}, F = wilson.famille, p0 = F._parle;
          F._parle = () => 'Camille'; Q.liste = [{ id: 'qz', question: 'Le lustre ?' }]; Q.enCours = { id: 'qz', question: 'Le lustre ?', conv: 6, posee: true, poseeAt: Date.now() };
          out.camille = Q.entendu('Laisse tomber.', 6); F._parle = () => 'Timothée';
          const LUSTRE = 'Le 29/11/26, tu m\\'as demandé d\\'éteindre la petite lumière du salon, le lustre : le lustre, c\\'est la grande lumière du salon ou la lampe jaune ?';
          const poser = (id, conv) => { Q.liste = [{ id, question: LUSTRE }]; Q.att = []; Q.enCours = { id, question: LUSTRE, conv, posee: true, poseeAt: Date.now() }; };
          poser('qa', 7); out.plusTard = Q.entendu('Plus tard, là je conduis.', 7); out.resteA = Q.liste.length;
          poser('qb', 8); out.laisse = Q.entendu('Non non, laisse tomber.', 8); out.attB = Q.att.slice(); out.resteB = Q.liste.length;
          poser('qc', 9); Q.entendu('C\\'est quoi mon prochain rendez-vous ?', 9); out.autre = Q.entendu('Laisse tomber le rendez-vous de Cholet.', 9); out.resteC = Q.liste.length;
          out.surElle = Q.entendu('Oublie ça, l\\'histoire du lustre, on garde tel que c\\'est.', 9); out.resteC2 = Q.liste.length;
          poser('qd', 10); out.peine = Q.entendu('Non non, c\\'est même pas la peine de reposer plus tard.', 10);
          poser('qe', 11); out.autreConv = Q.entendu('Laisse tomber.', 12);
          const sys = (Q.enCours = { id: 'qe', question: LUSTRE, conv: 11, posee: true, poseeAt: Date.now() }, Q.contexte({ parle: 'Timothée', conv: 11 }));
          out.sys = sys; Q.liste = []; Q.att = []; Q.enCours = null; F._parle = p0; return out; })()""")
        check('Quelqu\'un d\'autre que Timothée dit « laisse tomber » : ce n\'est pas sa réponse', not r['camille'], str(r)[:200])
        check('09h26 : « Plus tard » → pas une réponse, la question reste', not r['plusTard'] and r['resteA'] == 1, str(r)[:300])
        check('… « Non non, laisse tomber » juste après la question → sa réponse, rangée avec ses mots, plus reposée', r['laisse'] and r['resteB'] == 0 and len(r['attB']) == 1 and 'laisse tomber' in r['attB'][0]['reponse'] and r['attB'][0]['id'] == 'qb', str(r)[:400])
        check('… noté au journal comme une réponse de Timothée', has('il ne veut plus en entendre parler') and has('RÉPONSE DE TIMOTHÉE à la question de Claude [qb]'))
        check('… « laisse tomber » plus tard dans la discussion, sur autre chose → pas une réponse', not r['autre'] and r['resteC'] == 1, str(r)[:300])
        check('… mais « Oublie ça, l\'histoire du lustre » (un mot de la question) → sa réponse (11h33)', r['surElle'] and r['resteC2'] == 0, str(r)[:300])
        check('… « c\'est même pas la peine de reposer » → sa réponse aussi', r['peine'], str(r)[:300])
        check('… une autre discussion que celle de la question : rien', not r['autreConv'], str(r)[:300])
        check('Consigne : « laisse tomber » est sa réponse, jamais « je la reposerai »', 'ne dis jamais que tu la reposeras' in r['sys'], r['sys'][:400])

        # ---------- 2 et 3. Appeler : le prochain rendez-vous ; un contact du CRM demandé comme « du répertoire » ----------
        r = await page.evaluate("""(async () => { const W = wilson, C = W.crm, out = {};
          const L = (societe, contact, tel) => [societe, contact, '', 'C' + societe.replace(/[^A-Z0-9]/g, ''), 'Nantes', '44000 Nantes', tel, '', ''];
          C.annuaire.charger({ ok: true, le: '30/11/2026 09h25', contacts: [
            L('MENUISERIE DU LAC', 'M GUERIF Paul', '06 21 00 00 01'), L('MENUISERIE DU LAC', 'M LEROUX Nathan', '02 40 00 00 02'),
            L('PAUL MENUISERIE', 'M DURAND Luc', '02 40 00 00 03'), L('SARL ABC RENOV', 'M MARCHAL Kevin', '07 00 00 00 04'),
            L('VERANDA OUEST', 'M PROVOST Yves', '02 40 00 00 05'), L('ATELIER DU PORT', 'M BONVOISIN Franck', '02 40 00 00 06'), L('ATELIER SANS NUMERO', 'M GUILLOU Pierre', '') ] });
          const A0 = window.WilsonAndroid, on0 = Object.getOwnPropertyDescriptor(C, 'on'), aut0 = W._crmAutorise, ag0 = C.agenda;
          try {
            Object.defineProperty(C, 'on', { value: true, configurable: true, writable: true }); W._crmAutorise = () => ({ ok: true });
            // 3. répertoire pas lisible (appli pas à jour), puis lisible mais sans ce nom
            window.WilsonAndroid = { appeler: () => 'ok' };
            out.guerif = await C.callTarget({ client: 'Paul Guerrif', repertoire: true });
            out.gaston = await C.callTarget({ client: 'Gaston', repertoire: true });
            out.paul = await C.callTarget({ client: 'Paul', repertoire: true });
            window.WilsonAndroid = { appeler: () => 'ok', majPrete: () => true };
            out.prete = await C.callTarget({ client: 'Gaston', repertoire: true });
            window.WilsonAndroid = { appeler: () => 'ok' };
            out.sansNum = await C.callTarget({ client: 'Pierre Guillou', repertoire: true });
            window.WilsonAndroid = { appeler: () => 'ok', chercherContact: (n) => JSON.stringify({ autorisation: true, contacts: /guerif|guerrif/i.test(n) && window.__aussiRep ? [{ nom: 'Paul Guerif', tel: '06 99 00 00 00' }] : [] }) };
            out.guerifRep0 = await C.callTarget({ client: 'Paul Guerrif', repertoire: true });
            window.__aussiRep = true; out.guerifRep1 = await C.callTarget({ client: 'Paul Guerrif', repertoire: true });
            out.papi = await C.callTarget({ client: 'papi' });
            // 2. « Appelle mon prochain rendez-vous »
            const h = new Date(), hm = (m) => { const d = new Date(h.getTime() + m * 60000); return d.getHours() + 'h' + String(d.getMinutes()).padStart(2, '0'); };
            C.agenda = async () => ({ ok: true, rdv: [{ cle: '["M MARCHAL Kevin","SARL ABC RENOV"]', contact: 'M MARCHAL Kevin', societe: 'SARL ABC RENOV', heure: hm(0) }], texte: '' });
            W._heard = [{ t: performance.now(), text: 'Appelle mon prochain rendez-vous.' }];
            out.rdv = await W._crmRun('appeler', { client: 'prochain rendez-vous' }, null, { heard: W._heard });
            out.rdvCall = C.call;
            C.agenda = async () => ({ ok: true, rdv: [], texte: '' });
            out.plusDeRdv = await W._crmRun('appeler', { client: 'prochain rendez-vous' }, null, { heard: W._heard });
            W._heard = [{ t: performance.now(), text: 'Appelle Véranda Ouest.' }];
            out.autre = await W._crmRun('appeler', { client: 'Véranda Ouest' }, null, { heard: W._heard });
            out.autreCall = C.call;
            // 4. « Franck bon voisin » → Bonvoisin a une source ; le message « il manque le jour » nomme le client
            const VP = await import('/js/voiture.js');
            W._heard = [{ t: performance.now(), text: 'Fais-moi penser qu\\'il faut que j\\'apporte des mugs au client Franck bon voisin.' }];
            out.inventes = VP.nomsInventes('Pour quand veux-tu que je te rappelle d\\'apporter des mugs à Franck Bonvoisin ?', W._sourcesMots());
            out.inventesAutre = VP.nomsInventes('Pour quand veux-tu que je te rappelle d\\'apporter des mugs à Franck Delaunay ?', W._sourcesMots());
            out.jour = await C.prepare({ type: 'tache', client: 'Franck Bonvoisin', texte: 'Apporter des mugs' });
            return out;
          } finally { if (A0) window.WilsonAndroid = A0; else delete window.WilsonAndroid; if (on0) Object.defineProperty(C, 'on', on0); else delete C.on; W._crmAutorise = aut0; C.agenda = ag0; } })()""")
        check('15h08 : « Paul Guerrif » (répertoire pas lisible) → M GUERIF Paul du CRM, bouton vert', r['guerif']['ok'] and r['guerif']['target']['nom'] == 'M GUERIF Paul' and r['guerif']['target']['societe'] == 'MENUISERIE DU LAC' and not r['guerif']['target'].get('repertoire'), str(r['guerif'])[:300])
        check('… Wilson dit où il l\'a trouvé (pour qu\'il puisse corriger)', 'contact du CRM' in r['guerif']['dire'] and 'MENUISERIE DU LAC' in r['guerif']['dire'], r['guerif']['dire'][:300])
        check('… un nom inconnu du CRM : comme avant (répertoire)', not r['gaston']['ok'] and 'répertoire' in r['gaston']['dire'], str(r['gaston'])[:300])
        check('15h11 : appli du téléphone déjà téléchargée → Wilson dit quand elle s\'installera (hors de la voiture), pas « bientôt »', not r['prete']['ok'] and 'hors de la voiture' in r['prete']['dire'] and 'bientôt' not in r['prete']['dire'] and 'bientôt' in r['gaston']['dire'], str(r['prete'])[:300])
        check('… un prénom seul (« Paul ») : jamais pris dans le CRM', not r['paul']['ok'] and 'répertoire' in r['paul']['dire'], str(r['paul'])[:300])
        check('… contact du CRM sans numéro : dit, personne d\'autre de la société n\'est appelé', not r['sansNum']['ok'] and 'pas son numéro' in r['sansNum']['dire'] and 'GUILLOU' in r['sansNum']['dire'], str(r['sansNum'])[:300])
        check('… répertoire lisible mais sans ce nom → le contact du CRM', r['guerifRep0']['ok'] and r['guerifRep0']['target']['nom'] == 'M GUERIF Paul', str(r['guerifRep0'])[:300])
        check('… dans le répertoire du téléphone : c\'est lui qui est appelé (comme avant)', r['guerifRep1']['ok'] and r['guerifRep1']['target'].get('repertoire') and r['guerifRep1']['target']['nom'] == 'Paul Guerif', str(r['guerifRep1'])[:300])
        check('… un proche (« papi ») : jamais cherché dans le CRM', not r['papi']['ok'] and 'Personne au nom' in r['papi']['dire'], str(r['papi'])[:300])
        check('10h31 : « Appelle mon prochain rendez-vous » → M MARCHAL Kevin (SARL ABC RENOV), pas une liste de clients', r['rdvCall'] and r['rdvCall']['nom'] == 'M MARCHAL Kevin' and 'Plusieurs clients' not in r['rdv']['info'] and 'M MARCHAL Kevin' in r['rdv']['info'], str(r['rdv'])[:300])
        check('… plus de rendez-vous aujourd\'hui : dit, et personne n\'est appelé', 'plus de rendez-vous' in r['plusDeRdv']['info'], str(r['plusDeRdv'])[:300])
        check('… « Appelle Véranda Ouest » : inchangé', r['autreCall'] and r['autreCall']['societe'] == 'VERANDA OUEST', str(r['autre'])[:300])
        check('13h34 : « Franck bon voisin » entendu → « Bonvoisin » a une source (plus de « Pardon, je me suis trompé »)', r['inventes'] == [], str(r['inventes']))
        check('… un nom vraiment inventé est toujours repéré', r['inventesAutre'] == ['Delaunay'] or 'Delaunay' in ' '.join(r['inventesAutre']), str(r['inventesAutre']))
        check('… « il manque le jour du rappel » nomme le client et la personne trouvés', not r['jour']['ok'] and 'Il manque le jour du rappel' in r['jour']['dire'] and 'ATELIER DU PORT (M BONVOISIN Franck)' in r['jour']['dire'], str(r['jour'])[:300])

        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript', not errs, '; '.join(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications OK")
    if not all(results): raise SystemExit(1)

asyncio.run(main())
