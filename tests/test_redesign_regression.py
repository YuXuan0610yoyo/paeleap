"""Regression coverage for the redesigned native Streamlit workflow."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_redesigned_image_navigation_preserves_caption(monkeypatch):
    # Never use paid generation for this regression test.
    monkeypatch.setenv('ZAO_IMAGE_ENABLED', 'false')
    import zao_image
    def unexpected(*args, **kwargs):
        raise AssertionError('Unexpected live image generation')
    monkeypatch.setattr(zao_image, 'generate_image', unexpected)
    a = AppTest.from_file(str(ROOT / 'app.py'), default_timeout=15).run()
    a.radio(key='language').set_value('English').run()
    a.button(key='enter_studio').click().run()
    assert not a.exception
    a.radio(key='platform').set_value('xiaohongshu').run()
    a.selectbox(key='input_category').select('古镇／历史街区').run()
    a.selectbox(key='example').select('乌镇西栅').run()
    a.multiselect(key='focus_choices').set_value(['水乡风景', '蓝印花布']).run()
    a.selectbox(key='target_audience').select('一般游客').run()
    a.selectbox(key='text_style').select('简洁').run()
    a.selectbox(key='copy_purpose').select('种草推荐').run()
    assert not a.button(key='generate_caption').disabled
    a.button(key='generate_caption').click().run()
    assert not a.exception
    result = a.session_state['result']
    brief = dict(result['text_plan'])
    brief.pop('language', None)
    from template_engine import generate_drafts
    expected = generate_drafts(brief, mode='offline')
    assert result['variants'][0]['caption'] == expected['versions'][0]['caption']
    original = a.text_area(key='draft_0_caption').value
    assert original == expected['versions'][0]['caption']
    # Navigation should neither crash nor regenerate the caption.
    a.radio(key='workspace').set_value('image').run()
    assert not a.exception
    assert a.button(key='generate_image').disabled
    assert not a.button(key='workflow_next').disabled
    a.button(key='workflow_next').click().run()
    assert not a.exception
    assert a.radio(key='workspace').value == 'preview'
    assert a.text_area(key='draft_0_caption').value == original
    a.text_area(key='draft_0_caption').set_value('保留我的最终文案').run()
    a.button(key='workflow_back').click().run()
    assert not a.exception
    a.button(key='workflow_next').click().run()
    assert not a.exception
    assert a.text_area(key='draft_0_caption').value == '保留我的最终文案'
