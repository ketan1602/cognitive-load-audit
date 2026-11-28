"""The identity-provider helper without docker: argv and environment of the container start,
the exports, and the CLI's loud errors. The real container is exercised by the keycloak tests."""

import socket
import subprocess

import pytest

from study.features.mcp import idp, idp_docker
from study.features.mcp.idp_realm import RealmAccess
from study.features.mcp.vocab import CONTAINER, ENV_IMAGE

SECRET = "s3cret-value-for-the-test"


class FakeDocker:
    def __init__(self, existing: bool = False) -> None:
        self.calls, self.existing = [], existing

    def __call__(self, *args, env=None):
        self.calls.append((args, env))
        out = CONTAINER if self.existing and args[0] == "ps" else ""
        return subprocess.CompletedProcess(args, 0, stdout=out, stderr="")


def test_start_passes_the_secret_in_the_environment_never_in_argv(monkeypatch):
    fake = FakeDocker()
    monkeypatch.setattr(idp_docker, "_docker", fake)
    idp_docker.start("image:tag", 4321, SECRET)
    args, env = fake.calls[-1]
    assert SECRET not in " ".join(args) and env[idp_docker.ADMIN_SECRET_ENV] == SECRET
    assert (
        idp_docker.ADMIN_SECRET_ENV in args
        and f"{idp_docker.ADMIN_SECRET_ENV}={SECRET}" not in args
    )
    assert "127.0.0.1:4321:8080" in args and "never" in args and CONTAINER in args
    assert args[-2:] == ("image:tag", "start-dev")


def test_start_refuses_a_missing_image_and_an_existing_container(monkeypatch):
    monkeypatch.setattr(idp_docker, "_docker", FakeDocker())
    with pytest.raises(idp_docker.IdpError, match="image"):
        idp_docker.start("", 1, SECRET)
    monkeypatch.setattr(idp_docker, "_docker", FakeDocker(existing=True))
    with pytest.raises(idp_docker.IdpError, match="down"):
        idp_docker.start("image:tag", 1, SECRET)


def test_remove_only_acts_when_the_container_exists(monkeypatch):
    absent, present = FakeDocker(), FakeDocker(existing=True)
    monkeypatch.setattr(idp_docker, "_docker", absent)
    assert idp_docker.remove() is False and all(c[0][0] != "rm" for c in absent.calls)
    monkeypatch.setattr(idp_docker, "_docker", present)
    assert idp_docker.remove() is True and present.calls[-1][0][:2] == ("rm", "-f")


def test_free_port_is_bindable_on_loopback():
    port = idp_docker.free_port()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))


def test_exports_cover_the_agent_settings_and_nothing_else():
    text = idp.exports(RealmAccess("http://127.0.0.1:1/realms/r", "a", "sec-a", "b", "sec-b"))
    names = [line.split("=")[0].removeprefix("export ") for line in text.splitlines()]
    assert names == [
        "ENG11_MCP_ISSUER", "ENG11_MCP_CLIENT_ID", "ENG11_MCP_CLIENT_SECRET",
        "ENG11_MCP_SHORT_CLIENT_ID", "ENG11_MCP_SHORT_CLIENT_SECRET",
    ]  # fmt: skip
    assert "admin" not in text.lower() and "sec-a" not in repr(
        RealmAccess("i", "a", "sec-a", "b", "sec-b")
    )


def test_cli_up_without_an_image_is_a_loud_error(monkeypatch, capsys):
    monkeypatch.delenv(ENV_IMAGE, raising=False)
    monkeypatch.setattr(idp_docker, "_docker", FakeDocker())
    assert idp.main(["up"]) == 2
    assert "image" in capsys.readouterr().err


def test_cli_down_reports_what_it_did(monkeypatch, capsys):
    monkeypatch.setattr(idp_docker, "_docker", FakeDocker(existing=True))
    assert idp.main(["down"]) == 0 and "removed" in capsys.readouterr().err
    monkeypatch.setattr(idp_docker, "_docker", FakeDocker())
    assert idp.main(["down"]) == 0 and "nothing" in capsys.readouterr().err
