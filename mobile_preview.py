"""Read-only mobile simulation. All editing and exporting remain in the existing studio."""
from base64 import b64encode
from html import escape
from io import BytesIO


def _text(value):
    return escape(str(value or '')).replace('\r\n', '\n').replace('\r', '\n').replace('\n', '<br>')


def _image(image):
    # Resize only the on-screen preview; never mutate the exported source image.
    picture = image.convert('RGB')
    picture.thumbnail((780, 1400))
    buf = BytesIO()
    picture.save(buf, format='JPEG', quality=85, optimize=True)
    return '<img draggable="false" alt="" src="data:image/jpeg;base64,' + b64encode(buf.getvalue()).decode('ascii') + '">'


def mobile_markup(platform, title, caption, hashtags, images, *, cn=False, ai=False):
    platform = platform if platform in ('xiaohongshu', 'douyin', 'weibo') else 'xiaohongshu'
    def tr(en, zh):
        return zh if cn else en
    name = {'xiaohongshu': '小红书', 'douyin': '抖音', 'weibo': '微博'}[platform]
    author = '<div class="pp-author"><span class="pp-avatar">p.</span><span>PAELEAP Travel Notes</span></div>'
    bar = '<div class="pp-top"><span aria-hidden="true">‹</span><b>' + name + '</b><span aria-hidden="true">···</span></div>'
    title_html = '<h4 class="pp-title">' + _text(title) + '</h4>'
    body = '<div class="pp-caption">' + _text(caption) + '</div>'
    tags = '<div class="pp-tags">' + _text(hashtags) + '</div>'
    copy = '<section class="pp-copy">' + title_html + body + tags + '</section>'
    thumbs = ''.join('<div class="pp-slide">' + _image(im) + '</div>' for im in images)
    if images:
        media = '<div class="pp-media">' + thumbs + '</div>'
        if len(images) > 1:
            media += '<div class="pp-count">' + str(len(images)) + ' ' + tr('photos · scroll horizontally', '张图片 · 左右滑动') + '</div>'
    else:
        media = '<div class="pp-empty">' + tr('No image added', '尚未添加配图') + '</div>'
    credit = '<div class="pp-credit">' + tr('AI concept image · not a real photograph', 'AI 概念图 · 非现场实拍') + '</div>' if ai and images else ''
    if platform == 'weibo':
        content = author + copy + media + credit
        footer = tr('Share　　Comment　　Like', '转发　　评论　　点赞')
    elif platform == 'douyin':
        content = '<div class="pp-dark-media">' + media + '</div>' + author + copy + credit
        footer = tr('Like　　Comment　　Save　　Share', '点赞　　评论　　收藏　　分享')
    else:
        content = author + media + copy + credit
        footer = tr('Comment　　Like　　Save', '评论　　点赞　　收藏')
    return '<article class="pp-mobile pp-' + platform + '" aria-label="' + tr('Mobile post simulation', '手机图文模拟预览') + '">' + bar + '<div class="pp-scroll">' + content + '</div><footer class="pp-footer">' + footer + '</footer></article>'


def render_mobile_preview(result, label, lang, *, demo=False):
    import streamlit as st
    from publishing import export_images
    variants = result.get('variants', [])
    if not variants:
        return
    index = max(0, min(st.session_state.get('form_caption_variant', 0), len(variants)-1))
    draft = variants[index]
    prefix = f'form_draft_{index}_'
    title = st.session_state.get(prefix+'title', draft['title'])
    caption = st.session_state.get(prefix+'caption', draft['caption'])
    tags = st.session_state.get(prefix+'hashtags', ' '.join(draft['hashtags']))
    platform = result.get('text_plan', {}).get('platform', 'xiaohongshu')
    images = export_images(result, demo=demo)
    st.markdown(mobile_markup(platform, title, caption, tags, images, cn=lang=='中文',
                ai=demo or result.get('image_source') in ('ai_generated','bundled_ai_concept')),
                unsafe_allow_html=True)
    st.caption(label('390 px mobile simulation · actual layout varies by device and app version.',
                     '390 像素手机模拟预览 · 实际效果因设备和应用版本而异。'))
