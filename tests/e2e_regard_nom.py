"""Regard + prénom (demande de Timothée du 01/12/26, tablette du salon) : « s'il voit qu'on le regarde, il active son micro ;
si "Wilson" est présent dans la phrase, il comprend qu'on lui parle ».
Tablette : le regard ouvre l'écoute ; il ne répond (ni outil) qu'une fois appelé « Wilson » (transcription de Gemini) ;
ensuite la discussion continue sans redire son nom. Case « nomAuRegard » (cochée par défaut) ; téléphone, PC et voiture inchangés."""
import asyncio, re, json, base64, os, time
import numpy as np
from playwright.async_api import async_playwright

S = os.path.dirname(os.path.abspath(__file__))
results = []
def check(name, ok, detail=''):
    results.append(bool(ok)); print(('✅' if ok else '❌'), name, detail, flush=True)

TABLETTE = 'Mozilla/5.0 (Linux; Android 11; SM-T720) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
PHONE = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
SETTINGS = "localStorage.setItem('wilson.settings', JSON.stringify({apiKey:'AIzaTESTTESTTESTTESTTESTTESTTEST', listenMode:'regard', convTimeout: 12, v:3}));"
GAZE = """window.__look = false; window.__face = true;
setInterval(() => { const v = window.wilson && wilson.vision; if (!v) return;
  v.gazeReady = true; v.modelsDone = true; v.forceLook = false;
  v.looking = !!window.__look; if (window.__look) v.lookAt = v.sureAt = performance.now(); if (window.__face) { v.faceAt = performance.now(); v.hasPerson = true; } }, 30);"""


def audio_chunks(seconds):
    sr = 24000; t = np.arange(int(sr * seconds)) / sr
    pcm = (np.sin(2 * np.pi * 180 * t) * 8000).astype(np.int16)
    return [base64.b64encode(pcm[i:i + 4800].tobytes()).decode() for i in range(0, len(pcm), 4800)]


async def ouvrir(b, ua, conns):
    ctx = await b.new_context(bypass_csp=True, viewport={'width': 1280, 'height': 800}, permissions=['microphone', 'camera'], service_workers='block', user_agent=ua)
    await ctx.add_init_script(SETTINGS)
    await ctx.add_init_script(GAZE)
    page = await ctx.new_page(); logs = []
    await page.route(re.compile(r'.*/vendor/(face_detection|models|mediapipe)/.*'), lambda r: asyncio.ensure_future(r.abort()))
    page.on('console', lambda m: logs.append(m.text)); page.on('pageerror', lambda e: logs.append('PAGEERROR ' + str(e)))

    def handler(ws):
        conn = {'ws': ws, 'audio': 0, 'texts': [], 'tools': []}; conns.append(conn)
        def on_msg(m):
            d = json.loads(m)
            if 'setup' in d: conn['setup'] = d['setup']; ws.send(json.dumps({'setupComplete': {}}))
            elif 'realtimeInput' in d:
                if 'audio' in d['realtimeInput']: conn['audio'] += 1
                if 'text' in d['realtimeInput']: conn['texts'].append(d['realtimeInput']['text'])
            elif 'toolResponse' in d: conn['tools'].extend(d['toolResponse'].get('functionResponses', []))
        ws.on_message(on_msg)
    await page.route_web_socket(re.compile(r'.*generativelanguage\.googleapis\.com.*'), handler)
    await page.goto('http://127.0.0.1:8765/index.html')
    await page.wait_for_function('window.wilson && wilson.state === "veille"', timeout=20000)
    await page.evaluate("(() => { window.__joue = 0; const p = wilson.audio.play.bind(wilson.audio); wilson.audio.play = (...a) => { window.__joue++; return p(...a); }; })()")
    await page.wait_for_timeout(500)
    return ctx, page, logs


def envoyer(conn, **sc):
    conn['ws'].send(json.dumps({'serverContent': sc}))


def say(conn, sec):
    for c in audio_chunks(sec):
        envoyer(conn, modelTurn={'parts': [{'inlineData': {'mimeType': 'audio/pcm;rate=24000', 'data': c}}]})


async def parler(page, ms=700):
    """La personne parle en le regardant (voix comptée comme « regardée », R1)."""
    await page.evaluate(f"(() => {{ const A = wilson.audio, iv = setInterval(() => {{ A.lastVoicedAt = performance.now(); }}, 15); setTimeout(() => clearInterval(iv), {ms}); }})()")
    await page.wait_for_timeout(ms + 100)


async def tour(page, conn, entendu, reponse='Il est dix heures.', avant=False, sec=0.6):
    """Une phrase entendue par Gemini, puis sa réponse (avant=True : le son de la réponse arrive avant la transcription)."""
    j0 = await page.evaluate('window.__joue')
    await parler(page)
    if avant:
        say(conn, sec); await page.wait_for_timeout(400)
        j_avant = await page.evaluate('window.__joue')
        envoyer(conn, inputTranscription={'text': entendu}); await page.wait_for_timeout(300)
    else:
        envoyer(conn, inputTranscription={'text': entendu}); await page.wait_for_timeout(150)
        say(conn, sec); j_avant = None
    envoyer(conn, outputTranscription={'text': reponse}, turnComplete=True)
    await page.wait_for_timeout(400)
    j1 = await page.evaluate('window.__joue')
    await page.wait_for_function('!wilson.audio.playing', timeout=6000); await page.wait_for_timeout(500)
    return j1 - j0, (j_avant - j0 if j_avant is not None else None)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
            f'--use-file-for-fake-audio-capture={S}/fixtures/bursts.wav', '--autoplay-policy=no-user-gesture-required'])
        conns = []
        ctx, page, logs = await ouvrir(b, TABLETTE, conns)

        await page.evaluate('wilson.ui.open()'); await page.wait_for_timeout(300)
        case = await page.evaluate("!!document.getElementById('s-nomregard') && document.getElementById('s-nomregard').checked")
        await page.evaluate("document.getElementById('s-close').click()"); await page.wait_for_timeout(300)
        check('Réglage « nomAuRegard » coché par défaut, case dans les réglages', await page.evaluate("import('./js/settings.js').then((m) => m.DEFAULTS.nomAuRegard === true)") and case)

        # 1. Regard + voix : le micro s'ouvre (pré-réveil), mais il attend son prénom.
        await page.evaluate("window.__look = true")
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns[-1]; await page.wait_for_timeout(500)
        st = await page.evaluate("({ attendu: wilson._nomAttendu(), audio: 0 })")
        check('Tablette, regard + voix : discussion ouverte, micro vers Gemini, il attend « Wilson »', st['attendu'] and conn['audio'] > 0 and any('j\'attends « Wilson »' in l for l in logs), f"{st}, {conn['audio']} bloc(s)")

        # 2. Phrase sans son nom, en le regardant : il ne répond pas, pas de relance.
        nt = len(conn['texts'])
        joue, _ = await tour(page, conn, 'Tu as vu le match hier soir ?', 'Oui, quel match !')
        check('Phrase sans « Wilson » (en le regardant) : aucune réponse jouée', joue == 0, f'{joue} morceau(x) joué(s)')
        check('… noté au journal (« pas mon prénom »), aucune relance', any('pas appelé « Wilson »' in l for l in logs) and len(conn['texts']) == nt, str(conn['texts'][nt:]))
        g = await page.evaluate('wilson._graceRegard()')
        check('… discussion pas engagée : veille 3 s après le regard (comme avant le prénom)', g == 3000, str(g))

        # 3. Outil demandé sans le prénom : refusé.
        await parler(page)
        envoyer(conn, inputTranscription={'text': 'Allume la lumière du salon'})
        await page.wait_for_timeout(200)
        conn['ws'].send(json.dumps({'toolCall': {'functionCalls': [{'id': 't1', 'name': 'chercher', 'args': {'question': 'lumière'}}]}}))
        await page.wait_for_timeout(600)
        r = [x for x in conn['tools'] if x.get('id') == 't1']
        check('Outil demandé sans « Wilson » : refusé, rien n\'est fait', r and 'Wilson' in json.dumps(r[0].get('response', {}), ensure_ascii=False), str(r)[:200])
        envoyer(conn, outputTranscription={'text': ''}, turnComplete=True)
        await page.wait_for_timeout(500)

        # 4. « Wilson » dans la phrase : il répond.
        joue, _ = await tour(page, conn, 'Wilson, quelle heure est-il ?', 'Il est dix heures.')
        check('« Wilson, quelle heure est-il ? » : réponse jouée', joue > 0, f'{joue} morceau(x)')
        check('… prénom noté au journal, discussion engagée (30 s de marge sur la tablette)', any('« Wilson » entendu' in l for l in logs) and await page.evaluate('!wilson._nomAttendu() && wilson._graceRegard() === 30000'))
        gardes = await page.evaluate("wilson.memory.log.map((e) => e.user || '')")
        check('Phrases sans « Wilson » (avec ou sans réponse prête) jamais gardées pour la mémoire, la phrase avec le prénom oui (journal du 04/12/26, 22h31)',
              not any('match' in x or 'lumière du salon' in x for x in gardes) and any('quelle heure' in x for x in gardes), str(gardes[-4:]))

        # 5. Une fois suffit : la suite sans le prénom reçoit une réponse.
        joue, _ = await tour(page, conn, 'Et demain il fera beau ?', 'Oui, grand soleil.')
        check('Suite de la discussion sans redire « Wilson » : réponse jouée (une fois suffit)', joue > 0, f'{joue} morceau(x)')
        await page.evaluate("wilson.endConversation('test')"); await page.wait_for_timeout(800)

        # 6. Nouvelle discussion : il faut de nouveau dire « Wilson ». Le son de la réponse arrive AVANT la transcription.
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns[-1]; await page.wait_for_timeout(300)
        check('Nouvelle discussion au regard : il attend de nouveau « Wilson »', await page.evaluate('wilson._nomAttendu()'))
        joue, avant = await tour(page, conn, 'Dis Wilson, il fait quel temps ?', 'Il fait beau.', avant=True)
        check('Réponse arrivée avant la transcription : gardée, puis jouée dès que « Wilson » est entendu', avant == 0 and joue > 0, f'avant {avant}, après {joue}')
        await page.evaluate("wilson.endConversation('test')"); await page.wait_for_timeout(800)
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns[-1]; await page.wait_for_timeout(300)
        joue, avant = await tour(page, conn, 'On mange quoi ce soir ?', 'Des pâtes !', avant=True)
        check('Réponse arrivée avant une phrase sans « Wilson » : jamais jouée', avant == 0 and joue == 0, f'avant {avant}, après {joue}')

        # 7. Prénom dit, Gemini reste muet : relance (comme avant).
        nt = len(conn['texts'])
        await parler(page)
        envoyer(conn, inputTranscription={'text': 'Wilson, tu m\'entends ?'})
        envoyer(conn, outputTranscription={'text': '<no speech>'}, turnComplete=True)
        await page.wait_for_timeout(500)
        check('« Wilson, tu m\'entends ? » resté sans réponse : relance', any('réponds maintenant' in x for x in conn['texts'][nt:]), str(conn['texts'][nt:]))
        # 8. Toucher l'écran : pas besoin du prénom.
        await page.evaluate("window.__look = false; wilson.endConversation('test')"); await page.wait_for_timeout(800)
        await page.wait_for_function('wilson.state === "veille"', timeout=5000)
        await page.evaluate("wilson.startConversation('toucher')")
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns[-1]; await page.evaluate("window.__look = true"); await page.wait_for_timeout(300)
        check('Toucher : pas besoin de « Wilson »', not await page.evaluate('wilson._nomAttendu()'))
        joue, _ = await tour(page, conn, 'Mets de la musique', 'D\'accord.')
        check('… sa phrase reçoit une réponse', joue > 0, f'{joue} morceau(x)')
        await page.evaluate("wilson.endConversation('test')"); await page.wait_for_timeout(800)

        # 9. Case décochée : ancien fonctionnement (le regard suffit).
        await page.evaluate("wilson.settings.nomAuRegard = false")
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns[-1]; await page.wait_for_timeout(300)
        joue, _ = await tour(page, conn, 'Quelle heure est-il ?', 'Il est dix heures.')
        check('Case « nomAuRegard » décochée : le regard suffit, réponse sans « Wilson »', joue > 0 and not await page.evaluate('wilson._nomAttendu()'), f'{joue} morceau(x)')
        await page.evaluate("wilson.endConversation('test'); wilson.settings.nomAuRegard = true"); await page.wait_for_timeout(500)

        # 10. Mode économique : même règle (transcription « entendu » de Gemini Flash).
        eco = {'n': 0, 'entendu': 'Il fait froid ici'}
        async def gen(route):
            if route.request.method == 'OPTIONS':
                await route.fulfill(status=204, headers={'access-control-allow-origin': '*', 'access-control-allow-headers': '*'}); return
            eco['n'] += 1
            text = json.dumps({'pour_moi': True, 'emotion': 'neutre', 'reponse': 'Je suis là.', 'entendu': eco['entendu']})
            await route.fulfill(status=200, content_type='text/event-stream', headers={'access-control-allow-origin': '*'}, body='data: ' + json.dumps({'candidates': [{'content': {'parts': [{'text': text}]}}]}) + '\r\n\r\n')
        await page.route(re.compile(r'.*generativelanguage\.googleapis\.com/v1beta/models.*'), gen)
        await page.evaluate("window.__look = false"); await page.wait_for_timeout(300)
        await page.evaluate("(() => { window.__dit = 0; const s = wilson._startSpeech.bind(wilson); wilson._startSpeech = () => { window.__dit++; return s(); }; wilson.settings.brainMode = 'eco'; })()")
        await page.evaluate("window.__look = true")
        await page.wait_for_function('wilson.state === "conversation" && wilson.mode === "eco"', timeout=8000)
        await page.wait_for_function(f"document.body && {eco['n']} >= 0", timeout=1000)
        t0 = time.time()
        while eco['n'] < 1 and time.time() - t0 < 15: await page.wait_for_timeout(300)
        await page.wait_for_timeout(1500)
        check('Mode économique, phrase sans « Wilson » : rien n\'est dit', eco['n'] >= 1 and await page.evaluate('window.__dit') == 0 and any('pas appelé « Wilson »' in l for l in logs), f"{eco['n']} requête(s), {await page.evaluate('window.__dit')} dite(s)")
        eco['entendu'] = 'Wilson, il fait froid ici'; n = eco['n']
        t0 = time.time()
        while await page.evaluate('window.__dit') == 0 and time.time() - t0 < 15: await page.wait_for_timeout(300)
        check('Mode économique, « Wilson » dans la phrase : il répond', await page.evaluate('window.__dit') > 0 and not await page.evaluate('wilson._nomAttendu()'), f"{eco['n'] - n} requête(s)")
        await page.evaluate("wilson.endConversation('test'); wilson.settings.brainMode = 'auto'; window.__look = false"); await page.wait_for_timeout(500)

        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript (tablette)', not errs, '; '.join(errs)[:300])
        await ctx.close()

        # 11. Téléphone (hors voiture) : inchangé, le regard suffit.
        conns2 = []
        ctx, page, logs = await ouvrir(b, PHONE, conns2)
        await page.evaluate("window.__look = true")
        await page.wait_for_function('wilson.state === "conversation"', timeout=8000)
        conn = conns2[-1]; await page.wait_for_timeout(300)
        joue, _ = await tour(page, conn, 'Quelle heure est-il ?', 'Il est dix heures.')
        check('Téléphone hors voiture : inchangé, réponse au regard sans « Wilson »', joue > 0 and not await page.evaluate('wilson._nomAttendu()'), f'{joue} morceau(x)')
        errs = [l for l in logs if 'PAGEERROR' in l]
        check('Aucune erreur JavaScript (téléphone)', not errs, '; '.join(errs)[:300])
        await b.close()
    print(f"\n{sum(results)}/{len(results)} vérifications OK")
    if not all(results): raise SystemExit(1)

asyncio.run(main())
