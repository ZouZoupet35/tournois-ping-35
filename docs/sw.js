/* Service worker : fonctionnement hors ligne + notifications.
   ⚠️ Après une modification de l'application (html/css/js), augmenter VERSION
   pour que les téléphones téléchargent la nouvelle version. */
const VERSION = "v1";
const CACHE_APP = `tournois-app-${VERSION}`;
const CACHE_DONNEES = "tournois-donnees";
const CACHE_ETAT = "tournois-etat";
const FICHIERS_APP = [
  "./", "index.html", "style.css", "app.js", "manifest.webmanifest",
  "icons/icon-192.png", "icons/icon-512.png", "data/communes_35.json",
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE_APP).then((c) => c.addAll(FICHIERS_APP)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const nom of await caches.keys()) {
      if (nom.startsWith("tournois-app-") && nom !== CACHE_APP) await caches.delete(nom);
    }
    await self.clients.claim();
  })());
});

/* Données : réseau d'abord, sinon dernière copie. Application : cache d'abord. */
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;

  if (url.pathname.endsWith("/data/tournois.json")) {
    e.respondWith((async () => {
      const cache = await caches.open(CACHE_DONNEES);
      try {
        const rep = await fetch(e.request);
        if (rep.ok) await cache.put("tournois.json", rep.clone());
        return rep;
      } catch {
        return (await cache.match("tournois.json")) || Response.error();
      }
    })());
    return;
  }

  e.respondWith((async () => {
    const enCache = await caches.match(e.request, { ignoreSearch: true });
    if (enCache) return enCache;
    try { return await fetch(e.request); }
    catch { return (await caches.match("index.html")) || Response.error(); }
  })());
});

/* ------------------------------------------------------------------ */
/* Notifications : nouveaux tournois + rappels de date limite          */
/* ------------------------------------------------------------------ */
async function lireJSON(cacheNom, cle, defaut) {
  try {
    const rep = await (await caches.open(cacheNom)).match(cle);
    return rep ? await rep.json() : defaut;
  } catch { return defaut; }
}
async function ecrireJSON(cacheNom, cle, valeur) {
  await (await caches.open(cacheNom)).put(cle, new Response(JSON.stringify(valeur)));
}

function aujourdhui() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function joursAvant(iso) {
  const [a, m, j] = iso.split("-").map(Number);
  const [a2, m2, j2] = aujourdhui().split("-").map(Number);
  return Math.round((new Date(a, m - 1, j) - new Date(a2, m2 - 1, j2)) / 86400000);
}

async function verifier({ telecharger }) {
  let donnees = null;
  if (telecharger) {
    try {
      const rep = await fetch(`data/tournois.json?t=${Date.now()}`, { cache: "no-store" });
      if (rep.ok) {
        await (await caches.open(CACHE_DONNEES)).put("tournois.json", rep.clone());
        donnees = await rep.json();
      }
    } catch { /* hors ligne */ }
  }
  if (!donnees) donnees = await lireJSON(CACHE_DONNEES, "tournois.json", null);
  const etat = await lireJSON(CACHE_ETAT, "etat.json", { favoris: [], notifications: false, joursRappel: 3 });
  const memoire = await lireJSON(CACHE_ETAT, "memoire-sw.json", { vus: null, rappels: [] });
  const notifier = etat.notifications && self.Notification?.permission === "granted";

  // 1) Nouveaux tournois
  if (donnees?.tournois) {
    const ids = donnees.tournois.map((t) => t.id);
    if (memoire.vus === null) {
      memoire.vus = ids;              // premier passage : on mémorise sans notifier
    } else {
      const vus = new Set(memoire.vus);
      const neufs = donnees.tournois.filter((t) => !vus.has(t.id));
      if (neufs.length && notifier) {
        const t = neufs[0];
        await self.registration.showNotification(
          neufs.length === 1 ? "Nouveau tournoi de ping 🏓" : `${neufs.length} nouveaux tournois de ping 🏓`,
          { body: neufs.length === 1 ? `${t.nom} – ${t.ville}, le ${t.date_debut.split("-").reverse().join("/")}` :
              neufs.slice(0, 3).map((x) => `${x.nom} (${x.ville})`).join("\n"),
            tag: "nouveaux", icon: "icons/icon-192.png", badge: "icons/icon-192.png",
            data: { id: neufs.length === 1 ? t.id : null } });
      }
      memoire.vus = [...new Set([...memoire.vus, ...ids])].slice(-500);
    }
  }

  // 2) Rappels avant la date limite d'inscription des favoris
  const deja = new Set(memoire.rappels);
  for (const f of etat.favoris || []) {
    const n = joursAvant(f.date_limite);
    const cle = `${f.id}|${f.date_limite}`;
    if (n >= 0 && n <= (etat.joursRappel || 3) && !deja.has(cle) && notifier) {
      await self.registration.showNotification("⏰ Inscription bientôt close", {
        body: `${f.nom} : ${n === 0 ? "dernier jour aujourd'hui" : `clôture dans ${n} jour${n > 1 ? "s" : ""}`}`,
        tag: `limite-${f.id}`, icon: "icons/icon-192.png", badge: "icons/icon-192.png", data: { id: f.id },
      });
      deja.add(cle);
    }
  }
  memoire.rappels = [...deja].slice(-300);
  await ecrireJSON(CACHE_ETAT, "memoire-sw.json", memoire);
}

// Vérification régulière en arrière-plan (Chrome Android, appli installée)
self.addEventListener("periodicsync", (e) => {
  if (e.tag === "maj-tournois") e.waitUntil(verifier({ telecharger: true }));
});
// Vérification demandée par l'application à chaque ouverture
self.addEventListener("message", (e) => {
  if (e.data?.type === "verifier") e.waitUntil(verifier({ telecharger: false }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const id = e.notification.data?.id;
  e.waitUntil((async () => {
    const fenetres = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    if (fenetres.length) {
      await fenetres[0].focus();
      if (id) fenetres[0].postMessage({ type: "ouvrir", id });
    } else {
      await self.clients.openWindow(id ? `./#t/${encodeURIComponent(id)}` : "./");
    }
  })());
});
