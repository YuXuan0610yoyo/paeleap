

# Paeleap: tests default to offline ZaoAPI mode.
import pytest as _paeleap_pytest


@_paeleap_pytest.fixture(autouse=True)
def _paeleap_disable_live_zao(monkeypatch):
    # app.py loads .env with override=False. Tests that mock the provider
    # may explicitly enable it using monkeypatch.setenv after this fixture.
    monkeypatch.setenv('ZAO_IMAGE_ENABLED', 'false')
