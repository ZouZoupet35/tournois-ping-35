"""Tests du collecteur.  Lancer :  python -m unittest discover collector/tests"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import fusionner, tournoi, trouver_commune, trouver_dates  # noqa: E402
from sources import cdtt35, clubs35, ligue_bretagne, tennis2table, tournois_tt  # noqa: E402

REF = date(2026, 9, 1)


class Dates(unittest.TestCase):
    def test_formats(self):
        cas = {
            "Samedi 27 et Dimanche 28 Juin 2026": ("2026-06-27", "2026-06-28"),
            "les 13 & 14 Mai 2026": ("2026-05-13", "2026-05-14"),
            "16-17 mai 2026": ("2026-05-16", "2026-05-17"),
            "le dimanche 1er mars 2027": ("2027-03-01", "2027-03-01"),
            "le 12/04/2027": ("2027-04-12", "2027-04-12"),
            "rien du tout": ("", ""),
        }
        for texte, attendu in cas.items():
            self.assertEqual(trouver_dates(texte, REF), attendu, texte)

    def test_annee_devinee(self):
        # Publié en septembre 2026, "samedi 2 mai" = mai 2027
        self.assertEqual(trouver_dates("samedi 2 mai", REF)[0], "2027-05-02")
        self.assertEqual(trouver_dates("le 5 octobre", REF)[0], "2026-10-05")
        self.assertEqual(trouver_dates("le 10 mars", date(2027, 1, 15))[0], "2027-03-10")


class Communes(unittest.TestCase):
    def test_35(self):
        self.assertEqual(trouver_commune("Salle X - 35400 Saint-Malo")[0]["nom"], "Saint-Malo")
        self.assertEqual(trouver_commune("Tournoi à CESSON-SEVIGNE")[0]["nom"], "Cesson-Sévigné")

    def test_hors_35(self):
        self.assertIsNone(trouver_commune("Complexe sportif 56890 Plescop")[0])
        self.assertIsNone(trouver_commune("Tournoi à Lorient")[0])


class Doublons(unittest.TestCase):
    def test_fusion(self):
        a = tournoi(nom="A", date_debut="2027-01-10", ville="Vitré", code_postal="35500",
                    sources=["s1"])
        b = tournoi(nom="B", date_debut="2027-01-10", ville="VITRE", prix="8 €",
                    sources=["s2"])
        (f,) = fusionner([a, b])
        self.assertEqual((f["nom"], f["prix"], f["sources"]), ("A", "8 €", ["s1", "s2"]))


class Sources(unittest.TestCase):
    def test_cdtt35(self):
        page = """<span>Les Tournois homologués d'Ille-et-Vilaine - Saison 2026/2027</span>
        <table><tr><td colspan="3" class="titre">TT BRUZ (03350000) (homologation n°:1234/2026-R)</td></tr>
        <tr><td class="titrebold">Type:</td><td class="dataup">Régional</td></tr>
        <tr><td class="titrebold">Date:</td><td>Dimanche 14 Mars</td></tr>
        <tr><td class="titrebold">Lieu:</td><td>Salle Colette Besson - 35170 BRUZ</td></tr>
        <tr><td class="titrebold">Site WEB:</td><td><a href="https://ttbruz.fr">x</a></td></tr></table>"""
        (t,) = cdtt35.analyser(page)
        self.assertEqual((t["date_debut"], t["ville"], t["homologation"]),
                         ("2027-03-14", "Bruz", "1234/2026-R"))

    def test_cdtt35_format_change(self):
        with self.assertRaises(ValueError):
            cdtt35.analyser("<html>page en maintenance</html>")

    def test_ligue(self):
        article = {
            "date": "2026-10-02T10:00:00", "link": "https://lbretagnett.com/x",
            "title": {"rendered": "Tournoi de Noël loisir"},
            "content": {"rendered": "<p>Le club de Vitré organise un tournoi ouvert à tous "
                        "le samedi 19 décembre à 14h. Inscription 5 € par joueur.</p>"
                        "<a href='x'></a><a href=\"https://www.helloasso.com/a\">ici</a>"},
        }
        t = ligue_bretagne.analyser_article(article)
        self.assertEqual((t["type"], t["date_debut"], t["ville"], t["heure"]),
                         ("loisir", "2026-12-19", "Vitré", "14h00"))
        self.assertIn("5 €", t["prix"])
        self.assertEqual(t["lien_inscription"], "https://www.helloasso.com/a")

    def test_tennis2table(self):
        brut = {"title": "Tournoi National Visual", "date_start": "2027-01-02", "date_end": "2027-01-03",
                "location": "1d Boulevard de Dézerseul, 35510 Cesson-Sévigné",
                "department": "Ille-et-Vilaine (35)", "categories": ["Régional", "National B"],
                "lat": 48.1, "lng": -1.6, "permalink": "https://tennis2table.com/x"}
        t = tennis2table.convertir(brut)
        self.assertEqual((t["type"], t["ville"], t["date_fin"]), ("fftt", "Cesson-Sévigné", "2027-01-03"))
        # Mal classé « 35 » par le site mais situé ailleurs -> écarté
        faux = dict(brut, location="Snoopong, Mouscron", department="Ille-et-Vilaine (35)")
        self.assertIsNone(tennis2table.convertir(faux))
        loisir = dict(brut, categories=["Ouvert à tous"])
        self.assertEqual(tennis2table.convertir(loisir)["type"], "loisir")

    def test_tennis2table_fiche(self):
        page = """<a class="t2ttsi-btn" href="https://club.fr/inscription" target="_blank">Inscription</a>
        <article class="t2tFicheTournoi-card"><span class="time">9h00</span>
        <span class="t2tFicheTournoi-badge">60 places</span>
        <h3 class="t2tFicheTournoi-title">500 à 799 points</h3>
        <div class="t2tFicheTournoi-meta"><div><strong>Tarif :</strong> 8 €</div></div></article>"""
        f = tennis2table.analyser_fiche(page)
        self.assertEqual(f["lien_inscription"], "https://club.fr/inscription")
        self.assertEqual(f["heure"], "9h00")
        self.assertIn("500 à 799 points (60 places, 8 €)", f["tableaux"])
        self.assertEqual(f["prix"], "8€ par tableau")

    def test_tournois_tt(self):
        flux = """<rss><channel><item><title><![CDATA[TOURNOI X - Tournoi Régional | FFTT]]></title>
        <link>https://tournois-tt.fr/feed/1</link><ev:startdate>2027-02-06T00:00:00</ev:startdate>
        <ev:enddate>2027-02-06T00:00:00</ev:enddate><ev:location><![CDATA[Salle, 35500 VITRE]]></ev:location>
        <category><![CDATA[Régional]]></category></item>
        <item><title>Ailleurs</title><ev:startdate>2027-02-06</ev:startdate>
        <ev:location><![CDATA[Rue, 56000 VANNES]]></ev:location></item></channel></rss>"""
        (t,) = tournois_tt.analyser(flux)
        self.assertEqual((t["nom"], t["ville"], t["date_debut"]), ("TOURNOI X - Tournoi Régional", "Vitré", "2027-02-06"))

    def test_clubs(self):
        club = {"nom": "TT TEST", "commune": "Bruz"}
        ref = date(2026, 11, 1)
        ok = clubs35.candidat(club, "Tournoi de Noël", "<p>Le club organise son tournoi ouvert à tous "
                              "le samedi 19 décembre à 14h.</p>", "https://x", ref)
        self.assertEqual((ok["ville"], ok["type"], ok["date_debut"]), ("Bruz", "loisir", "2026-12-19"))
        self.assertIsNone(clubs35.candidat(club, "Résultats du tournoi", "le 19 décembre", "u", ref))
        self.assertIsNone(clubs35.candidat(club, "Nos joueurs au tournoi de Plescop",
                                           "Le 19 décembre, 3 joueurs à Plescop.", "u", ref))
        self.assertIsNone(clubs35.candidat(club, "Tournoi interne", "le 19 décembre, organisé", "u", ref))


class DoublonsVoisins(unittest.TestCase):
    def test_communes_voisines(self):
        a = tournoi(nom="Tournoi National TT FOUGERES-JAVENE-LECOUSSE", date_debut="2027-05-24",
                    ville="Fougères", code_postal="35300", sources=["s1"])
        b = tournoi(nom="9ème tournoi national B du TT Fougères/Javené/Lécousse", date_debut="2027-05-24",
                    ville="Javené", code_postal="35133", sources=["s2"])
        c = tournoi(nom="Tournoi de Vitré", date_debut="2027-05-24", ville="Vitré",
                    code_postal="35500", sources=["s3"])
        self.assertEqual(len(fusionner([a, b, c])), 2)


if __name__ == "__main__":
    unittest.main()
