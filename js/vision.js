// Wilson — vision : caméra frontale, visages jusqu'à ~4 m, REGARD, images pour Gemini.
//
// Toute l'analyse se fait dans un Web Worker (js/vision-worker.js), sur un autre cœur du processeur :
// le fil principal ne fait que prendre l'image de la caméra et la lui passer → l'animation du visage reste fluide.
// Regard en deux étapes (testé sur photos) :
//  1. détecteur « longue portée » (MediaPipe Face Detection, modèle full) : trouve les visages, même loin ;
//  2. pour chaque visage, gros plan → repères fins (MediaPipe Face Landmarker) → orientation de la tête + yeux.

// Seuils (degrés / scores 0..1), après calibrage. Assez larges : on regarde rarement la tablette pile en face.
// Yeux bien ouverts (blink ≤ 0,55) : règle de Timothée du 01/11/26, il doit être SÛR que les yeux le regardent.
const LOOK = { yaw: 25, pitchUp: 28, pitchDown: -35, down: 0.6, blink: 0.55 };
// Regard confirmé : au moins 3 analyses de suite ET 0,6 s « regarde » (avant : 2 analyses, soit 0,25 s à 8 images/s).
// Un coup d'œil, une image furtive ou un faux visage ne suffisent plus (journal du 01/11/26, 19h13 : il a répondu
// alors que personne n'était devant la caméra).
export const LOOK_CONFIRM = { n: 3, ms: 600 };

export class Vision {
  constructor() {
    this.video = document.createElement('video'); this.video.muted = true; this.video.playsInline = true;
    this.snap = document.createElement('canvas'); this.snapG = this.snap.getContext('2d');
    this.mode = 'mouvement'; this.delegate = ''; this.gazeReady = false; this.modelsDone = false; this.errors = [];
    this.target = null; this.hasPerson = false; this.lastSeen = 0; this.motion = 0; this.light = 0.5; this.size = 0;
    this.fps = 3; this.mirror = true; this._timer = null; this.onPresence = null; this._busy = false; this._sentAt = 0;
    // Regard
    this.looking = false; this.lookAt = 0; this.faceAt = 0; this.gaze = null; this.faces = 0;
    this._facingN = 0; this._awayN = 0; this._facingSince = 0; this.sureAt = 0; this.lookInfo = null; this.onLook = null; this.forceLook = false; this.calib = { yaw: 0, pitch: 0, down: 0 };
    this.stats = { ms: 0, last: 0, trip: 0, n: 0 };
    this._lastResult = 0; this.restarts = 0; this.fixes = []; this.camRestarts = 0; this._noVideo = 0;
    // Relances de suite sans aucun résultat (remises à zéro au premier résultat) et délais : 8 s pour les 3 premières, puis
    // 1 min, sans jamais abandonner (journal du 29/11/26, 10h47 à 10h50 : 20 relances en 3 min, puis plus aucune, et Wilson
    // est resté aveugle 4 h 30, jusqu'au rechargement de la page). onBloquee : prévenu à la 5e relance de suite sans résultat, puis toutes les 30.
    this._suite = 0; this.delais = { relance: 8000, lente: 60000 }; this.onBloquee = null;
  }
  // L'analyse ne rend plus rien malgré au moins une relance.
  get bloquee() { return this._suite > 0; }
  // Plus de résultat depuis 2,5 s (caméra figée au retour d'arrière-plan, analyse bloquée…) : le regard n'est plus fiable.
  // L'appli ne s'en sert plus tant que ça dure (journal du 25/10/26 : « plus regardé / regardé » toutes les 3 s pendant 85 s).
  get stale() { return !!this.worker && this.modelsDone && !document.hidden && performance.now() - this._lastResult > 2500; }
  _constraints() { return { video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 15, max: 20 } }, audio: false }; }
  _trackDead() { const t = this.stream && this.stream.getVideoTracks()[0]; return !t || t.readyState === 'ended' || t.muted; }
  // Caméra figée (image absente depuis 5 s, appli au premier plan) : elle est rouverte.
  async _restartCamera(why = 'plus d\'image de la caméra depuis 5 s') {
    this.camRestarts++;
    this.onInfo && this.onInfo(`Vision : ${why} → caméra rouverte`);
    try {
      if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
      this.stream = await navigator.mediaDevices.getUserMedia(this._constraints());
      this.video.srcObject = this.stream; await this.video.play();
      this._lastResult = performance.now();
    } catch (e) { this.errors.push('caméra : ' + e.message); this.onInfo && this.onInfo('Vision : caméra impossible à rouvrir (' + e.message + ')'); }
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia(this._constraints());
    this.video.srcObject = this.stream; await this.video.play();
    this._startWorker();
    // Écran éteint / appli en arrière-plan : l'analyse est en pause, ce n'est pas une panne.
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this._lastResult = performance.now(); });
    this._loop();
  }

  // Analyse en arrière-plan. Si la carte graphique a déjà lâché sur cet appareil, processeur seulement (« ?cpu=1 »).
  _startWorker() {
    try {
      if (typeof OffscreenCanvas === 'undefined' || typeof createImageBitmap === 'undefined') throw new Error('navigateur trop ancien');
      let cpu = false; try { cpu = localStorage.getItem('wilson.vision.cpu') === '1'; } catch (_) {}
      const url = new URL('./vision-worker.js', import.meta.url); if (cpu) url.search = '?cpu=1';
      this.worker = new Worker(url);
      this.worker.onmessage = (e) => this._onMessage(e.data);
      this.worker.onerror = (e) => { this.errors.push('worker : ' + (e.message || 'erreur')); this._stopWorker(); };
      this._busy = false; this._lastResult = performance.now();
    } catch (e) { this.errors.push(e.message); this._stopWorker(); }
  }
  // L'analyse ne répond plus (8 s) : on la relance (Wilson ne doit jamais rester figé).
  _restartWorker(why) {
    this.restarts++; this._suite++;
    const n = this._suite;
    this.onInfo && this.onInfo(`Vision : ${why} → analyse relancée${n > 1 ? ` (${n}e fois de suite${n >= 3 ? ', prochain essai dans 1 min' : ''})` : ''}`);
    try { this.worker && this.worker.terminate(); } catch (_) {}
    this.worker = null; this.gazeReady = false; this.modelsDone = false; this.looking = false;
    // Une analyse neuve qui ne rend toujours rien : c'est l'image qui est figée (la caméra paraît vivante) → caméra rouverte aussi.
    if (n === 2 && !document.hidden && this.stream) this._restartCamera('analyse toujours sans résultat après une relance');
    this._startWorker();
    if (n >= 5 && (n - 5) % 30 === 0 && this.onBloquee) this.onBloquee(n);   // à la 5e, puis toutes les 30 (≈ 30 min)
  }

  stop() { clearTimeout(this._timer); this._stopWorker(); if (this.stream) this.stream.getTracks().forEach((t) => t.stop()); }
  _stopWorker() {
    if (this.worker) { try { this.worker.terminate(); } catch (_) {} }
    this.worker = null; this.gazeReady = false; this.modelsDone = true; this.mode = 'mouvement'; this._busy = false;
  }

  setRate(fps) { this.fps = fps; }

  _loop() {
    clearTimeout(this._timer);
    const pas = Math.max(1000 / this.fps, (this.stats.last || 0) * 1.5);
    this._timer = setTimeout(() => this._loop(), pas);   // ≤ 2/3 d'un cœur
    const now = performance.now();
    // La tablette elle-même était figée (journal du 03/12/26 : 56 gels de 10 à 75 s, 69 relances de l'analyse) : la boucle
    // n'a pas tourné, le résultat attend peut-être derrière. Ce n'est pas l'analyse qui est bloquée : on ne la relance pas
    // (une relance recharge tous ses modèles et charge encore plus une tablette déjà à la peine).
    const ecart = now - (this._loopAt || now); this._loopAt = now;
    if (ecart > (this._pas || pas) + 2500) { this._lastResult = Math.max(this._lastResult, now); this.gels = (this.gels || 0) + 1; }
    this._pas = pas;
    // Regard périmé : il n'est plus « regardé » (sinon l'appli croit qu'on le regarde encore, sans pouvoir le vérifier).
    if (this.stale && this.looking) { this.looking = false; this._facingN = 0; if (this.onLook) this.onLook(false); }
    if (!document.hidden && this.stream && (this.video.readyState < 2 || this._trackDead())) {
      this._noVideo = this._noVideo || now;
      if (now - this._noVideo > 5000 && this.camRestarts < 10) { this._noVideo = 0; this._restartCamera(); }
      return;
    }
    this._noVideo = 0;
    if (this.video.readyState < 2 || !this.worker) return;
    // (une analyse relancée qui ne se dit même plus prête est relancée aussi, au bout d'1 min)
    const attente = this._suite >= 3 || !this.modelsDone ? this.delais.lente : this.delais.relance;
    if ((this.modelsDone || this._suite) && !document.hidden && now - this._lastResult > attente) return this._restartWorker(`plus de réponse de l'analyse depuis ${Math.round(attente / 1000)} s`);
    if (this._busy && now - this._sentAt < 4000) return;          // une image à la fois : jamais de file d'attente
    this._busy = true; this._sentAt = now;
    const maxFaces = this.fps >= 8 && this.stats.n % 2 === 0 ? 2 : 1;   // 2e visage une fois sur deux
    createImageBitmap(this.video)
      .then((bmp) => {
        // Qui me regarde (PLAN 7 sexies, V4) : un visage redressé est demandé seulement quand la reconnaissance est prête à le traiter.
        const id = !!this.idWanted && performance.now() >= (this.idAfter || 0); if (id) this.idWanted = false;
        if (this.worker) this.worker.postMessage({ type: 'frame', bmp, maxFaces, id }, [bmp]); else bmp.close();
      })
      .catch(() => { this._busy = false; });
  }

  _onMessage(d) {
    if (d.type === 'ready') {
      this.mode = d.mode; this.delegate = d.delegate; this.gazeReady = !!d.gazeReady; this.modelsDone = true;
      this.errors.push(...(d.errors || []));
      if (d.errors && d.errors.length) console.warn('Vision :', d.errors.join(' · '));
      return;
    }
    if (d.type === 'health') {
      // La carte graphique a lâché (ou les repères échouaient) : retour au processeur, retenu pour cet appareil.
      this.delegate = d.delegate || this.delegate;
      if (d.from === 'GPU') { try { localStorage.setItem('wilson.vision.cpu', '1'); } catch (_) {} }
      const m = d.error ? `Vision : réparation impossible (${d.error})` : `Vision : ${d.kind === 'fd' ? 'détection des visages' : 'repères du regard'} en échec sur ${d.from === 'GPU' ? 'la carte graphique' : 'le processeur'} (${d.reason}) → repris sur le processeur`;
      this.fixes.push(m); this.onInfo && this.onInfo(m);
      return;
    }
    if (d.type === 'tuned') {
      if (d.kind === 'lm') this.delegate = d.delegate;
      this.tuned = this.tuned || {}; this.tuned[d.kind] = d;
      this.onInfo && this.onInfo(`Vision réglée — ${d.kind === 'fd' ? 'visages' : 'regard'} : ${d.keep === 'GPU' ? 'carte graphique' : 'processeur'} (processeur ${d.cpu} ms${d.gpu != null ? ', carte graphique ' + d.gpu + ' ms' : ''})`);
      return;
    }
    if (d.type !== 'result') return;
    const now = performance.now(); this._lastResult = now;
    this._busy = false;
    if (this._suite) { this.onInfo && this.onInfo(`Vision : analyse de nouveau active (après ${this._suite} relance${this._suite > 1 ? 's' : ''} de suite)`); this._suite = 0; }
    this.stats.trip = now - this._sentAt; this.stats.last = d.ms; this.stats.ms = this.stats.ms ? this.stats.ms * 0.6 + d.ms * 0.4 : d.ms; this.stats.n++;
    this.stats.fd = d.fdMs || 0; this.stats.lm = d.lmMs || 0;
    this.light = this.light * 0.9 + d.light * 0.1;
    this.motion = this.motion * 0.7 + Math.min(1, d.mn / 300) * 0.3;

    let found = null, facing = false;
    if (d.boxes) {
      this.faces = d.boxes.length;
      if (d.boxes.length) {
        const b = d.boxes[0]; this.faceAt = now;
        found = [b.cx, b.cy - b.h * 0.1, b.w];
        let idK = -1;
        d.faces.forEach((f, k) => {
          const g = f ? gazeFrom(f.m, f.bs, f.size, this.calib) : null;
          if (k === 0) this.gaze = g;
          if (g && g.facing) { facing = true; if (f.id && (idK < 0 || !(d.faces[idK] && d.faces[idK].facing))) idK = k; }
          if (f) f.facing = !!(g && g.facing);
          if (f && f.id && idK < 0) idK = k;
        });
        // Visage redressé pour la reconnaissance : celui qui regarde Wilson, sinon le plus proche. Les autres sont libérés.
        d.faces.forEach((f, k) => { if (f && f.id && k !== idK) { try { f.id.bmp.close(); } catch (_) {} } });
        if (idK >= 0) { const f = d.faces[idK]; if (this.onFaceId) this.onFaceId({ ...f.id, facing: f.facing, faces: d.boxes.length, size: f.size }); else try { f.id.bmp.close(); } catch (_) {} }
      } else this.gaze = null;
    } else if (d.mn > 25) found = [d.mx, d.my, 0.2];
    if (this.forceLook) { facing = true; this.faceAt = now; }

    // Lissage : regard confirmé après 3 analyses ET 0,6 s « regarde » ; 3 « ne regarde pas » pour s'éteindre.
    // lookAt = dernière analyse « regarde » (même non confirmée) ; sureAt = dernier instant où le regard était CONFIRMÉ :
    // c'est sureAt (jamais lookAt) qui permet à Wilson d'écouter et de répondre.
    if (facing) { if (!this._facingN) this._facingSince = now; this._facingN++; this._awayN = 0; this.lookAt = now; } else { this._awayN++; this._facingN = 0; }
    const was = this.looking;
    if (!this.looking && this._facingN >= LOOK_CONFIRM.n && now - this._facingSince >= LOOK_CONFIRM.ms) {
      this.looking = true;
      const g = this.gaze || {};
      this.lookInfo = { faces: this.faces, size: Math.round((g.size || 0) * 100) / 100, yaw: Math.round(g.gazeYaw || 0), pitch: Math.round(g.pitch || 0),
        blink: Math.round((g.blink || 0) * 100) / 100, ms: Math.round(now - this._facingSince), n: this._facingN, force: !!this.forceLook };
    }
    if (this.looking && this._awayN >= 3) this.looking = false;
    if (this.looking) this.sureAt = now;
    if (was !== this.looking && this.onLook) this.onLook(this.looking);

    if (found) {
      const sx = (found[0] - 0.5) * 2 * (this.mirror ? -1 : 1), sy = (found[1] - 0.45) * 2;
      const tx = Math.max(-1, Math.min(1, sx * 1.2)), ty = Math.max(-1, Math.min(1, sy * 0.8)), o = this.target;
      // Lissage + zone morte : les yeux suivent la personne sans trembler au rythme du détecteur.
      if (!o || Math.abs(tx - o[0]) > 0.25 || Math.abs(ty - o[1]) > 0.25) this.target = [tx, ty];
      else if (Math.abs(tx - o[0]) > 0.015 || Math.abs(ty - o[1]) > 0.015) this.target = [o[0] + (tx - o[0]) * 0.5, o[1] + (ty - o[1]) * 0.5];
      this.size = found[2];
      if (!this.hasPerson) { this.hasPerson = true; this.onPresence && this.onPresence(true); }
      this.lastSeen = now;
    } else if (this.hasPerson && now - this.lastSeen > 4000) {
      this.hasPerson = false; this.target = null; this.onPresence && this.onPresence(false);
    }
  }

  // Image JPEG (base64) de ce que voit Wilson, pour Gemini.
  snapshot(q = 0.72, max = 640) {
    if (this.video.readyState < 2) return null;
    const vw = this.video.videoWidth || 640, vh = this.video.videoHeight || 480, k = Math.min(1, max / Math.max(vw, vh));
    const w = Math.round(vw * k), h = Math.round(vh * k);
    if (this.snap.width !== w || this.snap.height !== h) { this.snap.width = w; this.snap.height = h; }
    this.snapG.drawImage(this.video, 0, 0, w, h);
    return this.snap.toDataURL('image/jpeg', q).split(',')[1];
  }
}

// Orientation (matrice 4×4 en colonnes) + mouvements des yeux → regarde-t-il la tablette ?
// yaw > 0 : tête tournée vers la droite de l'image ; les yeux peuvent compenser (« lookIn/Out » des blendshapes).
export function gazeFrom(m, bs, size = 0.1, calib = { yaw: 0, pitch: 0, down: 0 }) {
  const deg = 180 / Math.PI;
  const yaw = Math.atan2(-m[2], Math.hypot(m[6], m[10])) * deg - (calib.yaw || 0);
  const pitch = Math.atan2(m[6], m[10]) * deg - (calib.pitch || 0);
  const lookL = ((bs.eyeLookOutLeft || 0) + (bs.eyeLookInRight || 0)) / 2;     // yeux vers la gauche de la personne
  const lookR = ((bs.eyeLookInLeft || 0) + (bs.eyeLookOutRight || 0)) / 2;     // yeux vers la droite de la personne
  const down = ((bs.eyeLookDownLeft || 0) + (bs.eyeLookDownRight || 0)) / 2 - (calib.down || 0);
  const blink = ((bs.eyeBlinkLeft || 0) + (bs.eyeBlinkRight || 0)) / 2;
  const gazeYaw = yaw + (lookL - lookR) * 30;
  const facing = Math.abs(gazeYaw) <= LOOK.yaw && pitch <= LOOK.pitchUp && pitch >= LOOK.pitchDown && down <= LOOK.down && blink <= LOOK.blink;
  return { yaw, pitch, gazeYaw, down, blink, size, facing };
}
