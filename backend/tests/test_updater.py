"""Buscar actualizaciones: git con repositorios temporales y GitHub simulado (sin red)."""
import hashlib
import io
import json
import subprocess
from pathlib import Path

import pytest

from engine import updater


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repos(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    git(origin, "config", "user.email", "t@example.com")
    git(origin, "config", "user.name", "t")
    (origin / "a.txt").write_text("1")
    git(origin, "add", ".")
    git(origin, "commit", "-q", "-m", "inicio")
    local = tmp_path / "local"
    git(tmp_path, "clone", "-q", str(origin), str(local))
    return origin, local


def commit(repo, name, text, msg):
    (repo / name).write_text(text)
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", msg)


def test_parse_version():
    assert updater.parse_version("v1.2.10") == (1, 2, 10)
    assert updater.parse_version("1.2") == (1, 2, 0)
    assert updater.parse_version("v1.10.0") > updater.parse_version("1.9.9")


def test_git_up_to_date(repos):
    _, local = repos
    info = updater.check_git(local, "1.1.0")
    assert info["available"] is False and info["behind"] == 0


def test_git_finds_and_applies_new_commits(repos):
    origin, local = repos
    commit(origin, "b.txt", "2", "Arreglo de la cámara")
    info = updater.check_git(local, "1.1.0")
    assert info["available"] and info["can_apply"] and info["behind"] == 1
    assert info["commits"][0]["subject"] == "Arreglo de la cámara"
    msg = updater.apply_git(local)
    assert (local / "b.txt").read_text() == "2" and "Actualizado" in msg
    assert updater.check_git(local, "1.1.0")["available"] is False


def test_git_never_overwrites_local_changes(repos):
    origin, local = repos
    commit(origin, "a.txt", "remoto", "cambio remoto")
    (local / "a.txt").write_text("mío")
    info = updater.check_git(local, "1.1.0")
    assert info["available"] and not info["can_apply"] and "cambios sin guardar" in info["reason"]


def test_git_with_own_commits_is_not_forced(repos):
    origin, local = repos
    commit(origin, "b.txt", "2", "remoto")
    git(local, "config", "user.email", "t@example.com")
    git(local, "config", "user.name", "t")
    commit(local, "c.txt", "3", "propio")
    info = updater.check_git(local, "1.1.0")
    assert not info["can_apply"] and "propios" in info["reason"]


RELEASE = {
    "tag_name": "v1.2.0", "body": "Novedades", "html_url": "https://github.com/RomeroG05/Rutinas/releases/tag/v1.2.0",
    "assets": [
        {"name": "Rutinas-Setup-1.2.0.exe", "size": 4,
         "browser_download_url": "https://github.com/RomeroG05/Rutinas/releases/download/v1.2.0/Rutinas-Setup-1.2.0.exe",
         "digest": "sha256:" + hashlib.sha256(b"exe!").hexdigest()},
        {"name": "rutinas_1.2.0_amd64.deb", "size": 4,
         "browser_download_url": "https://github.com/RomeroG05/Rutinas/releases/download/v1.2.0/rutinas_1.2.0_amd64.deb"},
    ],
}


def test_release_check(monkeypatch):
    monkeypatch.setattr(updater, "_http_json", lambda url, timeout=15: RELEASE)
    win = updater.check_release("windows", "1.1.0")
    assert win["available"] and win["can_apply"] and win["asset"]["name"].endswith(".exe")
    deb = updater.check_release("deb", "1.1.0")
    assert deb["can_apply"] and deb["asset"]["name"].endswith(".deb")
    port = updater.check_release("portable", "1.1.0")
    assert port["available"] and not port["can_apply"]
    assert updater.check_release("windows", "1.2.0")["available"] is False


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_download_checks_origin_and_hash(monkeypatch, tmp_path):
    asset = dict(RELEASE["assets"][0], url=RELEASE["assets"][0]["browser_download_url"])
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda req, timeout=60: FakeResp(b"exe!"))
    path = updater.download(asset, tmp_path)
    assert path.read_bytes() == b"exe!"
    # Huella distinta: no se queda el archivo.
    monkeypatch.setattr(updater.urllib.request, "urlopen", lambda req, timeout=60: FakeResp(b"mal!"))
    with pytest.raises(updater.UpdateError, match="huella"):
        updater.download(asset, tmp_path)
    assert not path.exists()
    # Fuera del repositorio de Rutinas: ni se descarga.
    with pytest.raises(updater.UpdateError, match="no viene"):
        updater.download(dict(asset, url="https://example.com/x.exe"), tmp_path)


def test_install_kind(tmp_path):
    assert updater.install_kind(False, tmp_path) == "source"
    (tmp_path / ".git").mkdir()
    assert updater.install_kind(False, tmp_path) == "git"
