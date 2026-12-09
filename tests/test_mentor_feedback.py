from io import BytesIO
from zipfile import ZipFile
from PIL import Image
from publishing import post_content, make_post_package, export_images
from promotional_brief import build_detailed_brief, case_highlights
from template_engine import load_attraction, generate_drafts


def test_publish_uses_selected_edited_draft_and_ordered_files():
    result = {'variants': [{'title': 'A', 'caption': 'one', 'hashtags': ['#a']},
                           {'title': 'B', 'caption': 'two', 'hashtags': ['#b']}]}
    text = post_content(result, {'form_caption_variant': 1, 'form_draft_1_title': 'Edited',
                                 'form_draft_1_caption': 'My caption', 'form_draft_1_hashtags': '#new'})
    assert text == 'Edited\n\nMy caption\n\n#new'
    images = [Image.new('RGB', (3, 4), 'red'), Image.new('RGB', (3, 4), 'blue')]
    with ZipFile(BytesIO(make_post_package(text, images, 'douyin'))) as z:
        assert z.namelist() == ['caption.txt', 'images/01.png', 'images/02.png', 'README.txt']
        assert z.read('caption.txt').decode() == text
        assert Image.open(BytesIO(z.read('images/02.png'))).getpixel((0, 0)) == (0, 0, 255)
        assert 'creator.douyin.com' in z.read('README.txt').decode()
    assert post_content({}, {}) is None
    assert export_images({}) == []


def test_custom_audience_used_without_changing_facts():
    data = load_attraction('杭州西湖')
    b = build_detailed_brief(name=data['name'], category='自然景观', style='简洁', purpose='种草推荐',
        audience='一般游客', highlights=case_highlights(data), selected=['苏堤'], primary='苏堤', data=data)
    b['custom_answers'] = {'audience': '摄影爱好者', 'tone': '诗意', 'purpose': '品牌故事'}
    draft = generate_drafts(b)
    assert all('摄影爱好者' in v['caption'] for v in draft['versions'])
    assert all(v['used_fact_ids'] == b['used_fact_ids'] for v in draft['versions'])
    assert all('诗意' not in v['caption'] for v in draft['versions'])
