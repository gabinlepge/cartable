"""Le connecteur Moodle face à un faux Moodle local (aucun vrai Moodle n'est contacté)."""
import base64
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

from cartable.connecteurs import moodle

JETON = "a" * 32
COURS = [{"id": 7, "fullname": "Droit civil L1"}, {"id": 8, "fullname": "Forum des étudiants"}]
CONTENU = [{"modules": [
    {"name": "Séance 1", "contents": [
        {"type": "file", "filename": "cm1.pdf", "fileurl": "URL/webservice/pluginfile.php/1/cm1.pdf", "filesize": 9, "timemodified": 1768212000},
        {"type": "url", "filename": "lien", "fileurl": "https://exemple.fr"},
        {"type": "file", "filename": "photo.jpg", "fileurl": "URL/x.jpg", "timemodified": 1768212000}]},
    {"name": "Sans fichier"}]}]


class FauxMoodle(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def repondre(self, corps):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(corps)

    def do_POST(self):
        p = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        if self.path == "/login/token.php":
            return self.repondre(json.dumps({"token": JETON} if p["password"] == "bon" else {"error": "Identifiants invalides"}).encode())
        if p.get("wstoken") != JETON:
            return self.repondre(json.dumps({"exception": "x", "errorcode": "invalidtoken", "message": "Invalid token"}).encode())
        base = f"http://127.0.0.1:{self.server.server_port}"
        rep = {"core_webservice_get_site_info": {"userid": 3, "sitename": "Faux Moodle"},
               "core_enrol_get_users_courses": COURS,
               "core_course_get_contents": json.loads(json.dumps(CONTENU).replace("URL", base)),
               "mod_assign_get_assignments": {"courses": [{"id": 7, "fullname": "Droit civil L1", "assignments": [
                   {"name": "Fiche d'arrêt n°1", "duedate": 1768900000}, {"name": "Sans date", "duedate": 0}]}]}}[p["wsfunction"]]
        self.repondre(json.dumps(rep).encode())

    def do_GET(self):
        ok = parse_qs(urlsplit(self.path).query).get("token") == [JETON]
        self.repondre(b"%PDF-faux" if ok else b"refuse")


@pytest.fixture
def conn(faire_cfg):
    serveur = HTTPServer(("127.0.0.1", 0), FauxMoodle)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    cfg = faire_cfg()
    yield lambda jeton=JETON, **r: moodle.Connecteur(cfg, {"type": "moodle", "url": f"http://127.0.0.1:{serveur.server_port}/",
                                                           "jeton": jeton, **r})
    serveur.shutdown()


def test_documents_filtres_et_telechargement(conn, tmp_path):
    c = conn(ignorer=["forum"])
    docs = c.documents()
    assert [(d.nom, d.matiere, d.date) for d in docs] == [("cm1.pdf", "Droit civil L1", "2026-01-12")]  # ni lien, ni image, ni forum
    assert c.telecharger(docs[0], tmp_path).read_bytes() == b"%PDF-faux"
    assert "Faux Moodle" in c.verifier()


def test_devoirs_dates(conn):
    assert [d.titre for d in conn().devoirs()] == ["Fiche d'arrêt n°1"]


def test_jeton_refuse_message_clair_et_sans_jeton(conn):
    with pytest.raises(RuntimeError) as e:
        conn(jeton="mauvaisjeton").documents()
    assert "moodle-jeton" in str(e.value) and "mauvaisjeton" not in str(e.value)


def test_decoder_le_lien_sso():
    base, passeport = "https://moodle.exemple.fr", "abc123"
    signature = hashlib.md5((base + passeport).encode()).hexdigest()
    lien = "moodlemobile://token=" + base64.b64encode(f"{signature}:::{JETON}:::prive".encode()).decode()
    assert moodle.decoder(lien, base + "/", passeport) == (JETON, True)
    assert moodle.decoder(lien, "https://autre.exemple.fr", passeport) == (JETON, False)
    with pytest.raises(ValueError):
        moodle.decoder("https://moodle.exemple.fr/login", base, passeport)
    assert "passport=abc123" in moodle.adresse_sso(base, passeport)


def test_jeton_direct(conn):
    base = conn().base
    assert moodle.jeton_direct(base, "moi", "bon") == JETON
    with pytest.raises(ValueError):
        moodle.jeton_direct(base, "moi", "faux")
