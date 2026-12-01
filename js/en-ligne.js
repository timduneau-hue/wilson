// Wilson — le réseau marche-t-il vraiment ? (remarque de Timothée du 01/12/26, tablette : « pas de réseau » alors qu'il y
// en a ; onglet État : « Réseau : hors ligne »). Android dit parfois « hors ligne » (navigator.onLine faux) alors que le
// Wi-Fi marche, par exemple quand sa propre vérification de connexion échoue. Wilson s'y fiait sans rien essayer : plus de
// discussion, plus de reconnexion, tant qu'Android ne changeait pas d'avis. Maintenant, quand Android dit « hors ligne »,
// on demande vraiment à Google (sans clé : une simple réponse suffit) avant de croire à une coupure.

const PREUVE_MS = 60000;      // une réponse de Google il y a moins d'une minute : le réseau marche
const ECHEC_MS = 10000;       // essai raté il y a moins de 10 s : pas de nouvel essai (le regard appelle souvent)
const ESSAI_MS = 4000;        // délai maximal de l'essai
let vuA = 0, rateA = 0, essai = null;

// Le réseau marche (Android le dit, ou Google a répondu il y a peu malgré « hors ligne »).
export function enLigne() { return navigator.onLine || Date.now() - vuA < PREUVE_MS; }
// Android dit « hors ligne » mais Google répond (pour le journal et l'onglet État).
export function horsLigneFaux() { return !navigator.onLine && Date.now() - vuA < PREUVE_MS; }
// Google a répondu (connexion ouverte, réponse reçue) alors qu'Android dit « hors ligne » : preuve qu'il se trompe.
// (Une réponse reçue pendant qu'Android dit « en ligne » ne prouve rien pour une coupure qui viendrait après.)
export function reseauVu() { if (!navigator.onLine) { vuA = Date.now(); rateA = 0; } }

// Vrai si le réseau marche. Sans demander à Google quand Android dit « en ligne ». forcer : essai même avec une preuve
// récente (Android vient de dire « hors ligne » : le réseau a pu vraiment tomber).
export function verifierReseau({ forcer = false } = {}) {
  if (navigator.onLine) return Promise.resolve(true);
  const now = Date.now();
  if (!forcer && now - vuA < PREUVE_MS) return Promise.resolve(true);
  if (!forcer && now - rateA < ECHEC_MS) return Promise.resolve(false);
  if (essai) return essai;
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), ESSAI_MS);
  essai = fetch('https://generativelanguage.googleapis.com/', { mode: 'no-cors', cache: 'no-store', signal: ctl.signal })
    .then(() => { reseauVu(); return true; }, () => { rateA = Date.now(); return false; })
    .finally(() => { clearTimeout(t); essai = null; });
  return essai;
}
