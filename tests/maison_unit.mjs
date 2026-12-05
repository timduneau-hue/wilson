// Test de js/maison.js avec un faux Home Assistant (fetch simulé).
import { Maison, MAISON_TOOL, motVoiture } from '../js/maison.js';
Object.defineProperty(globalThis, 'navigator', { value: { onLine: true }, configurable: true });
let ok = 0, ko = 0; const t = (c, m) => { if (c) ok++; else { ko++; console.log('ÉCHEC : ' + m); } };
const calls = [];
globalThis.fetch = async (url, o) => {
  calls.push({ url, o });
  const auth = o.headers.Authorization;
  if (auth !== 'Bearer bon') return { status: 401, ok: false, json: async () => ({ message: 'no' }) };
  if (url.endsWith('/api/')) return { status: 200, ok: true, json: async () => ({ message: 'API running.' }) };
  if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({ location_name: 'Maison', version: '2026.10.4' }) };
  const b = JSON.parse(o.body);
  if (/grande lumière/.test(b.text)) return { status: 200, ok: true, json: async () => ({ response: { response_type: 'action_done', speech: { plain: { speech: 'Allumé' } }, data: { success: [{ name: 'Grande lumière salon' }] } } }) };
  if (/réseau/.test(b.text)) throw new TypeError('Failed to fetch');
  if (/lent/.test(b.text)) { const e = new Error('signal is aborted without reason'); e.name = 'AbortError'; throw e; }
  return { status: 200, ok: true, json: async () => ({ response: { response_type: 'error', speech: { plain: { speech: "Désolé, je ne connais pas d'appareil" } }, data: { code: 'no_valid_targets' } } }) };
};
const logs = []; const s = { haUrl: 'https://ha.exemple.ts.net/', haToken: 'bon' };
const m = new Maison({ settings: s, log: (x) => logs.push(x) });
t(m.on && m.url === 'https://ha.exemple.ts.net', 'url nettoyée');
let r = await m.dire('allume la grande lumière du salon');
t(r.ok && r.dire === 'Allumé', 'action faite : ' + JSON.stringify(r));
t(calls[0].url === 'https://ha.exemple.ts.net/api/conversation/process' && JSON.parse(calls[0].o.body).language === 'fr', 'appel conversation fr');
r = await m.dire('allume le frigo'); t(!r.ok && /pas compris/.test(r.dire), 'appareil inconnu : ' + r.dire);
r = await m.dire('test réseau'); t(!r.ok && /Tailscale/.test(r.dire) && /ordinateur/.test(r.dire), 'réseau : ' + r.dire);
r = await m.dire('test lent'); t(!r.ok && /trop de temps/.test(r.dire) && !/éteint/.test(r.dire), 'délai dépassé alors que les autres appareils répondent (06/11/26, 08h26:33) : pas « éteint » : ' + r.dire);
m.okAt = 0; r = await m.dire('test lent'); t(!r.ok && /ordinateur de la maison est sans doute éteint/.test(r.dire), 'délai dépassé, rien ne répond (PC éteint, remarque du 30/10/26) : ' + r.dire);
m.pcVivant = async () => true; r = await m.dire('test réseau'); t(!r.ok && /machine virtuelle/.test(r.dire) && /allumé/.test(r.dire), 'injoignable mais le PC répond (07/11/26 → 11/11/26) : machine virtuelle : ' + r.dire);
m.pcVivant = async () => new Promise(() => {}); const t0 = Date.now(); r = await m.dire('test réseau'); t(/Tailscale/.test(r.dire) && Date.now() - t0 < 8000, 'PC qui ne dit rien : 6 s au plus, puis le message habituel');
m.pcVivant = async () => false;
t((await m.verifier()).ok, 'vérifier ok');
s.haToken = 'mauvais'; r = await m.dire('allume la grande lumière'); t(!r.ok && /jeton/.test(r.dire), 'jeton refusé');
t(!(await m.verifier()).ok, 'vérifier jeton refusé');
s.haUrl = 'http://homeassistant.local'; t(/https/.test((await m.verifier()).msg), 'http refusé');
s.haToken = ''; t(!m.on, 'pas relié sans jeton'); r = await m.dire('x'); t(!r.ok && /réglages/.test(r.dire), 'message réglages');
t(MAISON_TOOL.name === 'maison' && MAISON_TOOL.parameters.required[0] === 'demande', 'outil');
// Chauffage de la voiture (module MG iSMART de Home Assistant, 11/11/26) : entité climate (modes off / auto)
{
  const appels = [];
  const etats = [
    { entity_id: 'climate.mg_zs_vehicle_climate', state: 'off', attributes: { friendly_name: 'MG ZS Vehicle climate', hvac_modes: ['off', 'auto'], min_temp: 17, max_temp: 33, temperature: 22 } },
    { entity_id: 'switch.mg_zs_charging', state: 'on', attributes: { friendly_name: 'MG ZS Charging' } },
    { entity_id: 'switch.mg_zs_front_window_defroster_heating', state: 'off', attributes: { friendly_name: 'MG ZS Front window defroster heating' } },
  ];
  const f0 = globalThis.fetch;
  globalThis.fetch = async (url, o) => {
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => etats };
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => etats.map((e) => `${e.entity_id}||False|False`).join('\n') };
    if (url.includes('/api/services/')) { appels.push([url.split('/api/services/')[1], JSON.parse(o.body)]); return { status: 200, ok: true, json: async () => [] }; }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const v = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  const inv = await v.rafraichir();
  t(inv.some((e) => e.id === 'climate.mg_zs_vehicle_climate') && !inv.some((e) => /charging/.test(e.id)) && inv.some((e) => /defroster/.test(e.id)), 'voiture : chauffage dans l\'inventaire, interrupteur de charge écarté : ' + inv.map((e) => e.id).join(', '));
  t(/chauffage et clim/.test(v.texteInventaire()) && /17 à 33 °C/.test(v.texteInventaire()), 'voiture : consigne « chauffage et clim, temperature (17 à 33 °C) »');
  let r = await v.commande({ appareil: 'climate.mg_zs_vehicle_climate', action: 'temperature', valeur: '21' });
  t(r.ok && appels[0][0] === 'climate/set_temperature' && appels[0][1].temperature === 21 && appels[0][1].hvac_mode === 'auto' && /21 °C/.test(r.info), 'voiture : « chauffe à 21 » → set_temperature 21, mode auto : ' + JSON.stringify(appels[0]));
  r = await v.commande({ appareil: 'climate.mg_zs_vehicle_climate', action: 'temperature', valeur: '40' });
  t(r.ok && appels[1][1].temperature === 33 && /17 à 33/.test(r.info), 'voiture : 40 °C ramené à 33 (le maximum)');
  r = await v.commande({ appareil: 'climate.mg_zs_vehicle_climate', action: 'allumer' });
  t(r.ok && appels[2][0] === 'climate/set_hvac_mode' && appels[2][1].hvac_mode === 'auto', 'voiture : allumer → mode auto');
  r = await v.commande({ appareil: 'climate.mg_zs_vehicle_climate', action: 'eteindre' });
  t(r.ok && appels[3][1].hvac_mode === 'off', 'voiture : éteindre → off');
  // Home Assistant réglé en °F (11/11/26) : Wilson parle en °C et convertit
  etats[0].attributes = { friendly_name: 'Chauffage de la voiture', hvac_modes: ['off', 'auto'], min_temp: 61, max_temp: 82, temperature: 72 };
  const f1 = globalThis.fetch;
  globalThis.fetch = async (url, o) => url.endsWith('/api/config') ? { status: 200, ok: true, json: async () => ({ unit_system: { temperature: '°F' } }) } : f1(url, o);
  const w = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  await w.rafraichir();
  t(w.uniteF && /16 à 28 °C/.test(w.texteInventaire()) && /réglé à 22 °C/.test(w.texteInventaire()), 'HA en °F : la consigne dit « 16 à 28 °C, réglé à 22 °C » : ' + w.texteInventaire());
  const n0 = appels.length;
  r = await w.commande({ appareil: 'climate.mg_zs_vehicle_climate', action: 'temperature', valeur: '21' });
  t(r.ok && appels[n0][1].temperature === 70 && /21 °C/.test(r.info), 'HA en °F : « 21 degrés » → 70 °F envoyés : ' + JSON.stringify(appels[n0]));
  // « Chauffe la voiture » (règle du 11/11/26, 11h13) : à fond + dégivrages ; bornes restées en °F alors que HA est en °C
  const voit = [
    { entity_id: 'climate.voiture_chauffage', state: 'off', attributes: { friendly_name: 'Chauffage de la voiture', hvac_modes: ['off', 'auto'], min_temp: 61, max_temp: 82, temperature: 72 } },
    { entity_id: 'switch.voiture_degivrage_avant', state: 'off', attributes: { friendly_name: 'Dégivrage du pare-brise de la voiture' } },
    { entity_id: 'switch.voiture_degivrage_arriere', state: 'off', attributes: { friendly_name: 'Dégivrage de la lunette arrière de la voiture' } },
    { entity_id: 'light.salon', state: 'off', attributes: { friendly_name: 'Lumière du salon' } },
  ];
  globalThis.fetch = async (url, o) => {
    if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({ unit_system: { temperature: '°C' } }) };
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => voit };
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => voit.map((e) => `${e.entity_id}||False|False`).join('\n') };
    if (url.includes('/api/services/')) { appels.push([url.split('/api/services/')[1], JSON.parse(o.body)]); return { status: 200, ok: true, json: async () => [] }; }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const m2 = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  await m2.rafraichir();
  t(/16 à 28 °C/.test(m2.texteInventaire()) && /réglé à 22 °C/.test(m2.texteInventaire()) && /à fond \+ dégivrages/.test(m2.texteInventaire()), 'voiture : bornes restées en °F (61-82) lues 16 à 28 °C : ' + m2.texteInventaire());
  const n1 = appels.length;
  r = await m2.commande({ appareil: 'climate.voiture_chauffage', action: 'allumer' });
  const faits = appels.slice(n1).map((a) => a[0] + ' ' + (a[1].entity_id || '') + (a[1].temperature != null ? ' ' + a[1].temperature : ''));
  t(r.ok && r.voiture && faits[0] === 'climate/set_temperature climate.voiture_chauffage 28' && faits.includes('switch/turn_on switch.voiture_degivrage_avant') && faits.includes('switch/turn_on switch.voiture_degivrage_arriere') && !faits.some((f) => /salon/.test(f)) && /je te dirai si elle refuse/.test(r.info),
    '« chauffe la voiture » : à fond (28 °C, en °C) + 2 dégivrages : ' + JSON.stringify(faits));
  // Remarque du 03/12/26 : chauffer la voiture lance toujours les dégivrages avant et arrière, même avec une température,
  // et en mode économique (phrase pour Home Assistant) aussi, sans passer par son assistant (qui n'allume que le chauffage).
  let nX = appels.length;
  r = await m2.commande({ appareil: 'climate.voiture_chauffage', action: 'temperature', valeur: '22' });
  let fx = appels.slice(nX).map((a) => a[0] + ' ' + (a[1].entity_id || '') + (a[1].temperature != null ? ' ' + a[1].temperature : ''));
  t(r.ok && r.voiture && fx[0] === 'climate/set_temperature climate.voiture_chauffage 22' && fx.includes('switch/turn_on switch.voiture_degivrage_avant') && fx.includes('switch/turn_on switch.voiture_degivrage_arriere') && /22 °C/.test(r.info),
    '« chauffe la voiture à 22 » : 22 °C + 2 dégivrages (03/12/26) : ' + JSON.stringify(fx));
  const convs = []; const fC = globalThis.fetch;
  globalThis.fetch = async (url, o) => { if (url.endsWith('/api/conversation/process')) { convs.push(JSON.parse(o.body).text); return { status: 200, ok: true, json: async () => ({ response: { response_type: 'action_done', speech: { plain: { speech: 'Fait' } } } }) }; } return fC(url, o); };
  nX = appels.length;
  r = await m2.dire('chauffe la voiture');
  fx = appels.slice(nX).map((a) => a[0] + ' ' + (a[1].entity_id || '') + (a[1].temperature != null ? ' ' + a[1].temperature : ''));
  t(r.ok && r.voiture && !convs.length && fx[0] === 'climate/set_temperature climate.voiture_chauffage 28' && fx.includes('switch/turn_on switch.voiture_degivrage_avant') && fx.includes('switch/turn_on switch.voiture_degivrage_arriere') && /à fond, avec les dégivrages avant et arrière/.test(r.dire) && /je te dirai si elle refuse/.test(r.dire),
    'mode économique, « chauffe la voiture » : à fond + 2 dégivrages, sans l\'assistant de Home Assistant (03/12/26) : ' + JSON.stringify(fx) + ' ' + r.dire);
  nX = appels.length;
  r = await m2.dire('démarre la voiture à 20 degrés dans 10 minutes');
  fx = appels.slice(nX).map((a) => a[0] + ' ' + (a[1].entity_id || '') + (a[1].temperature != null ? ' ' + a[1].temperature : ''));
  t(r.ok && fx[0] === 'climate/set_temperature climate.voiture_chauffage 20' && fx.filter((f) => /switch\/turn_on/.test(f)).length === 2 && /à 20 degrés/.test(r.dire), 'mode économique, « démarre la voiture à 20 degrés » : 20 °C + dégivrages : ' + JSON.stringify(fx));
  nX = appels.length;
  r = await m2.dire('éteins le chauffage de la voiture'); await m2.dire('allume la lumière du salon');
  t(convs.length === 2 && appels.length === nX, 'mode économique : « éteins le chauffage de la voiture » et la lumière passent encore par l\'assistant de Home Assistant : ' + JSON.stringify(convs));
  globalThis.fetch = fC;
  const n2 = appels.length;
  r = await m2.commande({ appareil: 'switch.voiture_degivrage_avant', action: 'allumer' });
  t(r.ok && r.voiture && /mise en marche demandée/.test(r.info) && !/éteint/.test(r.info), 'dégivrage de la voiture : « demandé », pas « éteint » (11h10) : ' + r.info);
  r = await m2.commande({ appareil: 'climate.voiture_chauffage', action: 'eteindre' });
  t(r.ok && appels.slice(n2).some((a) => a[0] === 'climate/set_hvac_mode' && a[1].hvac_mode === 'off') && appels.slice(n2).some((a) => a[0] === 'switch/turn_off'), 'éteindre le chauffage de la voiture coupe aussi les dégivrages');
  // Remarque du 19/11/26, 08h55 : ce que Home Assistant voit de la voiture, pour le journal (rien n'est envoyé à la voiture)
  voit[0].state = 'auto'; voit[0].attributes.temperature = 28; voit[1].state = 'on';
  voit.push({ entity_id: 'sensor.mg_remote_climate_state', state: 'on', attributes: {} },
    { entity_id: 'event.mg_command_error', state: new Date(Date.now() - 30000).toISOString(), attributes: { detail: 'The key is detected inside the vehicle.' } });
  const n3 = appels.length, ev = await m2.etatVoiture();
  t(/Chauffage de la voiture : auto \(consigne 28\)/.test(ev) && /pare-brise de la voiture : on/.test(ev) && /lunette arrière de la voiture : off/.test(ev) && /clim du module : on/.test(ev) && /refus du module à \d\dh\d\d : The key/.test(ev) && !/salon/i.test(ev) && appels.length === n3,
    'état de la voiture pour le journal (chauffage, dégivrages, module, refus), rien envoyé : ' + ev);
  voit.splice(-2, 2); voit[0].state = 'off'; voit[1].state = 'off';
  t(/clé à l'intérieur/.test(motVoiture('return code: 8, message: The key is detected inside the vehicle. Please adjust and try again.(64)')) && /appli MG/.test(motVoiture('return code: 401, message: {"code":401}')), 'refus de la voiture traduits (clé dedans, appli MG ouverte)');
  // Journal du 12/11/26, 08h26:10 : l'anglais du module n'est plus jamais dit tel quel
  t(/service MG/.test(motVoiture('API call POST /vehicle/control failed unexpectedly')) && !/API|failed/.test(motVoiture('API call POST /vehicle/control failed unexpectedly'))
    && !/[A-Za-z]{4,} [a-z]{3,} [a-z]{4,}ly/.test(motVoiture('Something odd happened unexpectedly')), 'refus de la voiture inconnu ou en anglais : une phrase en français (12/11/26, 08h26)');
  globalThis.fetch = f0;
}
// Journal du 11/11/26 (18h44:47, 20h58:53, 21h16:55, 21h18:22) : « allumer → ok — éteint ». La lumière qui reste éteinte
// est un échec ; une prise Wi-Fi qui met 2 s à dire son nouvel état est attendue ; le clignotement s'arrête si on lui
// redonne un ordre (remarque de 21h02:14) et une prise clignote 3 fois au plus, toutes les 2 s.
{
  const L = { entity_id: 'switch.balcon', state: 'off', attributes: { friendly_name: 'Éclairage balcon' } };
  let marche = false, retard = 0, appelsB = [];
  const f0 = globalThis.fetch;
  globalThis.fetch = async (url, o) => {
    if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({}) };
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => [L] };
    if (url.includes('/api/states/')) return { status: 200, ok: true, json: async () => L };
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => 'switch.balcon|Balcon|False|False' };
    if (url.includes('/api/services/')) {
      const svc = url.split('/api/services/')[1]; appelsB.push([svc, Date.now()]);
      if (marche) { const v = /turn_on/.test(svc) ? 'on' : /turn_off/.test(svc) ? 'off' : /toggle/.test(svc) ? (L.state === 'on' ? 'off' : 'on') : L.state; if (retard) setTimeout(() => { L.state = v; }, retard); else L.state = v; }
      return { status: 200, ok: true, json: async () => [] };
    }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const b = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  await b.rafraichir();
  let r = await b.commande({ appareil: 'switch.balcon', action: 'allumer' });
  t(!r.ok && /resté éteint/.test(r.info) && /ne dis surtout pas que c'est fait/.test(r.info), 'lumière restée éteinte après « allumer » : échec, jamais « ok — éteint » (11/11/26) : ' + r.info);
  marche = true; retard = 1500; L.state = 'off';
  r = await b.commande({ appareil: 'switch.balcon', action: 'allumer' });
  t(r.ok && /Éclairage balcon : allumé/.test(r.info), 'prise Wi-Fi qui dit son nouvel état 1,5 s plus tard : attendue, « allumé » : ' + r.info);
  retard = 0; L.state = 'on'; appelsB = [];
  r = await b.commande({ appareil: 'switch.balcon', action: 'clignoter', valeur: '5' });
  t(r.ok && /clignote 3 fois/.test(r.info), 'prise : 3 clignotements au plus : ' + r.info);
  await new Promise((z) => setTimeout(z, 2500));
  t(appelsB.length === 2 && appelsB[1][1] - appelsB[0][1] >= 1900, 'prise : une bascule toutes les 2 s : ' + JSON.stringify(appelsB));
  r = await b.commande({ appareil: 'switch.balcon', action: 'eteindre' });
  const n0 = appelsB.length;
  await new Promise((z) => setTimeout(z, 3000));
  t(r.ok && L.state === 'off' && appelsB.length === n0, 'éteindre pendant le clignotement : il s\'arrête et ne rallume pas la lampe ensuite : ' + JSON.stringify(appelsB.slice(n0)) + ' ' + L.state);
  globalThis.fetch = f0;
}
// Journal du 14/11/26, 15h02-15h03 : Home Assistant répondait, mais sa machine virtuelle n'avait plus d'IPv4 : télé,
// Chromecast et lumière jaune « injoignables » ensemble. Wilson doit dire la vraie panne, pas « la prise a perdu le Wi-Fi ».
{
  const E = [
    { entity_id: 'switch.lumiere_jaune_salon', state: 'unavailable', attributes: { friendly_name: 'Lumière jaune salon' } },
    { entity_id: 'media_player.tele', state: 'unavailable', attributes: { friendly_name: 'Télé' } },
    { entity_id: 'climate.voiture', state: 'off', attributes: { friendly_name: 'Voiture chauffage' } },
  ];
  const f0 = globalThis.fetch; const svc = [];
  globalThis.fetch = async (url) => {
    if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({}) };
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => E };
    if (url.includes('/api/states/')) { const id = url.split('/api/states/')[1]; return { status: 200, ok: true, json: async () => E.find((x) => x.entity_id === id) }; }
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => '' };
    if (url.includes('/api/services/') || url.includes('/reload')) { svc.push(url); return { status: 200, ok: true, json: async () => [] }; }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const c = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  await c.rafraichir();
  t(/c'est Home Assistant qui a perdu le réseau/.test(await c.etat()), 'tous les appareils injoignables ensemble (14/11/26) : maison_etat dit la vraie panne');
  const r = await c.commande({ appareil: 'switch.lumiere_jaune_salon', action: 'allumer' });
  t(!r.ok && /perdu le réseau de la maison/.test(r.info) && !/débrancher/.test(r.info) && !svc.length, 'commande pendant la panne : vraie panne dite, rien relancé ni envoyé : ' + r.info);
  t(/perdu le réseau/.test(c.texteInventaire()), 'inventaire donné à Gemini : la panne y est dite');
  E[1].state = 'off';
  const e1 = await (c.invAt = 0, c.etat());
  t(!/perdu le réseau/.test(e1), 'un seul appareil injoignable : pas de fausse alerte');
  // Journal du 14/11/26, 15h02:25 et 20h05:35 : « injoignable » lu dans l'état → Wilson refusait sans essayer maison_commande.
  t(/appelle QUAND MÊME maison_commande/.test(e1), 'maison_etat avec un appareil injoignable : « appelle quand même maison_commande » : ' + e1);
  await c.rafraichir();
  const ti = c.texteInventaire();
  t(/Lumière jaune salon.*injoignable \(si on te demande d'agir dessus, appelle QUAND MÊME maison_commande/.test(ti) && !/Télé.*QUAND MÊME/.test(ti), 'inventaire : seul l\'appareil injoignable porte « appelle quand même maison_commande » : ' + ti);
  E[0].state = 'off';
  t(!/QUAND MÊME/.test(await (c.invAt = 0, c.etat())), 'rien d\'injoignable : pas de consigne en plus');
  globalThis.fetch = f0;
}
// Journal du 15/11/26, 13h33:48 : télé branchée par câble à 12h57 (nouvelle adresse), Home Assistant la voyait « injoignable » ;
// « éteins la télé » → « ok — Télé : injoignable » et Wilson a dit « C'est fait, la télé est éteinte ». Elle était restée allumée.
{
  const E = [
    { entity_id: 'media_player.television', state: 'unavailable', attributes: { friendly_name: 'Télé' } },
    { entity_id: 'media_player.tele', state: 'unavailable', attributes: { friendly_name: 'Télé (Chromecast)' } },
    { entity_id: 'switch.balcon', state: 'off', attributes: { friendly_name: 'Éclairage balcon' } },
  ];
  const f0 = globalThis.fetch; const svc = []; let relance = 0, repare = false;
  globalThis.fetch = async (url, o) => {
    if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({}) };
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => E };
    if (url.includes('/api/states/')) { const id = url.split('/api/states/')[1]; return { status: 200, ok: true, json: async () => E.find((x) => x.entity_id === id) }; }
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => (/device_entities/.test(o.body) ? 'entree1' : E.map((e) => `${e.entity_id}||False|False`).join('\n')), json: async () => 'entree1' };
    if (url.includes('/reload')) { relance++; if (repare) E[0].state = 'on'; return { status: 200, ok: true, json: async () => ({}) }; }
    if (url.includes('/api/services/')) { svc.push(url.split('/api/services/')[1]); return { status: 200, ok: true, json: async () => [] }; }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const c = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  c._attendre = async (id, cond) => E.find((x) => x.entity_id === id);   // pas d'attente réelle dans le test
  await c.rafraichir();
  let r = await c.commande({ appareil: 'media_player.television', action: 'eteindre' });
  t(!r.ok && /ne répond pas à Home Assistant/.test(r.info) && /ne dis surtout pas que c'est fait/.test(r.info) && !svc.length && relance === 1, 'télé injoignable + « éteindre » (15/11/26, 13h33) : liaison relancée une fois, puis échec dit, jamais « ok » : ' + JSON.stringify({ r, svc, relance }));
  r = await c.commande({ appareil: 'media_player.television', action: 'volume', valeur: '20' });
  t(!r.ok && /ne répond pas/.test(r.info) && !svc.length, 'télé injoignable + volume : échec, rien envoyé');
  repare = true; relance = 0;
  r = await c.commande({ appareil: 'media_player.television', action: 'eteindre' });
  t(relance === 1 && svc.includes('media_player/turn_off'), 'liaison relancée qui répare : la commande part ensuite : ' + JSON.stringify(svc));
  E[0].state = 'unavailable'; svc.length = 0; await c.rafraichir();
  t(!c._verifie({ id: 'media_player.television', domaine: 'media_player', nom: 'Télé' }, false, 'Télé : injoignable').ok, 'télé injoignable juste après la commande : jamais « ok »');
  globalThis.fetch = f0;
}
// Journal du 05/12/26, 19h16:30 : « allumer » la télé et « appli YouTube » demandés à 2 s d'écart, exécutés en même temps :
// deux allumages envoyés, télé restée « éteint », YouTube « pas allumée à temps ». Ils passent maintenant l'un après l'autre.
{
  const E = [
    { entity_id: 'media_player.television', state: 'off', attributes: { friendly_name: 'Télé' } },
    { entity_id: 'remote.television', state: 'off', attributes: { friendly_name: 'Télé (télécommande)' } },
  ];
  const f0 = globalThis.fetch; const svc = [];
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  globalThis.fetch = async (url, o) => {
    if (url.endsWith('/api/config')) return { status: 200, ok: true, json: async () => ({}) };
    if (url.endsWith('/api/states')) return { status: 200, ok: true, json: async () => E };
    if (url.includes('/api/states/')) { const id = url.split('/api/states/')[1]; return { status: 200, ok: true, json: async () => E.find((x) => x.entity_id === id) }; }
    if (url.endsWith('/api/template')) return { status: 200, ok: true, text: async () => E.map((e) => `${e.entity_id}||False|False`).join('\n'), json: async () => '' };
    if (url.includes('/api/services/')) {
      const nom = url.split('/api/services/')[1], b = JSON.parse(o.body); svc.push(nom + (b.activity ? ' ' + b.activity : ''));
      if (nom === 'media_player/turn_on' || (nom === 'remote/turn_on' && !b.activity)) {
        // Allumage par la touche marche : elle bascule (un 2e appui pendant le démarrage la rééteint).
        const allume = E[0].state === 'off'; setTimeout(() => { E[0].state = E[1].state = allume ? 'on' : 'off'; }, 60);
      }
      if (nom === 'remote/turn_on' && b.activity) setTimeout(() => { E[1].attributes.current_activity = 'com.google.android.youtube.tv'; }, 30);
      return { status: 200, ok: true, json: async () => [] };
    }
    return { status: 404, ok: false, json: async () => ({}) };
  };
  const c = new Maison({ settings: { haUrl: 'https://ha.exemple.ts.net', haToken: 'bon' } });
  c._attendre = async (id, cond, ms) => { for (let i = 0; i < 20; i++) { const x = E.find((y) => y.entity_id === id); if (cond(x)) return x; await sleep(25); } return E.find((y) => y.entity_id === id); };
  await c.rafraichir();
  const [r1, r2] = await Promise.all([
    c.commande({ appareil: 'media_player.television', action: 'allumer' }),
    sleep(5).then(() => c.commande({ appareil: 'media_player.television', action: 'appli', valeur: 'YouTube' })),
  ]);
  t(r1.ok && r2.ok && /YouTube est ouvert/.test(r2.info) && E[0].state === 'on' && svc.filter((s) => /turn_on$/.test(s)).length === 1,
    'télé allumée puis YouTube demandés ensemble (05/12/26, 19h16) : l\'un après l\'autre, un seul allumage, YouTube ouvert : ' + JSON.stringify({ svc, r2, etat: E[0].state }));
  globalThis.fetch = f0;
}
console.log(`${ok}/${ok + ko} OK`); process.exit(ko ? 1 : 0);
