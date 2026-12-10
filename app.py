"""Bilingual tourism studio. Credentials and API calls remain server-side."""
import json
import os
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from ui_workspaces import render_navigation
from ui_results import render_results
from publishing import render_publishing
from local_photo import decode_photo, clear_photo_if_removed, remove_photo
from input_fields import render_input_fields
from platform_profiles import DEFAULT_PLATFORM, platform_label
from offline_studio import preserve_inputs, has_draft_edits, create_offline_preview
from studio_state import save_caption_output, retain_legacy_plans
import wuzhen_demo
from engine import (CATEGORY_CONFIG, DESTINATIONS, STYLES, plan, recommend_style,
                    generate_caption_variants, generate_cloudflare_image, video_plans,
                    render_slideshow, save_output, safe_error)

load_dotenv(dotenv_path=Path(__file__).resolve().parent / '.env', override=False)
st.set_page_config(page_title='PAELEAP | Creator Studio', page_icon='✦', layout='wide', initial_sidebar_state='collapsed')
demo_mode = st.query_params.get('demo') == 'wuzhen'

COPY = {'English': {'eyebrow': 'A LITTLE WANDER. A GREAT STORY.',
             'headline': 'Turn places into stories.',
             'subhead': 'Your next RedNote travel post, thoughtfully written and beautifully imagined.',
             'workspace': 'Start with a place',
             'workspace_sub': 'Set the scene. We’ll help you find the story.',
             'preview': 'Your story, taking shape',
             'preview_sub': 'Edit the title, caption or hashtags directly. No extra steps, just your own '
                            'voice.',
             'destination': 'Destination',
             'destination_help': 'Choose a researched location or enter your own.',
             'custom': 'Custom destination',
             'name': 'Tourist attraction',
             'scene': 'Category',
             'style': 'Visual direction',
             'recommend': 'Suggested for this attraction',
             'style_custom': 'You can choose any other style.',
             'audience': 'Target audience',
             'audience_default': 'First-time visitors',
             'angle': 'Creative angle',
             'angle_placeholder': 'e.g. a peaceful lakeside afternoon',
             'generate': 'Generate Caption',
             'generate_busy': 'Creating your story…',
             'no_result': 'Your next escape, imagined.',
             'no_result_sub': 'Add a place and choose your direction. Your image and story will appear here.',
             'tag1': 'DISCOVER',
             'tag2': 'CREATE',
             'tag3': 'REFINE',
             'image': 'AI concept image — not a real photograph',
             'download_image': 'Download image',
             'download_copy': 'Save caption',
             'download_json': '↓  Download JSON',
             'review': 'Quality review',
             'review_note': 'Review landmark accuracy, travel claims and any generated text before '
                            'publishing. Images and video are illustrative concepts.',
             'score': 'Weighted review score',
             'metric1': 'Visual quality · 25%',
             'metric2': 'Landmark accuracy · 25%',
             'metric3': 'Style consistency · 20%',
             'metric4': 'Cost efficiency · 15%',
             'metric5': 'Integration · 15%',
             'eval_download': '↓  Export review'},
 '中文': {'eyebrow': '灵感始于远方，故事由你书写',
        'headline': '让每个目的地，都有好故事。',
        'subhead': '从一个地名开始，用 AI 创作有温度的小红书旅行图文。',
        'workspace': '从一个目的地开始',
        'workspace_sub': '告诉我们你的灵感，其余交给创作。',
        'preview': '故事，正在发生',
        'preview_sub': '直接编辑标题、正文与话题标签，让文字更像你。',
        'destination': '目的地',
        'destination_help': '选择已研究的景点，或输入自定义景点。',
        'custom': '自定义景点',
        'name': '景点名称',
        'scene': '景点类别',
        'style': '视觉风格',
        'recommend': '根据景点类型推荐',
        'style_custom': '也可以自由选择其他风格。',
        'audience': '目标受众',
        'audience_default': '首次到访游客',
        'angle': '创作角度',
        'angle_placeholder': '例如：悠闲的湖边午后',
        'generate': '生成文案',
        'generate_busy': '正在创作旅行故事…',
        'no_result': '想象下一次出发。',
        'no_result_sub': '添加景点，选择创作方向，你的图片与故事将在这里出现。',
        'tag1': '发现',
        'tag2': '创作',
        'tag3': '优化',
        'image': 'AI 概念图片 — 非现场实拍',
        'download_image': '下载图片',
        'download_copy': '下载文案',
        'download_json': '↓  下载 JSON',
        'review': '内容质量检查',
        'review_note': '发布前请检查地标外观、旅行信息及生成文字。图片和视频均为概念示意。',
        'score': '加权评估分数',
        'metric1': '视觉质量 · 25%',
        'metric2': '地标准确性 · 25%',
        'metric3': '风格一致性 · 20%',
        'metric4': '成本效率 · 15%',
        'metric5': '集成性能 · 15%',
        'eval_download': '↓  导出评估'}}


def setting(name, default=''):
    """Read only server-side configuration; never put credentials in widget state."""
    if os.getenv(name):
        return os.environ[name]
    try:
        return str(st.secrets.get(name, default))
    except FileNotFoundError:
        return default


def changed(name, callback=None):
    st.session_state['form_' + name] = st.session_state[name]
    if callback:
        callback()


def field(widget, name, default, callback=None, **kwargs):
    """Durable form values survive label/format changes and Streamlit widget cleanup."""
    storage = 'form_' + name
    st.session_state.setdefault(storage, default)
    st.session_state[name] = st.session_state[storage]
    return widget(key=name, on_change=changed, args=(name, callback), **kwargs)


def use_preset():
    destination = st.session_state['form_destination']
    item = DESTINATIONS.get(destination)
    lang = st.session_state.get('language', 'English')
    st.session_state['form_attraction'] = item['labels'][lang] if item else ''
    st.session_state['name_is_preset'] = bool(item)
    if item and item['category']:
        st.session_state['form_category'] = item['category']


def edited_name():
    st.session_state['name_is_preset'] = False


def edited_audience():
    st.session_state['audience_is_default'] = False


def change_language():
    lang = st.session_state['language']
    destination = st.session_state.get('form_destination', 'west_lake')
    if st.session_state.get('name_is_preset', True) and destination in DESTINATIONS:
        st.session_state['form_attraction'] = DESTINATIONS[destination]['labels'][lang]
    if st.session_state.get('audience_is_default', True):
        st.session_state['form_audience'] = COPY[lang]['audience_default']


def return_home():
    st.session_state.pop('wuzhen_published_platform', None)
    st.session_state['show_studio'] = False


theme_type = getattr(getattr(st.context, 'theme', None), 'type', None) or st.get_option('theme.base') or 'light'
if theme_type == 'dark':
    st.markdown('<span class="studio-theme-dark" aria-hidden="true" style="display:none"></span>', unsafe_allow_html=True)
st.markdown('<style>' + (Path(__file__).parent / 'studio.css').read_text() + (Path(__file__).parent / 'workflow.css').read_text() + '</style>', unsafe_allow_html=True)
# Keep the in-progress inputs and the current workspace when its widgets are
# temporarily hidden on the welcome screen.
preserve_inputs()
if 'workspace' in st.session_state:
    st.session_state['workspace'] = st.session_state['workspace']
if not st.session_state.get('show_studio', False):
    from landing import render_landing
    render_landing(change_language)
    st.stop()
from landing import asset_data
platform_icon_css = ''.join(
    '--platform-' + name + ':url("' + asset_data('assets/platform-icons/' + filename) + '");'
    for name, filename in (('xiaohongshu', 'xiaohongshu.svg'),
                           ('douyin', 'douyin-note.svg'), ('weibo', 'weibo.svg'))
)
st.html('<style>' + (Path(__file__).parent / 'creator.css').read_text(encoding='utf-8') +
        (Path(__file__).parent / 'flow.css').read_text(encoding='utf-8') +
        (Path(__file__).parent / 'reference_layout.css').read_text(encoding='utf-8') +
        '</style>')
with st.container(key='creator_header'):
    bar_left, bar_right = st.columns([4, 1], gap='small', vertical_alignment='center')
    with bar_left:
        header_cn = st.session_state.get('language', '中文') == '中文'
        product_name = '文旅社媒内容创作工具' if header_cn else 'Tourism content studio'
        with st.container(key='creator_brand', horizontal=True, vertical_alignment='center', gap='small'):
            st.button('返回首页' if header_cn else 'Return home', key='home_logo', on_click=return_home,
                      help='返回首页' if header_cn else 'Return home')
            st.markdown('<div class="creator-brand-name">' + product_name + '</div>', unsafe_allow_html=True)
    with bar_right:
        lang = st.radio('EN | 中文',
            ['English', '中文'], format_func=lambda value: 'EN' if value == 'English' else '中文',
            horizontal=True, key='language', label_visibility='collapsed', on_change=change_language)
COPY['English']['prompt'] = 'Image prompt'
COPY['中文']['prompt'] = '图片提示词'
t = COPY[lang]
cn = lang == '中文'


def label(en, zh):
    return zh if cn else en


def go_to(step):
    st.session_state['next_workspace'] = step


def complete_demo_publish(platform):
    st.session_state['wuzhen_published_platform'] = platform


published_platform = st.session_state.get('wuzhen_published_platform')
if demo_mode and published_platform:
    platform_name = platform_label(published_platform, lang)
    with st.container(key='wuzhen_publish_page', horizontal_alignment='center'):
        with st.container(key='wuzhen_publish_receipt', border=True, width=480,
                          horizontal_alignment='center'):
            st.markdown('<span class="wuzhen-publish-check" aria-hidden="true">✓</span>',
                        unsafe_allow_html=True)
            st.markdown('## ' + label('Simulation complete', '模拟发布完成'))
            st.caption(label('Demo · Simulated publishing to {platform}.',
                             '演示模式 · 已模拟发布到{platform}。').format(platform=platform_name))
            st.button(label('Return home', '返回首页'), key='wuzhen_publish_home',
                      on_click=return_home, type='primary', width=220)
    st.stop()


if 'next_workspace' in st.session_state:
    st.session_state['workspace'] = st.session_state.pop('next_workspace')
st.session_state['workspace'] = st.session_state.get('workspace', 'text')
workspace = render_navigation(cn)
if 'result' in st.session_state:
    retain_legacy_plans(st.session_state['result'])
selected_platform = st.session_state.get('platform', DEFAULT_PLATFORM)
saved_plan = st.session_state.get('result', {}).get('text_plan', {})
demo_draft = demo_mode and saved_plan.get('attraction') == wuzhen_demo.WUZHEN
if saved_plan and saved_plan.get('platform', DEFAULT_PLATFORM) != selected_platform:
    st.warning(label(
        'Platform changed. Your saved draft is still for ' + platform_label(saved_plan.get('platform', DEFAULT_PLATFORM), lang) + '. Return to Caption and generate again to update it; your edits are kept.',
        '发布平台已改变，当前草稿仍属于' + platform_label(saved_plan.get('platform', DEFAULT_PLATFORM), lang) + '。请回文案页重新生成；手动修改会保留。'))
if workspace == 'text':
    with st.container(key='ref_caption_layout'):
        input_column, result_column = st.columns([1.85, 1], gap='large')
        with input_column:
            with st.container(border=True, key='brief_card'):
                brief = render_input_fields(lang, start_blank=demo_mode)
                if st.session_state.get('pending_offline_brief') != brief:
                    st.session_state.pop('pending_offline_brief', None)
                previous = st.session_state.get('result', {})
                if previous.get('text_plan') and brief != {'platform': DEFAULT_PLATFORM, **{k: v for k, v in previous['text_plan'].items() if k != 'language'}}:
                    st.info(label('Inputs changed. Generate again to update the saved draft.', '输入已改变，当前结果仍保留旧文案；点击生成更新。'))
                with st.container(key='caption_actions'):
                    if st.button(t['generate'], key='generate_caption', type='primary', width='stretch', disabled=brief is None):
                        if has_draft_edits(previous):
                            st.session_state['pending_offline_brief'] = brief
                        else:
                            try:
                                create_offline_preview(brief, wuzhen_demo=demo_mode)
                                st.rerun()
                            except Exception as exc:
                                st.error(safe_error(exc, lang))
                if st.session_state.get('pending_offline_brief'):
                    st.warning(label('You edited the preview. Replace those edits with new drafts?', '预览中有手动修改，重新生成会替换这些修改。'))
                    keep, replace = st.columns(2)
                    if keep.button(label('Keep edits', '保留修改'), key='keep_offline_edits'):
                        st.session_state.pop('pending_offline_brief', None)
                        st.rerun()
                    if replace.button(label('Replace and generate', '替换并生成'), key='replace_offline_edits'):
                        try:
                            create_offline_preview(st.session_state['pending_offline_brief'], wuzhen_demo=demo_mode)
                            st.rerun()
                        except Exception as exc:
                            st.error(safe_error(exc, lang))
        with result_column:
            with st.container(border=True, key='copy_results_card'):
                result = st.session_state.get('result', {})
                if demo_draft and result.get('variants'):
                    wuzhen_demo.render_caption_result(result, field, label, lang, go_to)
                else:
                    render_results(workspace, field, label, t, lang)
                    if result.get('variants'):
                        st.button(label('Next: Image', '下一步：配图'), key='caption_to_image',
                                  on_click=go_to, args=('image',), width='stretch')

if workspace == 'image':
    with st.container(key='ref_image_layout'):
        if demo_draft:
            image_ready = wuzhen_demo.render_image_workspace(st.session_state['result'], label, lang)
        else:
            from image_workspace import render_image_workspace
            render_image_workspace(field, label, lang, go_to=go_to)
            image_ready = st.session_state.get('result', {}).get('image') is not None

if workspace == 'preview':
    preview_result = st.session_state.get('result', {})
    preview_variants = preview_result.get('variants', [])
    with st.container(key='ref_preview_header'):
        intro, variant_col = st.columns([1.85, 1], gap='large', vertical_alignment='bottom')
        with intro:
            st.markdown('### ' + label('Final preview', '整体预览'))
            st.caption(label('Review your post before sharing.', '发布前请核对图文内容。'))
            if preview_variants:
                st.caption(label('Draft platform: ', '草稿平台：') + platform_label(saved_plan.get('platform', DEFAULT_PLATFORM), lang) + label(' · Draft language: Chinese', ' · 草稿语言：中文'))
        with variant_col:
            if preview_variants and not demo_draft:
                field(st.selectbox, 'caption_variant', 0, label=label('Preferred variation', '首选文案版本'),
                      options=list(range(len(preview_variants))),
                      format_func=lambda i: label(f'Caption {i + 1}', f'文案 {i + 1}'))
    with st.container(key='ref_preview_layout'):
        preview_col, publish_col = st.columns([1.85, 1], gap='large')
        with preview_col:
            from mobile_preview import render_mobile_preview
            mobile_preview_slot = st.container()
            with st.expander(label('Edit post and download individual files', '编辑图文及单独下载文件'), expanded=False):
                if demo_draft:
                    wuzhen_demo.render_post(preview_result, label, lang)
                else:
                    render_results(workspace, field, label, t, lang)
            with mobile_preview_slot:
                render_mobile_preview(st.session_state.get('result', {}), label, lang, demo=demo_draft)
            preview_result = st.session_state.get('result', {})
            custom = preview_result.get('text_plan', {}).get('custom_answers', {})
            if custom:
                with st.expander(label('Custom editing preferences', '自定义编辑偏好')):
                    for key, en, zh in [('audience', 'Audience', '目标人群'), ('tone', 'Tone', '文本风格'),
                                        ('purpose', 'Purpose', '推文目的'), ('category', 'Category detail', '景区类型说明')]:
                        if custom.get(key):
                            st.text(label(en, zh) + ': ' + custom[key])
                    st.caption(label('Offline templates use the selected base tone and purpose. Refine the text before publishing.',
                                     '离线模板按基础风格和目的生成，请在发布前进一步编辑。'))
            if demo_draft and preview_result.get('variants'):
                index, title, caption, hashtags = wuzhen_demo._current_draft(preview_result)
                with st.expander(label('Edit final demo caption', '编辑最终演示文案')):
                    field(st.text_input, f'draft_{index}_title', title, label=label('Title', '标题'))
                    field(st.text_area, f'draft_{index}_caption', caption, label=label('Caption', '正文'))
                    field(st.text_area, f'draft_{index}_hashtags', hashtags, label=label('Hashtags', '话题标签'))
        with publish_col:
            with st.container(key='publish_panel'):
                if preview_variants:
                    render_publishing(st.session_state.get('result', {}), label, lang, demo=demo_draft)
                    if demo_draft:
                        with st.expander(label('Demo only', '仅供演示')):
                            st.caption(label('This is a simulation, not a real publication.', '此操作仅模拟发布，不会实际发布。'))
                            st.button(label('Simulate publishing', '模拟发布'), key='wuzhen_publish',
                                      disabled=preview_result.get('image') is None,
                                      on_click=complete_demo_publish, args=(saved_plan['platform'],), width='stretch')
                else:
                    st.caption(label('Generate a caption to unlock publishing.', '生成文案后即可使用发布选项。'))

result = st.session_state.get('result', {})
has_copy = bool(result.get('variants'))
if workspace == 'preview' or (workspace == 'image' and (demo_draft or not saved_plan)):
    with st.container(key='workflow_actions'):
        back_col, next_col = st.columns(2)
        with back_col:
            st.button(label('Back', '上一步'), key='workflow_back', on_click=go_to, args=('text' if workspace == 'image' else 'image',), width='stretch')
        with next_col:
            if workspace == 'image':
                next_label = (
                    label('Next: Preview', '下一步：预览') if demo_draft or image_ready
                    else label('Continue without image', '暂不配图，下一步：预览')
                )
                st.button(next_label, key='workflow_next',
                          disabled=not has_copy or (demo_draft and not image_ready),
                          on_click=go_to, args=('preview',), type='primary', width='stretch')

# PAELEAP_REFERENCE_LAYOUT_V1
