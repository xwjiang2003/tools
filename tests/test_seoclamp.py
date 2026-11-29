# -*- coding: utf-8 -*-
"""SEO 元数据长度收敛（src/seoclamp.py）的单元测试。

覆盖：显示宽度计算、标题去站点后缀 / 丢尾部括号 / 断句 / 硬切、
描述优先句末收尾、悬空连接词清理、以及"任何输入都不超过预算"的不变量。
直接跑：python tests/test_seoclamp.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import seoclamp as S  # noqa: E402

PASS = 0
FAIL = 0


def ok(cond, msg):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f'  ❌ {msg}')


def eq(a, b, msg):
    ok(a == b, f'{msg} (expected {b!r}, got {a!r})')


# ---------------- 显示宽度 ----------------
eq(S.disp_width('abc'), 3, '拉丁字符宽度 1')
eq(S.disp_width('中文'), 4, '汉字宽度 2')
eq(S.disp_width('a中'), 3, '混排宽度')
eq(S.disp_width(''), 0, '空串宽度 0')

# ---------------- 标题：合规不动 ----------------
eq(S.clamp_title('Base Converter | DevTools'),
   'Base Converter | DevTools', '短标题原样保留')
eq(S.clamp_title('  多余   空白  '), '多余 空白', '折叠空白')

# ---------------- 标题：只超一点点 → 去站点后缀 ----------------
short = 'Base Converter — Binary/Octal/Decimal (2-36) Converter'
ok(S.disp_width(short) <= S.TITLE_MAX, '样例标题本身在预算内')
ok(S.disp_width(short + ' | DevTools') > S.TITLE_MAX, '带站点后缀后超预算')
eq(S.clamp_title(short + ' | DevTools'), short, '超长时去掉站点后缀而不是截断正文')

# ---------------- 标题：尾部括号补充说明可丢 ----------------
t = '任意进制转换器 - 2~36 进制互转（二进制/八进制/十进制/十六进制） | DevTools'
out = S.clamp_title(t)
ok(S.disp_width(out) <= S.TITLE_MAX, f'括号标题收敛到预算内: {out!r}')
ok('进制转换器' in out, '保留标题主干')
ok(not out.endswith('…'), '丢掉尾部括号属自然收尾，不补省略号')

# ---------------- 标题：句末标点收尾不补省略号 ----------------
t2 = 'Agent Skills 正在变成新标准：一份能被任意代理加载的技能包，附带完整的审计脚本与版本对齐清单'
out2 = S.clamp_title(t2)
ok(S.disp_width(out2) <= S.TITLE_MAX, f'长标题收敛: {out2!r}')
ok(not (out2.endswith('，') or out2.endswith('、')), '不以悬空标点结尾')

# ---------------- 标题：硬切必带省略号，且不切半个英文单词 ----------------
t3 = ('Two unauthenticated RCEs in nginx HTTP/2 remote code execution flaws '
      'affecting every release from 1.9.5 to 1.31.8')
out3 = S.clamp_title(t3)
ok(S.disp_width(out3) <= S.TITLE_MAX, f'英文长标题收敛: {out3!r}')
ok(out3.endswith('…'), '硬切补省略号')
ok(not out3[:-1].endswith(' '), '省略号前无空格')
ok(' ' in out3, '英文硬切仍保持可读的词边界')

# ---------------- 标题：不以连接词/数字短语结尾 ----------------
t4 = 'Developer Tools Online - JSON, Regex, Timestamp and 40+ Free Utilities | DevTools'
out4 = S.clamp_title(t4)
ok(S.disp_width(out4) <= S.TITLE_MAX, f'列表标题收敛: {out4!r}')
ok(not out4.rstrip('…').lower().endswith('and'), '不留下悬空 and')

# ---------------- 描述：预算内不动 ----------------
d0 = 'Free online base converter for binary, octal, decimal and hex.'
eq(S.clamp_description(d0), d0, '短描述原样保留')

# ---------------- 描述：优先保留完整句子 ----------------
d1 = ('First sentence stays whole and is informative enough for a snippet. '
      'Second sentence is much longer and would be cut off by the pixel budget '
      'in search results anyway, so we drop it entirely.')
out5 = S.clamp_description(d1)
ok(S.disp_width(out5) <= S.DESC_MAX, '描述收敛到预算内')
eq(out5, 'First sentence stays whole and is informative enough for a snippet.',
   '句末标点处收尾，不补省略号')

# ---------------- 描述：中文长段落硬切带省略号 ----------------
d2 = '这是一个很长的中文描述，' * 30
out6 = S.clamp_description(d2)
ok(S.disp_width(out6) <= S.DESC_MAX, f'中文长描述收敛: {S.disp_width(out6)}')
ok(out6.endswith('…'), '中文硬切补省略号')
ok(not out6[:-1].endswith(('，', '、')), '省略号前无悬空标点')

# ---------------- 不变量：随机长度扫描 ----------------
samples = [
    'x' * 400,
    '中' * 200,
    'a中b' * 120,
    'Word ' * 80,
    '标题：副标题，补充说明（括号内容） | DevTools',
    '',
    '   ',
]
for s in samples:
    for fn, limit in ((S.clamp_title, S.TITLE_MAX), (S.clamp_description, S.DESC_MAX)):
        r = fn(s)
        ok(S.disp_width(r) <= limit,
           f'{fn.__name__}({s[:20]!r}…) 超预算 {S.disp_width(r)} > {limit}')
        ok('\n' not in r, '结果不含换行')

print()
if FAIL:
    print(f'❌ {FAIL} 项失败 / {PASS} 项通过')
    sys.exit(1)
print(f'✅ 全部通过（{PASS} 项）')
