"""Offline provider contract tests. No API calls or real tokens."""
import base64
from io import BytesIO
from unittest.mock import MagicMock
import json
import pytest
from PIL import Image
import zao_image


@pytest.mark.parametrize('mode', ['responses', 'images'])
def test_zao_image_contract(monkeypatch, mode):
    for name, value in {'ZAO_IMAGE_ENABLED':'true', 'ZAO_API_KEY':'test-only',
                        'ZAO_BASE_URL':'https://example.invalid/v1',
                        'ZAO_IMAGE_MODEL':'test-model', 'ZAO_IMAGE_API_MODE':mode}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv('ZAO_IMAGE_TOOL_MODEL', raising=False)
    buffer=BytesIO()
    Image.new('RGB', (20, 30)).save(buffer, format='PNG')
    encoded=base64.b64encode(buffer.getvalue()).decode()
    data={'output':[{'type':'image_generation_call','result':encoded}]} if mode=='responses' else {'data':[{'b64_json':encoded}]}
    response=MagicMock()
    response.__enter__.return_value=response
    response.status_code=200
    response.iter_content.return_value=[json.dumps(data).encode()]
    post=MagicMock(return_value=response)
    monkeypatch.setattr(zao_image.requests,'post',post)
    assert zao_image.generate_image('A canal concept','3:4').size==(20,30)
    assert post.call_count==1
    assert post.call_args.kwargs['allow_redirects'] is False
    assert post.call_args.kwargs['json']['model']=='test-model'
    assert post.call_args.args[0].endswith('/responses' if mode=='responses' else '/images/generations')
    response.status_code=403
    with pytest.raises(zao_image.ZaoImageError,match='403'):
        zao_image.generate_image('A canal concept')


def test_disabled_never_calls_provider(monkeypatch):
    monkeypatch.setenv('ZAO_IMAGE_ENABLED','false')
    post=MagicMock()
    monkeypatch.setattr(zao_image.requests,'post',post)
    with pytest.raises(zao_image.ZaoImageError,match='not configured'):
        zao_image.generate_image('A canal concept')
    post.assert_not_called()
