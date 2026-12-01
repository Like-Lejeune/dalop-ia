# SPDX-License-Identifier: AGPL-3.0-or-later
import httpx
import pytest
from fastapi.testclient import TestClient

from dlp_engine.api.main import create_app
from dlp_engine.pipeline import Engine
from dlp_sdk import DLPClient, DLPError, DLPUnavailable, restore


@pytest.fixture
def dlp() -> DLPClient:
    # Le SDK parle au vrai moteur, monté en mémoire.
    return DLPClient(http_client=TestClient(create_app(Engine())))


def test_scan(dlp):
    result = dlp.scan("Virer 50 000 FCFA au +237 699 12 34 56", app="crm", return_redacted=True)
    assert result.types == {"AMOUNT", "CM_PHONE"}
    assert result.max_severity == "high"
    assert result.redacted == "Virer [MONTANT_1] au [TELEPHONE_1]"
    assert result.has_sensitive_data


def test_redact_and_local_restore(dlp):
    red = dlp.redact("Mon numéro : 699123456")
    assert red.text == "Mon numéro : [TELEPHONE_1]"
    assert restore("Je note [TELEPHONE_1].", red.mapping) == "Je note 699123456."


def test_protect_session_keeps_tokens_consistent_across_calls(dlp):
    with dlp.protect() as p:
        first = p.redact("Client joignable au 699123456")
        second = p.redact("Nouveau numéro 677000111, l'ancien était 699123456")
        assert first == "Client joignable au [TELEPHONE_1]"
        assert second == "Nouveau numéro [TELEPHONE_2], l'ancien était [TELEPHONE_1]"
        assert p.restore("Appeler [TELEPHONE_2] puis [TELEPHONE_1]") == "Appeler 677000111 puis 699123456"
    assert p.mapping == {}  # vraies valeurs effacées à la sortie du bloc


def test_unknown_tokens_are_left_alone():
    assert restore("[INCONNU_1] et [TELEPHONE_1]", {"[TELEPHONE_1]": "699"}) == "[INCONNU_1] et 699"


def test_unavailable_engine_raises():
    def down(request):
        raise httpx.ConnectError("refusé", request=request)

    client = DLPClient(http_client=httpx.Client(base_url="http://dlp", transport=httpx.MockTransport(down)))
    with pytest.raises(DLPUnavailable):
        client.scan("bonjour")


def test_bad_request_raises_dlp_error():
    client = DLPClient(http_client=httpx.Client(
        base_url="http://dlp", transport=httpx.MockTransport(lambda r: httpx.Response(422, json={"detail": "x"}))))
    with pytest.raises(DLPError) as exc:
        client.redact("x")
    assert not isinstance(exc.value, DLPUnavailable)
