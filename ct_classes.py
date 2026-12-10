"""CT 테스트 파일에 적힌 클래스 표를 뽑는다(파일 형식을 조사할 때 쓴다. 형식은 FORMAT.md).

사용: python ct_classes.py "<테스트 파일>" [<시작 번호>]

클래스 이름은 파일에 처음 나올 때 한 번만 적히고, 적힌 순서대로 1000번부터 번호가 붙는다.
그 뒤로는 번호(ff + 2바이트)로만 나온다. 이 도구는 이름이 적힌 곳을 찾아 번호를 매기고,
번호마다 객체·enum·배열로 몇 번 나오는지, enum 이면 어떤 순서 번호가 몇 번 나오는지 센다.

화면에는 도구(CT, java)의 클래스 이름만 그대로 찍고 나머지는 가린다.
전체 표는 실행한 폴더의 ct_classes.csv 에 쓴다(밖으로 보내지 않는다).
"""
import collections
import csv
import os
import re
import sys
import traceback
import warnings

from ct_tests import is_ct
from probe import class_name, mask

CSV_NAME = 'ct_classes.csv'
LOG_NAME = 'ct_classes_error.txt'
SCREEN_LINES, SCREEN_COLS = 40, 118
PAGE = SCREEN_LINES - 6
FIRST_ID = 1000                                   # FST 의 FIRST_USER_CLZ_ID
KINDS = ((0x00, '객체'), (0xfa, 'enum'), (0xfb, '배열'))   # 클래스 바로 앞에 오는 표시 바이트
# shortcut: 이름이 127자를 넘거나 ASCII 가 아니거나 점이 없는 클래스는 찾지 못하고, 그러면 뒤 번호가 밀린다.
# 화면의 '표 밖의 번호를 가리키는 곳'이 0이 아니면 이 경우이므로 그때 문자열 전체를 읽도록 고친다.
CLASS = re.compile(rb'\[*[A-Za-z_$][\w$]*(\.[\w$]+)+;?|\[+[BCDFIJSZ]')


def definitions(d):
    """클래스 이름이 적힌 곳들: (이름, 앞 바이트, 이름 다음 위치). 순서가 곧 번호(1000부터)다."""
    res, i = [], 1
    while i < len(d) - 2:
        # 00(일반 문자열) 또는 01(ASCII) 뒤에 길이 1바이트와 이름
        name = d[i + 2:i + 2 + d[i + 1]]
        if d[i] in (0, 1) and d[i + 1] < 128 and len(name) == d[i + 1] and CLASS.fullmatch(name):
            res.append((name.decode('ascii'), d[i - 1], i + 2 + len(name)))
            i += 2 + len(name)
        else:
            i += 1
    return res


def uses(d, defs, extra=50):
    """(번호마다 {앞 바이트: 횟수}, 번호마다 {enum 순서 번호: 횟수}, 표 밖의 번호를 가리키는 곳의 수)"""
    kinds, ordinals = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for n, (_, before, end) in enumerate(defs):
        kinds[n][before] += 1
        if before == 0xfa and end < len(d):
            ordinals[n][d[end]] += 1
    outside = 0
    for n in range(len(defs) + extra):
        ref = b'\xff' + (FIRST_ID + n).to_bytes(2, 'little')
        i = d.find(ref, 1)
        while i >= 0:
            if n >= len(defs):
                outside += d[i - 1] in dict(KINDS)
            else:
                kinds[n][d[i - 1]] += 1
                if d[i - 1] == 0xfa and i + 3 < len(d):
                    ordinals[n][d[i + 3]] += 1
            i = d.find(ref, i + 1)
    return kinds, ordinals, outside


def run(path, start=None):
    """화면에 찍을 줄들을 돌려준다. 전체 표는 실행한 폴더의 ct_classes.csv 에 쓴다."""
    try:
        with open(path, 'rb') as f:
            d = f.read()
        if not is_ct(d):
            return ['CT 테스트 파일이 아니다(첫머리가 다르다). 할 일: 경로를 확인한다.']
        defs = definitions(d)
        kinds, ordinals, outside = uses(d, defs)
        rows = []
        for n, (name, _, _) in enumerate(defs):
            known = [kinds[n][b] for b, _ in KINDS]
            rows.append([FIRST_ID + n, name] + known + [sum(kinds[n].values()) - sum(known), ', '.join(
                '%d번 %d' % kv for kv in sorted(ordinals[n].items()))])
        with open(CSV_NAME, 'w', newline='', encoding='utf-8-sig') as f:
            csv.writer(f).writerows([['번호', '이름'] + [k for _, k in KINDS] + ['그 밖', 'enum 순서 번호별 횟수']] + rows)
        shown = [class_name(r[1]) for r in rows]          # (도구의 클래스인가, 읽기 좋은 이름). 배열 이름도 푼다.
        safe = [name for ok, name in shown if ok]
        common = os.path.commonprefix(safe).rpartition('.')[0] if len(safe) > 1 else ''
        first = max(int(start or FIRST_ID) - FIRST_ID, 0)
        lines = ['파일 %d바이트, 클래스 %d개(%d번부터 적힌 순서대로). 이름은 처음 한 번만 적히고 그 뒤로는 번호로 나온다.' % (
                     len(d), len(rows), FIRST_ID),
                 "이름의 '~' = %s" % (common or '(없음)'),
                 '번호   객체   enum   배열  그 밖  이름 [enum 이면 순서 번호별 횟수]']
        for r, (ok, name) in list(zip(rows, shown))[first:first + PAGE]:
            name = name if ok else mask(name)
            if common and name.startswith(common + '.'):
                name = '~' + name[len(common):]
            lines.append('%4d %6d %6d %6d %6d  %s%s' % (r[0], r[2], r[3], r[4], r[5], name, ' [%s]' % r[6] if r[6] else ''))
        if first + PAGE < len(rows):
            lines.append('... %d개 더 있다. 이어 보려면 명령 끝에 시작 번호 %d 을 붙여 다시 실행' % (
                len(rows) - first - PAGE, FIRST_ID + first + PAGE))
        return lines + ['표 밖의 번호를 가리키는 곳: %d곳 (0이 아니면 찾지 못한 클래스가 있어 번호가 밀렸을 수 있다)' % outside,
                        '전체 표(이 PC에서만 볼 것): 실행한 폴더의 %s' % CSV_NAME]
    except Exception as e:
        with open(LOG_NAME, 'w', encoding='utf-8') as f:
            f.write(traceback.format_exc())
        return ['오류: 종류=%s. 할 일: 경로와 시작 번호가 맞는지, 표 파일이 엑셀에 열려 있지 않은지 확인하고 다시 실행' % type(e).__name__,
                '자세한 내용(이 PC에서만 볼 것): 실행한 폴더의 %s' % LOG_NAME]


def main():
    warnings.simplefilter('ignore')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    if len(sys.argv) not in (2, 3):
        print('사용: python ct_classes.py "<테스트 파일>" [<시작 번호>]')
        return
    lines = [ln[:SCREEN_COLS] for ln in run(*sys.argv[1:])]
    os.system('cls' if os.name == 'nt' else 'clear')  # 고정된 명령만 넘긴다(입력값 없음)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
