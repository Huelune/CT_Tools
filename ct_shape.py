"""CT 테스트 파일에서 한 클래스의 객체들이 어떤 모양으로 적혀 있는지 보여 준다(형식 조사용. FORMAT.md).

사용: python ct_shape.py "<테스트 파일>" [<클래스 번호> [<모양 번호>]]

클래스 번호(ct_classes.py 의 번호)를 주지 않으면 객체로 가장 많이 나오는 클래스를 고른다.
그 클래스의 객체가 시작하는 곳부터 같은 클래스의 다음 객체 앞까지를 기록 하나로 보고,
모양이 같은 기록끼리 묶어 개수와 함께 찍는다. 모양 번호를 주면 그 모양 하나를 끝까지 찍는다(0 은 머리).

표기: S 문자열, S0 빈 문자열, B 문자열 버퍼(값), T(n) 그 밖의 글자 n바이트, {이름 객체의 시작,
      [이름 배열의 시작, List(n)·Map(n) 원소 n개인 목록·맵, 이름:n enum 의 순서 번호,
      @S·@B·@List·@{이름 앞에 나온 것을 가리킴, @fd 앞에 나온 fd 객체를 가리킴, 나머지는 바이트(16진수).

화면에는 글자를 찍지 않는다. 문자열이 그대로 든 전체 내용은 실행한 폴더의 ct_shape_full.txt 에 쓴다.
"""
import collections
import os
import re
import sys
import textwrap
import traceback
import warnings

from ct_classes import FIRST_ID, definitions
from fst import fint, is_ct, string_at
from probe import RUNS, class_name

FULL_NAME = 'ct_shape_full.txt'
SCREEN_LINES, SCREEN_COLS = 40, 118
HEAD_LINES, SHAPE_LINES = 6, 4       # 머리와 모양 하나에 쓰는 줄 수의 한도
OPEN = {0x00: '{', 0xfb: '['}
# FST 에 미리 등록된 표준 클래스의 번호(FORMAT.md). 객체 표시 00 뒤에 이 번호가 오면 그 클래스로 읽는다.
# shortcut: 값이 우연히 00 0f, 00 10 인 바이트도 이렇게 읽힌다. 모양이 이상하면 이 표기를 의심한다.
COLLECTIONS = {15: 'Map', 16: 'List'}    # HashMap, ArrayList: 원소 수 + 원소들
BUFFERS = (31, 32)                       # StringBuffer, StringBuilder: 문자열과 같은 모양


def tokens(d, defs):
    """(토큰들, 가리키는 곳을 못 찾은 f9 의 수). 토큰은 (위치, 화면용 글, 전체용 글, 객체면 클래스 순서)."""
    labels = []
    for n, (name, _, _) in enumerate(defs):
        ok, shown = class_name(name)
        labels.append(re.split(r'[.$]', shown)[-1] if ok else 'C%d' % (FIRST_ID + n))
    def_at = {end - len(name) - 3: (n, end) for n, (name, _, end) in enumerate(defs)}
    toks, seen, lost, i = [], {}, 0, 0
    while i < len(d):
        b, end, cls, full, ref = d[i], i + 1, None, None, None
        if b in OPEN or b == 0xfa:
            n = int.from_bytes(d[i + 2:i + 4], 'little') - FIRST_ID
            if i in def_at:
                ref = def_at[i]
            elif d[i + 1:i + 2] == b'\xff' and len(d) >= i + 4 and 0 <= n < len(defs):
                ref = (n, i + 4)
        r = string_at(d, i + 1) if b == 0xfc else None
        buf = b == 0 and not ref and d[i + 1:i + 2] and d[i + 1] in BUFFERS
        r2 = string_at(d, i + 2) if buf else None
        m = RUNS[0][1].match(d, i)
        if ref and b == 0xfa and ref[1] < len(d):
            value, end = fint(d, ref[1])
            text = '%s:%d' % (labels[ref[0]], value)
        elif ref and b in OPEN:
            end, text = ref[1], OPEN[b] + labels[ref[0]]
            cls = ref[0] if b == 0 else None
            seen[i] = text
        elif r:
            end, text, full = r[1], 'S', 'S"%s"' % r[0]
            seen[i] = text
        elif b == 0xfc and d[i + 1:i + 2] == b'\x00':
            end, text = i + 2, 'S0'
            seen[i] = text
        elif r2 or (buf and d[i + 2:i + 3] == b'\x00'):
            end, text, full = (r2[1], 'B', 'B"%s"' % r2[0]) if r2 else (i + 3, 'B', 'B""')
            seen[i] = text
        elif b == 0 and i + 2 < len(d) and d[i + 1] in COLLECTIONS and 0 <= fint(d, i + 2)[0] < len(d):
            size, end = fint(d, i + 2)
            text, seen[i] = '%s(%d)' % (COLLECTIONS[d[i + 1]], size), COLLECTIONS[d[i + 1]]
        elif b == 0xf9 and i + 1 < len(d) and (
                fint(d, i + 1)[0] in seen or 0 <= fint(d, i + 1)[0] < i and d[fint(d, i + 1)[0]] == 0xfd):
            target, end = fint(d, i + 1)
            text = '@' + seen.get(target, 'fd')
        elif m:
            end, text, full = m.end(), 'T(%d)' % (m.end() - i), 'T"%s"' % m.group().decode('utf-8', 'ignore')
        else:
            text = '%02x' % b
            lost += b == 0xf9
        toks.append((i, text, full or text, cls))
        i = end
    return toks, lost


def wrap(text, first, limit):
    """글을 화면 폭에 맞춰 여러 줄로. limit 줄을 넘으면 끝을 자른다."""
    lines = textwrap.wrap(text, SCREEN_COLS - 6, initial_indent=first, subsequent_indent='      ') or [first]
    return lines[:limit - 1] + [lines[limit - 1] + ' ...'] if len(lines) > limit else lines


def run(path, number=None, shape=None):
    """화면에 찍을 줄들을 돌려준다."""
    out, full = [], []
    try:
        with open(path, 'rb') as f:
            d = f.read()
        if not is_ct(d):
            return ['CT 테스트 파일이 아니다(첫머리가 다르다). 할 일: 경로를 확인한다.']
        defs = definitions(d)
        toks, lost = tokens(d, defs)
        objects = collections.Counter(t[3] for t in toks if t[3] is not None)
        cls = int(number) - FIRST_ID if number else max(objects or [None], key=lambda c: (objects[c], -(c or 0)))
        if not objects[cls]:
            return ['그 번호의 클래스는 객체로 나오지 않는다. 할 일: ct_classes.py 로 번호를 확인한다.']
        name = next(t[1] for t in toks if t[3] == cls)[1:]
        count = lambda mark: sum(t[1].startswith(mark) and ':' not in t[1] for t in toks)
        out += ['파일 %d바이트. 문자열 %d, 버퍼 %d, 객체 %d, 목록·맵 %d, 배열 %d, enum %d, 참조 %d (못 찾은 f9 %d곳)' % (
                    len(d), sum(t[1] in ('S', 'S0') for t in toks), count('B'), count('{'),
                    count('List(') + count('Map('), count('['), sum(':' in t[1] for t in toks), count('@'), lost),
                '표기: S 문자열, B 버퍼, T(n) 그 밖의 글자, {이름 객체, List(n)·Map(n) 원소 n개, 이름:n enum, @.. 참조']
        starts = [k for k, t in enumerate(toks) if t[3] == cls]
        records = [toks[a:b] for a, b in zip(starts, starts[1:] + [len(toks)])]
        head = toks[:starts[0]]
        one = None if shape is None else int(shape)
        if not one:
            out += wrap(' '.join(t[1] for t in head), '머리(첫 %s 앞 %d바이트): ' % (name, toks[starts[0]][0]),
                        HEAD_LINES if one is None else SCREEN_LINES - 6)
        size = lambda rec, k: (records[k + 1][0][0] if k + 1 < len(records) else len(d)) - rec[0][0]
        shapes = collections.OrderedDict()
        for k, rec in enumerate(records):
            shapes.setdefault(' '.join(t[1] for t in rec), []).append(size(rec, k))
        out.append('%s 객체 %d개, 모양 %d가지 (#모양 번호 x개수 바이트 수). 마지막 기록에는 파일 끝까지가 들어간다.' % (
            name, len(records), len(shapes)))
        left = len(shapes)
        for k, (text, sizes) in enumerate(sorted(shapes.items(), key=lambda kv: -len(kv[1])), 1):
            if one is not None and k != one:
                continue
            lines = wrap(text, '#%d x%d %s: ' % (k, len(sizes), '%d' % sizes[0] if len(set(sizes)) == 1 else
                                                 '%d~%d' % (min(sizes), max(sizes))),
                         SHAPE_LINES if one is None else SCREEN_LINES - 6)
            if len(out) + len(lines) > SCREEN_LINES - 2:
                break
            out += lines
            left -= 1
        if one is None and left:
            out.append('... 모양 %d가지 생략. 모양 하나를 끝까지 보려면 명령 끝에 클래스 번호 %d 과 모양 번호를 붙인다' % (
                left, FIRST_ID + cls))
        elif one and not 0 < one <= len(shapes):
            out.append('그 번호의 모양은 없다. 할 일: 모양 번호 없이 돌려 번호를 확인한다.')
        full += ['머리: ' + ' '.join(t[2] for t in head)] + [
            '@%d %s' % (rec[0][0], ' '.join(t[2] for t in rec)) for rec in records]
    except Exception as e:
        out = ['오류: 종류=%s. 할 일: 경로, 클래스 번호, 모양 번호가 맞는지 확인하고 다시 실행' % type(e).__name__]
        full.append(traceback.format_exc())
    with open(FULL_NAME, 'w', encoding='utf-8') as f:
        f.write('\n'.join(full))
    return out + ['가리지 않은 전체 내용(이 PC에서만 볼 것): 실행한 폴더의 %s' % FULL_NAME]


def main():
    warnings.simplefilter('ignore')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    if len(sys.argv) not in (2, 3, 4):
        print('사용: python ct_shape.py "<테스트 파일>" [<클래스 번호> [<모양 번호>]]')
        return
    lines = [ln[:SCREEN_COLS] for ln in run(*sys.argv[1:])]
    os.system('cls' if os.name == 'nt' else 'clear')  # 고정된 명령만 넘긴다(입력값 없음)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
