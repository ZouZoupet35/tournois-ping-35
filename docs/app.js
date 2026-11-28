/* Tournois Ping 35 — application (JavaScript simple, sans dépendance). */
"use strict";

const URL_DONNEES = "data/tournois.json";
const URL_COMMUNES = "data/communes_35.json";
const JOURS_RAPPEL = 3;   // rappel X jours avant la date limite d'inscription

/* ------------------------------------------------------------------ */
/* Stockage sur le téléphone                                           */
/* ------------------------------------------------------------------ */
const stock = {
  lire(cle, defaut) {
    try { const v = localStorage.getItem(cle); return v === null ? defaut : JSON.parse(v); }
    catch { return defaut; }
  },
  ecrire(cle, valeur) {
    try { localStorage.setItem(cle, JSON.stringify(valeur)); } catch { /* plein ou bloqué */ }
  },
};

const etat = {
  donnees: stock.lire("donnees", null),      // dernier tournois.json reçu
  manuels: stock.lire("manuels", []),        // tournois ajoutés à la main
  favoris: new Set(stock.lire("favoris", [])),
  vus: stock.lire("vus", null),              // ids déjà vus (pour « Nouveau »)
  nouveaux: new Set(),
  position: stock.lire("position", null),    // {lat, lon}
  communes: [],
  filtres: { texte: "", type: "tous", mois: "", ville: "", distance: "" },
  horsLigne: false,
};

/* ------------------------------------------------------------------ */
/* Outils                                                              */
/* ------------------------------------------------------------------ */
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const lienSur = (u) => (/^https?:\/\//i.test(u || "") ? u : "");
const sansAccents = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

function aujourdhui() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function versDate(iso) { const [a, m, j] = iso.split("-").map(Number); return new Date(a, m - 1, j); }
function joursAvant(iso) { return Math.round((versDate(iso) - versDate(aujourdhui())) / 86400000); }
const fmtJour = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
const fmtMois = new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" });
const fmtCourt = new Intl.DateTimeFormat("fr-FR", { month: "short" });

function texteDates(t) {
  const d1 = fmtJour.format(versDate(t.date_debut));
  if (!t.date_fin || t.date_fin === t.date_debut) return d1;
  return `du ${d1} au ${fmtJour.format(versDate(t.date_fin))}`;
}

function distanceKm(a, b) {
  const R = 6371, rad = Math.PI / 180;
  const dLat = (b.lat - a.lat) * rad, dLon = (b.lon - a.lon) * rad;
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(x));
}

function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("visible");
  clearTimeout(toast.minuteur);
  toast.minuteur = setTimeout(() => el.classList.remove("visible"), 2600);
}

/* ------------------------------------------------------------------ */
/* Données                                                             */
/* ------------------------------------------------------------------ */
function tousLesTournois() {
  const auto = etat.donnees?.tournois || [];
  return [...auto, ...etat.manuels.map((t) => ({ ...t, manuel: true }))];
}

function aVenir() {
  const j = aujourdhui();
  return tousLesTournois()
    .filter((t) => t.date_debut && (t.date_fin || t.date_debut) >= j)
    .sort((a, b) => a.date_debut.localeCompare(b.date_debut) || a.ville.localeCompare(b.ville));
}

function trouver(id) { return tousLesTournois().find((t) => t.id === id); }

async function chargerDonnees({ manuel = false } = {}) {
  const btn = $("#btn-actualiser");
  btn.classList.add("tourne");
  try {
    const rep = await fetch(`${URL_DONNEES}?t=${Date.now()}`, { cache: "no-store" });
    if (!rep.ok) throw new Error(`HTTP ${rep.status}`);
    const donnees = await rep.json();
    if (!Array.isArray(donnees.tournois)) throw new Error("format inattendu");
    etat.donnees = donnees;
    etat.horsLigne = false;
    stock.ecrire("donnees", donnees);
    detecterNouveaux();
    if (manuel) toast("Liste à jour ✔");
  } catch (e) {
    etat.horsLigne = true;
    if (manuel) toast("Pas de connexion : affichage des dernières données");
  } finally {
    btn.classList.remove("tourne");
    afficher();
    verifierRappels();
  }
}

function detecterNouveaux() {
  const ids = (etat.donnees?.tournois || []).map((t) => t.id);
  if (etat.vus === null) {          // tout premier lancement : rien n'est « nouveau »
    etat.vus = ids;
  } else {
    const vus = new Set(etat.vus);
    ids.filter((id) => !vus.has(id)).forEach((id) => etat.nouveaux.add(id));
    etat.vus = [...new Set([...etat.vus, ...ids])].slice(-500);
  }
  stock.ecrire("vus", etat.vus);
}

async function chargerCommunes() {
  try {
    etat.communes = await (await fetch(URL_COMMUNES)).json();
    $("#communes").innerHTML = etat.communes.map((c) => `<option value="${esc(c.nom)}">`).join("");
  } catch { /* hors ligne : le formulaire acceptera quand même la saisie */ }
}

/* ------------------------------------------------------------------ */
/* Liste                                                               */
/* ------------------------------------------------------------------ */
function filtrer(liste) {
  const f = etat.filtres;
  const mots = sansAccents(f.texte).split(/\s+/).filter(Boolean);
  return liste.filter((t) => {
    if (f.type === "favoris" && !etat.favoris.has(t.id)) return false;
    if ((f.type === "fftt" || f.type === "loisir") && t.type !== f.type) return false;
    if (f.mois && !t.date_debut.startsWith(f.mois)) return false;
    if (f.ville && t.ville !== f.ville) return false;
    if (f.distance && etat.position) {
      if (t.lat == null || distanceKm(etat.position, t) > Number(f.distance)) return false;
    }
    if (mots.length) {
      const texte = sansAccents([t.nom, t.ville, t.adresse, t.tableaux, t.description].join(" "));
      if (!mots.every((m) => texte.includes(m))) return false;
    }
    return true;
  });
}

function remplirSelect(select, valeurs, libelle) {
  const actuel = select.value;
  const premier = select.options[0].outerHTML;
  select.innerHTML = premier + valeurs.map((v) => `<option value="${esc(v)}">${esc(libelle(v))}</option>`).join("");
  select.value = valeurs.includes(actuel) ? actuel : "";
}

function carteHTML(t) {
  const d = versDate(t.date_debut);
  const fav = etat.favoris.has(t.id);
  const dist = etat.position && t.lat != null ? ` · ${Math.round(distanceKm(etat.position, t))} km` : "";
  const plusieursJours = t.date_fin && t.date_fin !== t.date_debut;
  return `<li class="carte" data-id="${esc(t.id)}">
    <div class="date-bloc"><div class="jour">${d.getDate()}</div><div class="mois">${esc(fmtCourt.format(d))}</div></div>
    <div class="infos">
      <h3>${esc(t.nom)}</h3>
      <div class="ligne">📍 ${esc(t.ville)}${dist}${t.heure ? ` · ${esc(t.heure)}` : ""}${plusieursJours ? " · plusieurs jours" : ""}</div>
      <span class="badge ${t.type === "fftt" ? "fftt" : "loisir"}">${t.type === "fftt" ? "Homologué FFTT" : "Loisir"}</span>
      ${etat.nouveaux.has(t.id) ? '<span class="badge neuf">Nouveau</span>' : ""}
      ${t.manuel ? '<span class="badge perso">Ajouté par moi</span>' : ""}
    </div>
    <button class="etoile-btn ${fav ? "on" : ""}" data-fav="${esc(t.id)}" aria-label="${fav ? "Retirer des favoris" : "Ajouter aux favoris"}">${fav ? "★" : "☆"}</button>
  </li>`;
}

function afficherListe() {
  const avenir = aVenir();
  const mois = [...new Set(avenir.map((t) => t.date_debut.slice(0, 7)))];
  remplirSelect($("#f-mois"), mois, (m) => {
    const s = fmtMois.format(versDate(`${m}-01`)); return s[0].toUpperCase() + s.slice(1);
  });
  remplirSelect($("#f-ville"), [...new Set(avenir.map((t) => t.ville))].sort((a, b) => a.localeCompare(b, "fr")), (v) => v);
  etat.filtres.mois = $("#f-mois").value;
  etat.filtres.ville = $("#f-ville").value;

  const liste = filtrer(avenir);
  const ul = $("#liste");
  if (liste.length) {
    ul.innerHTML = liste.map(carteHTML).join("");
  } else if (avenir.length) {
    ul.innerHTML = `<li class="vide">Aucun tournoi ne correspond à ces filtres.</li>`;
  } else {
    ul.innerHTML = `<li class="vide">Aucun tournoi à venir pour le moment.<br><br>
      Les tournois homologués de la saison sont publiés au fil de l'année par le comité
      et la ligue. Vous pouvez ajouter vous-même un tournoi loisir avec le bouton ＋.</li>`;
  }

  const d = etat.donnees;
  let texte = `${liste.length} tournoi${liste.length > 1 ? "s" : ""}`;
  if (d?.maj) {
    const maj = new Date(d.maj);
    texte += ` · mis à jour le ${maj.toLocaleDateString("fr-FR")} à ${maj.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  }
  if (etat.horsLigne) texte += " · hors ligne";
  $("#etat").textContent = texte;
}

/* ------------------------------------------------------------------ */
/* Détail                                                              */
/* ------------------------------------------------------------------ */
function lienBouton(url, libelle, classe = "") {
  const u = lienSur(url);
  return u ? `<a class="bouton ${classe}" href="${esc(u)}" target="_blank" rel="noopener">${libelle}</a>` : "";
}

function lienAgenda(t) {
  const fin = versDate(t.date_fin || t.date_debut);
  fin.setDate(fin.getDate() + 1);
  const f = (d) => `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
  const p = new URLSearchParams({
    action: "TEMPLATE", text: t.nom,
    dates: `${t.date_debut.replaceAll("-", "")}/${f(fin)}`,
    location: t.adresse || `${t.ville} ${t.code_postal || ""}`,
    details: [t.heure && `Début : ${t.heure}`, lienSur(t.lien_inscription)].filter(Boolean).join("\n"),
  });
  return `https://calendar.google.com/calendar/render?${p}`;
}

function afficherDetail(id) {
  const t = trouver(id);
  const vue = $("#vue-detail");
  if (!t) { vue.innerHTML = `<p class="vide">Ce tournoi n'existe plus.</p>`; return; }
  const fav = etat.favoris.has(t.id);
  const lieu = t.adresse || `${t.ville} ${t.code_postal || ""}`;
  const carte = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
    t.adresse && !sansAccents(t.adresse).includes(sansAccents(t.ville)) ? `${t.adresse}, ${t.ville}` : lieu)}`;
  let limite = "";
  if (t.date_limite) {
    const n = joursAvant(t.date_limite);
    limite = fmtJour.format(versDate(t.date_limite)) +
      (n < 0 ? " (dépassée)" : n === 0 ? " (aujourd'hui !)" : ` (dans ${n} jour${n > 1 ? "s" : ""})`);
  }
  const champ = (titre, valeur) => (valeur ? `<div><dt>${titre}</dt><dd>${esc(valeur)}</dd></div>` : "");

  vue.innerHTML = `<article class="detail">
    <span class="badge ${t.type === "fftt" ? "fftt" : "loisir"}">${t.type === "fftt" ? "Homologué FFTT (points)" : "Loisir / Open à tous"}</span>
    ${t.manuel ? '<span class="badge perso">Ajouté par moi</span>' : ""}
    <h2>${esc(t.nom)}</h2>
    <dl>
      ${champ("Date", texteDates(t))}
      ${champ("Heure de début", t.heure)}
      ${champ("Lieu", t.adresse && sansAccents(t.adresse).includes(sansAccents(t.ville))
        ? t.adresse
        : `${t.adresse ? t.adresse + "\n" : ""}${t.ville}${t.code_postal ? ` (${t.code_postal})` : ""}`)}
      ${champ("Tableaux / catégories", t.tableaux)}
      ${champ("Prix d'inscription", t.prix)}
      ${champ("Date limite d'inscription", limite)}
      ${champ("N° d'homologation", t.homologation)}
      ${champ("Informations", t.description)}
    </dl>
    <div class="actions">
      <button class="bouton principal" id="d-fav">${fav ? "★ Retirer des favoris" : "☆ Ajouter aux favoris"}</button>
      <a class="bouton" href="${esc(carte)}" target="_blank" rel="noopener">🗺️ Ouvrir dans Google Maps</a>
      ${lienBouton(t.lien_inscription, "✍️ S'inscrire / site du tournoi")}
      ${lienBouton(t.lien_reglement, "📄 Règlement / affiche")}
      ${lienBouton(t.lien_source, "🔗 Source d'origine")}
      <a class="bouton" href="${esc(lienAgenda(t))}" target="_blank" rel="noopener">📅 Ajouter à mon agenda</a>
      ${t.manuel ? `<a class="bouton" href="#modif/${esc(t.id)}">✏️ Modifier</a>
        <button class="bouton danger" id="d-suppr">🗑️ Supprimer</button>` : ""}
    </div>
    ${t.sources?.length ? `<p class="sources-liste">Trouvé sur : ${t.sources.map(esc).join(", ")}</p>` : ""}
  </article>`;

  $("#d-fav").onclick = () => { basculerFavori(t.id); afficherDetail(id); };
  const suppr = $("#d-suppr");
  if (suppr) suppr.onclick = () => {
    if (!confirm("Supprimer ce tournoi de votre téléphone ?")) return;
    etat.manuels = etat.manuels.filter((m) => m.id !== t.id);
    stock.ecrire("manuels", etat.manuels);
    toast("Tournoi supprimé");
    history.back();
  };
}

/* ------------------------------------------------------------------ */
/* Favoris                                                             */
/* ------------------------------------------------------------------ */
function basculerFavori(id) {
  if (etat.favoris.has(id)) { etat.favoris.delete(id); toast("Retiré des favoris"); }
  else { etat.favoris.add(id); toast("Ajouté aux favoris ★"); }
  stock.ecrire("favoris", [...etat.favoris]);
  partagerEtatAvecServiceWorker();
}

/* ------------------------------------------------------------------ */
/* Formulaire d'ajout / modification                                   */
/* ------------------------------------------------------------------ */
function ouvrirFormulaire(id) {
  const form = $("#formulaire");
  form.reset();
  $("#erreur-form").textContent = "";
  form.dataset.id = id || "";
  const t = id ? etat.manuels.find((m) => m.id === id) : null;
  if (t) for (const el of form.elements) if (el.name && t[el.name] != null) el.value = t[el.name];
}

function enregistrerFormulaire(ev) {
  ev.preventDefault();
  const form = ev.target;
  const v = Object.fromEntries(new FormData(form).entries());
  for (const k in v) v[k] = String(v[k]).trim();
  const erreur = (m) => { $("#erreur-form").textContent = m; };

  if (!v.nom) return erreur("Indiquez le nom du tournoi.");
  if (!v.date_debut) return erreur("Indiquez la date de début.");
  if (v.date_fin && v.date_fin < v.date_debut) return erreur("La date de fin est avant la date de début.");
  const commune = etat.communes.find((c) => sansAccents(c.nom) === sansAccents(v.ville));
  if (etat.communes.length && !commune) return erreur("Choisissez une commune d'Ille-et-Vilaine dans la liste.");
  for (const k of ["lien_inscription", "lien_source", "lien_reglement"]) {
    if (v[k] && !lienSur(v[k])) return erreur("Les liens doivent commencer par https://");
  }

  const t = {
    ...v,
    id: form.dataset.id || `m-${Date.now()}`,
    date_fin: v.date_fin || v.date_debut,
    ville: commune ? commune.nom : v.ville,
    code_postal: commune ? commune.cp[0] || "35" : "35",
    lat: commune ? commune.lat : null,
    lon: commune ? commune.lon : null,
    sources: ["Ajout manuel"],
  };
  const i = etat.manuels.findIndex((m) => m.id === t.id);
  if (i >= 0) etat.manuels[i] = t; else etat.manuels.push(t);
  stock.ecrire("manuels", etat.manuels);
  partagerEtatAvecServiceWorker();
  toast("Tournoi enregistré ✔");
  location.replace(`#t/${encodeURIComponent(t.id)}`);
}

/* ------------------------------------------------------------------ */
/* Sauvegarde / restauration                                           */
/* ------------------------------------------------------------------ */
function exporter() {
  const contenu = JSON.stringify({ version: 1, manuels: etat.manuels, favoris: [...etat.favoris] }, null, 1);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([contenu], { type: "application/json" }));
  a.download = `tournois-ping-35-sauvegarde-${aujourdhui()}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

async function importer(fichier) {
  try {
    const d = JSON.parse(await fichier.text());
    if (!Array.isArray(d.manuels)) throw new Error();
    const ids = new Set(etat.manuels.map((m) => m.id));
    const ajouts = d.manuels.filter((m) => m && m.id && m.nom && m.date_debut && !ids.has(m.id));
    etat.manuels.push(...ajouts);
    (d.favoris || []).forEach((id) => etat.favoris.add(id));
    stock.ecrire("manuels", etat.manuels);
    stock.ecrire("favoris", [...etat.favoris]);
    partagerEtatAvecServiceWorker();
    toast(`${ajouts.length} tournoi(s) restauré(s)`);
  } catch {
    toast("Ce fichier n'est pas une sauvegarde valide");
  }
}

/* ------------------------------------------------------------------ */
/* Rappels, notifications, service worker                              */
/* ------------------------------------------------------------------ */
function favorisAvecLimite() {
  return aVenir()
    .filter((t) => etat.favoris.has(t.id) && t.date_limite)
    .map((t) => ({ id: t.id, nom: t.nom, date_limite: t.date_limite }));
}

function verifierRappels() {
  const zone = $("#bandeaux");
  const fermes = new Set(stock.lire("bandeaux_fermes", []));
  const messages = [];
  for (const f of favorisAvecLimite()) {
    const n = joursAvant(f.date_limite);
    if (n >= 0 && n <= JOURS_RAPPEL && !fermes.has(`limite-${f.id}`)) {
      messages.push({ cle: `limite-${f.id}`, id: f.id,
        texte: `⏰ Inscriptions « ${f.nom} » : ${n === 0 ? "dernier jour aujourd'hui" : `clôture dans ${n} jour${n > 1 ? "s" : ""}`}` });
    }
  }
  if (etat.nouveaux.size) {
    messages.push({ cle: `neuf-${[...etat.nouveaux].sort().join()}`,
      texte: `🆕 ${etat.nouveaux.size} nouveau${etat.nouveaux.size > 1 ? "x" : ""} tournoi${etat.nouveaux.size > 1 ? "s" : ""} depuis votre dernière visite` });
  }
  zone.innerHTML = messages.filter((m) => !fermes.has(m.cle)).map((m) =>
    `<div class="bandeau" data-cle="${esc(m.cle)}" ${m.id ? `data-id="${esc(m.id)}"` : ""}>
      <span>${esc(m.texte)}</span><button aria-label="Fermer">×</button></div>`).join("");

  // Le service worker se charge des notifications Android (sans doublon).
  navigator.serviceWorker?.controller?.postMessage({ type: "verifier" });
}

async function partagerEtatAvecServiceWorker() {
  // Le service worker n'a pas accès au localStorage : on lui laisse une copie.
  if (!("caches" in window)) return;
  try {
    const cache = await caches.open("tournois-etat");
    await cache.put("etat.json", new Response(JSON.stringify({
      favoris: favorisAvecLimite(),
      notifications: "Notification" in window && Notification.permission === "granted",
      joursRappel: JOURS_RAPPEL,
    })));
  } catch { /* sans importance */ }
}

async function enregistrerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  try {
    const reg = await navigator.serviceWorker.register("sw.js");
    await partagerEtatAvecServiceWorker();
    // Vérification en arrière-plan (Chrome Android, application installée)
    if ("periodicSync" in reg) {
      const perm = await navigator.permissions.query({ name: "periodic-background-sync" }).catch(() => null);
      if (perm?.state === "granted") {
        await reg.periodicSync.register("maj-tournois", { minInterval: 12 * 3600 * 1000 }).catch(() => {});
      }
    }
  } catch (e) { console.warn("Service worker non enregistré", e); }
}

function afficherReglages() {
  const theme = stock.lire("theme", "auto");
  document.querySelectorAll("[data-theme-choix]").forEach((b) =>
    b.classList.toggle("actif", b.dataset.themeChoix === theme));

  const n = "Notification" in window ? Notification.permission : "absent";
  $("#notif-etat").textContent = {
    granted: "✔ Notifications activées.",
    denied: "Notifications bloquées : autorisez-les dans les réglages Android de l'application.",
    default: "Notifications désactivées.",
    absent: "Ce navigateur ne gère pas les notifications.",
  }[n];
  $("#btn-notif").hidden = n !== "default";

  const d = etat.donnees;
  $("#sources").innerHTML = (d?.sources || []).map((s) =>
    `<div class="source-ligne">${s.ok ? "✅" : "⚠️"} ${esc(s.nom)} — ${s.nb} tournoi(s)
      ${s.ok ? "" : `<br><small>En panne lors de la dernière collecte : anciennes données conservées.</small>`}</div>`).join("")
    + `<div class="source-ligne">✍️ Ajouts manuels — ${etat.manuels.length} tournoi(s)</div>`;
}

function appliquerTheme() {
  const theme = stock.lire("theme", "auto");
  if (theme === "auto") document.documentElement.removeAttribute("data-theme");
  else document.documentElement.dataset.theme = theme;
}

/* ------------------------------------------------------------------ */
/* Navigation (#t/ID, #ajout, #modif/ID, #reglages)                    */
/* ------------------------------------------------------------------ */
function afficher() {
  const h = decodeURIComponent(location.hash.slice(1));
  const vues = { liste: "#vue-liste", detail: "#vue-detail", formulaire: "#vue-formulaire", reglages: "#vue-reglages" };
  let vue = "liste", titre = "Tournois Ping 35";
  if (h.startsWith("t/")) { vue = "detail"; titre = "Détail du tournoi"; afficherDetail(h.slice(2)); }
  else if (h === "ajout") { vue = "formulaire"; titre = "Ajouter un tournoi"; }
  else if (h.startsWith("modif/")) { vue = "formulaire"; titre = "Modifier le tournoi"; }
  else if (h === "reglages") { vue = "reglages"; titre = "Menu"; afficherReglages(); }
  else afficherListe();

  for (const [nom, sel] of Object.entries(vues)) $(sel).hidden = nom !== vue;
  $("#titre").textContent = titre;
  $("#btn-retour").hidden = vue === "liste";
  $("#btn-actualiser").hidden = vue !== "liste";
  $("#btn-reglages").hidden = vue !== "liste";
  $("#bandeaux").hidden = vue !== "liste";
}

window.addEventListener("hashchange", () => {
  const h = decodeURIComponent(location.hash.slice(1));
  if (h === "ajout") ouvrirFormulaire(null);
  if (h.startsWith("modif/")) ouvrirFormulaire(h.slice(6));
  afficher();
  window.scrollTo(0, 0);
});

/* ------------------------------------------------------------------ */
/* Tirer pour actualiser                                               */
/* ------------------------------------------------------------------ */
function activerTirerPourActualiser() {
  let depart = null;
  const ind = $("#tirer");
  window.addEventListener("touchstart", (e) => {
    depart = window.scrollY === 0 && !$("#vue-liste").hidden ? e.touches[0].clientY : null;
  }, { passive: true });
  window.addEventListener("touchmove", (e) => {
    if (depart === null) return;
    ind.classList.toggle("visible", e.touches[0].clientY - depart > 80);
  }, { passive: true });
  window.addEventListener("touchend", () => {
    if (ind.classList.contains("visible")) chargerDonnees({ manuel: true });
    ind.classList.remove("visible");
    depart = null;
  });
}

/* ------------------------------------------------------------------ */
/* Démarrage                                                           */
/* ------------------------------------------------------------------ */
function brancherEvenements() {
  $("#btn-retour").onclick = () => (history.length > 1 ? history.back() : (location.hash = ""));
  $("#btn-actualiser").onclick = () => chargerDonnees({ manuel: true });
  $("#btn-reglages").onclick = () => (location.hash = "reglages");
  $("#btn-ajouter").onclick = () => (location.hash = "ajout");
  $("#formulaire").addEventListener("submit", enregistrerFormulaire);

  $("#recherche").addEventListener("input", (e) => { etat.filtres.texte = e.target.value; afficherListe(); });
  document.querySelectorAll("[data-type]").forEach((b) => b.addEventListener("click", () => {
    etat.filtres.type = b.dataset.type;
    document.querySelectorAll("[data-type]").forEach((x) => x.classList.toggle("actif", x === b));
    afficherListe();
  }));
  $("#f-mois").onchange = (e) => { etat.filtres.mois = e.target.value; afficherListe(); };
  $("#f-ville").onchange = (e) => { etat.filtres.ville = e.target.value; afficherListe(); };
  $("#f-distance").onchange = (e) => {
    etat.filtres.distance = e.target.value;
    if (!e.target.value) return afficherListe();
    if (!navigator.geolocation) { toast("Localisation non disponible"); return; }
    toast("Recherche de votre position…");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        etat.position = { lat: p.coords.latitude, lon: p.coords.longitude };
        stock.ecrire("position", etat.position);
        afficherListe();
      },
      () => {
        if (etat.position) { toast("Position actuelle indisponible : dernière position utilisée"); afficherListe(); }
        else { toast("Impossible d'obtenir votre position"); e.target.value = ""; etat.filtres.distance = ""; }
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 3600000 },
    );
  };

  $("#liste").addEventListener("click", (e) => {
    const etoile = e.target.closest("[data-fav]");
    if (etoile) { basculerFavori(etoile.dataset.fav); afficherListe(); return; }
    const carte = e.target.closest(".carte");
    if (carte) location.hash = `t/${encodeURIComponent(carte.dataset.id)}`;
  });

  $("#bandeaux").addEventListener("click", (e) => {
    const b = e.target.closest(".bandeau");
    if (!b) return;
    if (e.target.tagName === "BUTTON") {
      stock.ecrire("bandeaux_fermes", [...stock.lire("bandeaux_fermes", []), b.dataset.cle].slice(-200));
      b.remove();
    } else if (b.dataset.id) {
      location.hash = `t/${encodeURIComponent(b.dataset.id)}`;
    }
  });

  document.querySelectorAll("[data-theme-choix]").forEach((b) => b.addEventListener("click", () => {
    stock.ecrire("theme", b.dataset.themeChoix); appliquerTheme(); afficherReglages();
  }));
  $("#btn-notif").onclick = async () => {
    const r = await Notification.requestPermission();
    await partagerEtatAvecServiceWorker();
    await enregistrerServiceWorker();
    toast(r === "granted" ? "Notifications activées ✔" : "Notifications refusées");
    afficherReglages();
  };
  $("#btn-exporter").onclick = exporter;
  $("#fichier-import").onchange = (e) => { if (e.target.files[0]) importer(e.target.files[0]).then(afficherReglages); e.target.value = ""; };

  // Clic sur une notification Android -> ouvre le tournoi
  navigator.serviceWorker?.addEventListener("message", (e) => {
    if (e.data?.type === "ouvrir") location.hash = `t/${encodeURIComponent(e.data.id)}`;
  });
  // Retour sur l'application -> on vérifie s'il y a du nouveau
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") chargerDonnees();
  });
}

appliquerTheme();
brancherEvenements();
activerTirerPourActualiser();
if (location.hash.startsWith("#modif/")) ouvrirFormulaire(decodeURIComponent(location.hash.slice(7)));
afficher();
chargerCommunes();
chargerDonnees();
enregistrerServiceWorker();
