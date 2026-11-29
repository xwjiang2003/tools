# -*- coding: utf-8 -*-
"""SEO 元数据长度收敛：title / meta description 按「显示宽度」裁剪。

为什么需要
----------
Ahrefs Site Audit（2026-11-28）报 651 个 meta description 过长、562 个 title 过长。
逐页统计（1629 个 index.html）后定位到根因：不是散落的个别页面，而是两类模板化长文页——

  - 博客文章   67 篇 × 10 语言 = 670 页，description 是一整段摘要（200~760 字符），
               title 带「| DevTools 博客」后缀后普遍 100+ 字符
  - Go 课程    英文 44 课的标题本身就是长句

工具页（content*.py 里手写的短文案）绝大多数本身合规，基本不受影响。

为什么用「显示宽度」而不是字符数
--------------------------------
搜索结果的可展示宽度是像素预算（Google 标题约 580px、描述约 920px），
一个汉字占的宽度约等于两个拉丁字母。只按字符数裁剪会让中文页留下远超预算的长标题。
这里把「东亚全角字符记 2 单位、其余记 1 单位」，60 / 155 单位大致对应上述像素预算。

裁剪策略（优先级从高到低）
--------------------------
1. 标题先尝试去掉「| DevTools xxx」站点后缀——品牌名搜索引擎通常自行补，不值得占预算；
2. 丢掉尾部括号补充说明（`（…）` / `(…)`），标题主体往往已经完整；
3. 在标点处断句（句号/问号/叹号 > 冒号/破折号 > 逗号/顿号），取预算内最长的片段；
4. 都没有才硬切，硬切落在词边界（拉丁空格）或字符边界（中日韩），并补省略号。

任何非自然收尾（断句、硬切）都补「…」，避免读者把半句话当成完整句；
句末标点收尾或丢掉括号这两种自然收尾不补，保持干净。
只改 <title> / meta description 这类元数据，页面正文一字不动。
"""

import re
import unicodedata

TITLE_MAX = 60      # ≈ 580px，搜索结果标题展示上限
DESC_MAX = 155      # ≈ 920px，搜索结果描述展示上限

# 站点后缀：`xxx | DevTools`、`xxx | DevTools 博客`、`xxx ｜ DevTools Blog`
# 只认结尾处的站名，正文里出现的 DevTools 不受影响。
_SITE_SUFFIX = re.compile(r'\s*[|｜]\s*DevTools(?:\s+\S+)?\s*$')

_STRONG = '。！？!?'          # 句末：断在这里语义完整
_WEAK = '；;：:，,、—–·'      # 句中：断在这里是半句话，需补省略号
_OPEN_BRACKET = '（(【[「『'   # 尾部补充说明的起点：断在它前面
_CLOSE_BRACKET = '）)】]」』'
_SENTENCE_END = re.compile(r'[。！？!?]\s*|\.(?=\s)')
_TRAILING_JUNK = ' \t\u3000，,、；;：:。.！!？?—–-·|｜'
# 补省略号前要剪掉的悬空连接词（「…与 A5」「…in Your」这种半截词组）
_CONNECTORS = ('以及', '和', '与', '及', '或', '、',
               'and', 'or', 'with', 'of', 'to', 'in', 'for', 'on', 'at', 'by', 'from',
               'as', 'into', 'over', 'than', 'the', 'a', 'an', 'this', 'that',
               'these', 'those', 'its', 'their', 'our', 'your', 'his', 'her')


def disp_width(s):
    """字符串的显示宽度：东亚全角（W/F）字符记 2，其余记 1。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1 for ch in s or '')


def _is_wide(ch):
    return bool(ch) and unicodedata.east_asian_width(ch) in ('W', 'F')


def _trailing_bracket(s, pos):
    """pos 起的括号内容是否一直延续到字符串结尾（纯尾部补充说明）。"""
    tail = s[pos:].strip()
    return bool(tail) and tail[0] in _OPEN_BRACKET and tail[-1] in _CLOSE_BRACKET


def _candidates(s):
    """产出 (下标, 类型) 候选断点。

    类型决定是否补省略号：
      'strong'  句末标点之后 → 自然收尾，不补
      'bracket' 尾部括号补充说明之前 → 丢掉不影响主句，不补
      'weak'    句中/半句 → 补省略号
    """
    out = []
    for i, ch in enumerate(s):
        if ch in _STRONG:
            out.append((i + 1, 'strong'))
        elif ch in _OPEN_BRACKET:
            out.append((i, 'bracket' if _trailing_bracket(s, i) else 'weak'))
        elif ch in _WEAK:
            out.append((i + 1, 'weak'))
    # 「 - 」这类带空格的连字符也当句中断点
    for m in re.finditer(r'\s[-–—]\s', s):
        out.append((m.start(), 'weak'))
    return sorted(set(out))


def _hard_cut(s, budget):
    """逐字符累加到 budget，优先退到词边界；不足半小时返回更短的结果。"""
    out, w = [], 0
    for ch in s:
        cw = 2 if _is_wide(ch) else 1
        if w + cw > budget:
            break
        out.append(ch)
        w += cw
    cut = ''.join(out)
    if ' ' in cut and not _is_wide(cut[-1:]):
        sp = cut.rfind(' ')
        if sp >= 12:                      # 只在空格足够靠后时退词边界，避免丢掉整句
            cut = cut[:sp]
    return cut.rstrip(_TRAILING_JUNK)


def _truncate(s, budget, accept_min=None):
    """在 budget 宽度内取最可读的前缀，返回 (文本, 是否需要省略号)。

    accept_min：候选片段的可接受长度下限。默认按断点类型给相对阈值
    （自然收尾 40%、半句断点 65%）；描述类调用方传绝对下限，短句也算合格。
    """
    if disp_width(s) <= budget:
        return s, False

    best, best_kind = '', 'hard'
    for pos, kind in _candidates(s):
        seg = s[:pos].strip()
        if seg and disp_width(seg) <= budget and disp_width(seg) > disp_width(best):
            best, best_kind = seg, kind

    if accept_min is None:
        accept_min = budget * (0.4 if best_kind in ('strong', 'bracket') else 0.65)
    if best and disp_width(best) >= accept_min:
        text = best.rstrip(_TRAILING_JUNK) if best_kind != 'strong' else best
        return text, best_kind == 'weak'

    cut = _hard_cut(s, budget - 1)        # 预留 1 单位给省略号
    return (cut, True) if cut else (s[:budget], True)


def _strip_connector(text):
    """反复剪掉末尾悬空的功能词/连接词，如「…与」「…in your」「…and 40+」。"""
    text = re.sub(r'\s\S*\+\s*$', '', text)      # 丢掉「40+」这类被劈开的数字短语
    while True:
        low = text.lower()
        hit = next((c for c in _CONNECTORS
                    if low.endswith(c) and (low == c or not low[-len(c) - 1].isalnum())), None)
        if not hit:
            return text
        head = text[:-len(hit)].rstrip(_TRAILING_JUNK)
        if not head:
            return text
        text = head


def _fit(text, budget, need_ellipsis):
    """保证加上省略号后不超过 budget。"""
    if not need_ellipsis:
        return text
    text = _strip_connector(text)
    if disp_width(text) + 1 > budget:
        text = text[:-1].rstrip(_TRAILING_JUNK)
    return text + '…'


def clamp_title(title):
    """标题收敛到 TITLE_MAX 显示单位。"""
    title = re.sub(r'\s+', ' ', (title or '')).strip()
    if not title or disp_width(title) <= TITLE_MAX:
        return title

    m = _SITE_SUFFIX.search(title)
    if m:
        core = title[:m.start()].strip()
        suffix = title[m.start():].strip()
        room = TITLE_MAX - disp_width(suffix)
        if disp_width(core) <= room:                      # 后缀还放得下，保留品牌
            return core + suffix
        if disp_width(core) <= TITLE_MAX:                 # 去掉后缀刚好合规
            return core
        text, ell = _truncate(core, TITLE_MAX)
        return _fit(text, TITLE_MAX, ell)

    text, ell = _truncate(title, TITLE_MAX)
    return _fit(text, TITLE_MAX, ell)


def clamp_description(desc, max_width=DESC_MAX):
    """描述收敛到 max_width 显示单位，优先保留完整句子。"""
    desc = re.sub(r'\s+', ' ', (desc or '')).strip()
    if not desc or disp_width(desc) <= max_width:
        return desc

    # 句子级收尾：预算内最后一个句末标点，保留完整句子
    best = ''
    for m in _SENTENCE_END.finditer(desc):
        seg = desc[:m.end()].strip()
        if disp_width(seg) <= max_width and disp_width(seg) > disp_width(best):
            best = seg
    if best and disp_width(best) >= min(60, max_width * 0.5):
        return best

    text, ell = _truncate(desc, max_width, accept_min=60)
    return _fit(text, max_width, ell)
