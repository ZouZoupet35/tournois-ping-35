"""Tests du collecteur.  Lancer :  python -m unittest discover collector/tests"""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common import fusionner, tournoi, trouver_commune, trouver_dates  # noqa: E402
from sources import cdtt35, ligue_bretagne  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
