"""Opt-in ZaoAPI image generation. Server-side only; never sends uploaded photos."""
import base64
import binascii
import os
from io import BytesIO
from urllib.parse import urlsplit

import requests
from PIL import Image


class ZaoImageError(RuntimeError):
    pass


def enabled():
    return (os.getenv('ZAO_IMAGE_ENABLED', '').lower() == 'true'
            and bool(os.getenv('ZAO_API_KEY', '').strip())
            and bool(os.getenv('ZAO_BASE_URL', '').strip())
            and bool(os.getenv('ZAO_IMAGE_MODEL', '').strip()))


def generate_image(prompt, ratio='1:1'):
    if not enabled():
        raise ZaoImageError('Image generation is not configured.')
    base = os.environ['ZAO_BASE_URL'].strip().rstrip('/')
    parsed = urlsplit(base)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ZaoImageError('The image generation service is not configured correctly. Contact support.')
    model = os.environ['ZAO_IMAGE_MODEL'].strip()
    mode = os.getenv('ZAO_IMAGE_API_MODE', 'responses').strip().lower()
    sizes = {'1:1': '1024x1024', '3:4': '1024x1536', '16:9': '1536x1024'}
    if ratio not in sizes:
        raise ZaoImageError('Unsupported image ratio.')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 24000:
        raise ZaoImageError('Invalid or overly long image prompt.')
    prompt = 'Generate one tourism concept illustration. Do not claim it is a real destination photograph.\n' + prompt
    if mode == 'responses':
        tool = {'type': 'image_generation', 'size': sizes[ratio]}
        tool_model = os.getenv('ZAO_IMAGE_TOOL_MODEL', '').strip()
        if tool_model:
            tool['model'] = tool_model
        payload = {'model': model, 'input': prompt, 'tools': [tool],
                   'tool_choice': {'type': 'image_generation'}, 'store': False}
        endpoint = '/responses'
    elif mode == 'images':
        payload = {'model': model, 'prompt': prompt, 'size': sizes[ratio], 'n': 1}
        endpoint = '/images/generations'
    else:
        raise ZaoImageError('The image generation service configuration is invalid. Contact support.')
    headers = {'Authorization': 'Bearer ' + os.environ['ZAO_API_KEY'].strip(), 'Accept': 'application/json'}
    try:
        # No automatic retries: an ambiguous timeout may already have incurred a charge.
        with requests.post(base + endpoint, json=payload, headers=headers, timeout=(10, 180),
                           allow_redirects=False, stream=True) as response:
            if not 200 <= response.status_code < 300:
                raise ZaoImageError(f'The image generation service returned HTTP {response.status_code}. Please check service availability or contact support.')
            raw = bytearray()
            for chunk in response.iter_content(65536):
                raw.extend(chunk)
                if len(raw) > 32 * 1024 * 1024:
                    raise ZaoImageError('Image response exceeds the allowed size.')
        import json
        data = json.loads(raw)
    except requests.Timeout:
        raise ZaoImageError('Image generation timed out. Check whether the request completed before trying again.') from None
    except requests.RequestException:
        raise ZaoImageError('Cannot connect to the image generation service. Check your connection or try again later.') from None
    except (ValueError, UnicodeError):
        raise ZaoImageError('The image generation service returned an invalid response.') from None
    if not isinstance(data, dict):
        raise ZaoImageError('Unsupported provider response.')
    if mode == 'responses':
        items = data.get('output') or []
        encoded = next((x.get('result') for x in items if isinstance(x, dict) and x.get('type') == 'image_generation_call' and x.get('result')), None)
    else:
        items = data.get('data') or []
        encoded = next((x.get('b64_json') for x in items if isinstance(x, dict) and x.get('b64_json')), None)
    if not isinstance(encoded, str):
        raise ZaoImageError('No base64 image returned. Confirm that this route supports synchronous image generation; URL-only and async responses are not implemented.')
    try:
        binary = base64.b64decode(encoded, validate=True)
        if len(binary) > 20 * 1024 * 1024:
            raise ZaoImageError('Generated image is too large.')
        with Image.open(BytesIO(binary)) as im:
            if im.width * im.height > 25_000_000:
                raise ZaoImageError('Generated image has too many pixels.')
            im.load()
            return im.convert('RGB')
    except (ValueError, binascii.Error, OSError, Image.DecompressionBombError):
        raise ZaoImageError('Provider returned an invalid image.') from None
