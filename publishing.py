"""Manual publishing: exports only, never authenticates to a social platform."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED

from local_photo import adapt_photo
from platform_profiles import DEFAULT_PLATFORM, PLATFORM_PROFILES, platform_label
from xiaohongshu_templates import ordered_photos

CREATOR_URLS = {
    'xiaohongshu': 'https://creator.xiaohongshu.com/',
    'douyin': 'https://creator.douyin.com/',
    'weibo': 'https://weibo.com/',
}


def post_content(result, state):
    variants = result.get('variants', [])
    if not variants:
        return None
    index = max(0, min(state.get('form_caption_variant', 0), len(variants) - 1))
    draft = variants[index]
    prefix = f'form_draft_{index}_'
    return '\n\n'.join(state.get(prefix + key, ' '.join(draft[key]) if key == 'hashtags' else draft[key])
                         for key in ('title', 'caption', 'hashtags'))


def export_images(result, demo=False):
    plan = result.get('text_plan', {})
    platform = plan.get('platform', DEFAULT_PLATFORM)
    settings = result.get('image_settings', {})
    if settings.get('platform') != platform:
        settings = {'ratio': PLATFORM_PROFILES[platform]['recommendations']['default_ratio'], 'fit': 'pad'}
    photos = ordered_photos(plan, result.get('photos', []))
    if photos:
        return [adapt_photo(p['image'], settings['ratio'], settings['fit']) for p in photos]
    image = result.get('image')
    if image is None:
        return []
    if demo:
        from wuzhen_demo import _fitted_visual
        return [_fitted_visual(result)]
    if result.get('image_source') == 'local_upload':
        image = adapt_photo(image, settings['ratio'], settings['fit'])
    return [image]


def make_post_package(text, images, platform):
    """Fixed filenames; no credentials, user paths, or source photo metadata."""
    output = BytesIO()
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('caption.txt', text)
        for index, image in enumerate(images, 1):
            data = BytesIO()
            # A fresh RGB canvas strips EXIF and other source metadata.
            from PIL import Image
            clean = Image.new('RGB', image.size)
            clean.paste(image.convert('RGB'))
            clean.save(data, format='PNG')
            archive.writestr(f'images/{index:02d}.png', data.getvalue())
        archive.writestr('README.txt', 'Manual publishing / 手动发布\n' + CREATOR_URLS[platform] +
                         '\nReview the caption and media, sign in on the official platform, upload images in order, paste caption, then publish there.\n'
                         '请核对内容，在官方平台登录，按顺序上传图片，粘贴文案并确认发布。\n'
                         'No post has been published by Paeleap. / 本工具未自动发布。')
    return output.getvalue()


def render_publishing(result, label, lang, *, demo=False):
    import streamlit as st
    text = post_content(result, st.session_state)
    if text is None:
        return
    platform = result.get('text_plan', {}).get('platform', DEFAULT_PLATFORM)
    name = platform_label(platform, lang)
    images = export_images(result, demo=demo)
    st.markdown('### ' + label('Publish to ' + name, '发布到' + name))
    st.caption(label('Download your post and finish on the official platform. No account linking needed.',
                     '下载图文后，在官方平台完成发布。无需绑定账号。'))
    with st.expander(label('Copy caption', '复制文案')):
        st.code(text, language=None)
    st.download_button(label('Download post (.zip)', '下载图文（ZIP）'),
                       make_post_package(text, images, platform),
                       file_name=f'paeleap_{platform}_post.zip', mime='application/zip',
                       key='publish_bundle', width='stretch')
    st.caption(label('Unzip, upload images in order, and paste the caption.',
                     '解压后按顺序上传图片，再粘贴文案。'))
    if not images and platform in ('xiaohongshu', 'douyin'):
        st.info(label('Add an image in the Image step to publish.', '请先在配图步骤添加图片。'))
    if result.get('image_source') in ('bundled_ai_concept', 'ai_generated') or demo:
        st.caption(label('Review AI concept images and label generated content where required.',
                         '请核对 AI 概念图，并按要求标注生成内容。'))
    digest = sha256(text.encode('utf-8') + platform.encode('utf-8'))
    for image in images:
        digest.update(str(image.size).encode('ascii'))
        digest.update(image.tobytes())
    review = st.checkbox(label('I have reviewed the caption, facts, images and usage rights.',
                               '我已核对文案、事实、图片及使用权。'), key='publish_review_' + digest.hexdigest())
    # PAELEAP_DIRECT_PLATFORM_LINKS_V1
    # Navigation is not a publishing action: it must not require media or review.
    web_urls = {
        'xiaohongshu': 'https://www.xiaohongshu.com/explore',
        'douyin': 'https://www.douyin.com/',
        'weibo': 'https://weibo.com/',
    }
    st.link_button(label('Open ' + name + ' to publish', '前往' + name + '发布'),
                   CREATOR_URLS[platform], type='primary', width='stretch')
    if web_urls[platform] != CREATOR_URLS[platform]:
        st.link_button(label('Open ' + name + ' website', '打开' + name + '网页版'),
                       web_urls[platform], width='stretch')
    st.caption(label('Opens the official platform in a new tab. On mobile, open the app if your browser offers it. No content is uploaded automatically; review and publish there.',
                     '在新标签页打开官方平台。手机端如浏览器提示，可打开客户端。不会自动上传内容，请在平台核对并确认发布。'))
    with st.expander(label('Account security', '账号安全')):
        st.write(label('Paeleap does not connect to your account or request passwords, QR codes, cookies or tokens. Sign in and confirm publication only on the official platform.',
                       'Paeleap 不绑定账号，也不收集密码、登录二维码、Cookie 或令牌。请仅在官方平台登录并确认发布。'))
        st.caption(label('Direct publishing requires approved API permissions and secure OAuth integration. Opening the platform does not publish the post.',
                         '直接发布需要官方 API 授权和安全的 OAuth 集成。打开平台不代表已发布。'))
