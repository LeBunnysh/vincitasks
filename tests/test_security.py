"""Tests de non-régression des failles détectées par Bandit et Semgrep (Jour 3, partie C)."""

import runpy
from pathlib import Path

from flask import Flask

WSGI = Path(__file__).resolve().parent.parent / "wsgi.py"


def _creer(client, titre):
    return client.post("/tasks", json={"title": titre})


# --- B608 / tainted-sql-string : injection SQL dans la recherche -------------


def test_recherche_injection_sql_ne_renvoie_rien(client):
    _creer(client, "Préparer la démo")
    _creer(client, "Relire le rapport")
    resp = client.get("/tasks/search", query_string={"q": "' OR '1'='1"})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_recherche_fonctionne_toujours(client):
    _creer(client, "Préparer la démo")
    _creer(client, "Relire le rapport")
    resp = client.get("/tasks/search", query_string={"q": "rapport"})
    assert [t["title"] for t in resp.get_json()] == ["Relire le rapport"]


def test_recherche_jokers_sql_traites_comme_du_texte(client):
    _creer(client, "Préparer la démo")
    resp = client.get("/tasks/search", query_string={"q": "%"})
    assert resp.get_json() == []


# --- B506 / avoid-pyyaml-load : désérialisation YAML non sûre ----------------


def test_import_yaml_objet_python_refuse(client):
    charge = "!!python/object/apply:os.system ['true']\n"
    resp = client.post("/tasks/import", data=charge, content_type="application/x-yaml")
    assert resp.status_code == 400


def test_import_yaml_qui_n_est_pas_une_liste_refuse(client):
    resp = client.post("/tasks/import", data="titre: valeur\n", content_type="application/x-yaml")
    assert resp.status_code == 400


def test_import_yaml_valide_fonctionne_toujours(client):
    resp = client.post(
        "/tasks/import", data="- Tâche A\n- Tâche B\n", content_type="application/x-yaml"
    )
    assert resp.status_code == 201
    assert resp.get_json() == {"imported": 2}


# --- B104 / avoid_app_run_with_bad_host : serveur de développement -----------


def _parametres_app_run(monkeypatch, tmp_path):
    appels = {}
    monkeypatch.chdir(tmp_path)  # la base SQLite par défaut est créée ici

    def faux_run(self, host=None, port=None, debug=None, **kwargs):
        appels.update(host=host, port=port, debug=debug)

    monkeypatch.setattr(Flask, "run", faux_run)
    monkeypatch.delenv("FLASK_RUN_HOST", raising=False)
    monkeypatch.delenv("FLASK_DEBUG", raising=False)
    runpy.run_path(str(WSGI), run_name="__main__")
    return appels


def test_serveur_dev_sans_debug(monkeypatch, tmp_path):
    assert _parametres_app_run(monkeypatch, tmp_path)["debug"] is not True


def test_serveur_dev_pas_sur_toutes_les_interfaces(monkeypatch, tmp_path):
    assert _parametres_app_run(monkeypatch, tmp_path)["host"] not in ("0.0.0.0", "::")
