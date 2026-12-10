"""CT 테스트 파일에서 변수의 in/out 표시(InOutFlag)를 세고, 고른 변수의 표시를 끈 사본을 만든다.

표시 1바이트만 바꾼 파일을 CT가 받아들이는지 확인하는 데 쓴다(FORMAT.md "input 하나를 뺐을 때").

사용: python ct_flag.py "<테스트 파일>"                변수 수와 표시별 개수를 본다
      python ct_flag.py "<테스트 파일>" <번호> [...]   그 번호의 변수의 표시를 0번(꺼짐)으로 바꾼 사본을 쓴다

번호는 자식 변수가 파일에 적힌 순서(1부터)다. 번호와 이름의 대응은 실행한 폴더의 out_flag.txt 에 쓴다.
사본은 실행한 폴더의 out_flag 폴더에 같은 이름으로 쓴다. 원본은 바꾸지 않는다.
화면에는 개수만 찍는다.
"""
import collections
import os
import sys
import traceback
import warnings

from ct_classes import definitions
from ct_shape import tokens
from fst import fint, is_ct

LIST_NAME = 'out_flag.txt'
OUT_DIR = 'out_flag'
STATES = {0: '꺼짐', 1: 'input', 2: 'output'}   # InOutFlag 의 순서 번호


def children(d):
    """자식 변수들: (표시 값이 적힌 위치, 이름). DetailKind, FunctionType, InOutFlag 가 잇달아 나오는 곳이 자식이다."""
    toks = tokens(d, definitions(d))[0]
    strings = {t[0]: t[2][2:-1] for t in toks if t[1] == 'S'}
    res = []
    for k in range(2, len(toks) - 1):
        if (toks[k][1].startswith('InOutFlag:') and toks[k - 1][1].startswith('FunctionType:')
                and toks[k - 2][1].startswith('DetailKind:')):
            # 표시 뒤의 첫 문자열이 이름이다. 앞에 나온 문자열을 가리키는 참조일 수도 있다.
            name = next((strings.get(t[0] if t[1] == 'S' else fint(d, t[0] + 1)[0], '')
                         for t in toks[k + 1:k + 9] if t[1] in ('S', '@S')), '')
            res.append((toks[k + 1][0] - 1, name))
    return res


def run(path, *numbers):
    """화면에 찍을 줄들을 돌려준다."""
    try:
        with open(path, 'rb') as f:
            d = bytearray(f.read())
        if not is_ct(d):
            return ['CT 테스트 파일이 아니다(첫머리가 다르다). 할 일: 경로를 확인한다.']
        kids = children(bytes(d))
        state = lambda pos: STATES.get(d[pos], '알 수 없음')
        with open(LIST_NAME, 'w', encoding='utf-8') as f:
            f.write('\n'.join('%d\t%s\t%s' % (n, state(pos), name) for n, (pos, name) in enumerate(kids, 1)))
        count = collections.Counter(state(pos) for pos, _ in kids)
        lines = ['자식 변수 %d개: input %d, output %d, 꺼짐 %d, 알 수 없음 %d' % (
            len(kids), count['input'], count['output'], count['꺼짐'], count['알 수 없음'])]
        note = '번호와 이름(이 PC에서만 볼 것): 실행한 폴더의 %s' % LIST_NAME
        if not numbers:
            return lines + ['끄려면 명령 끝에 번호를 붙인다. 번호는 파일에 적힌 순서(1부터)다.', note]
        picked = sorted(set(int(n) for n in numbers))
        bad = [n for n in picked if not 0 < n <= len(kids) or state(kids[n - 1][0]) not in ('input', 'output')]
        if bad:
            return lines + ['번호 %d개가 범위 밖이거나 이미 꺼져 있다. 아무것도 하지 않았다. 할 일: %s 에서 번호를 확인한다.' % (
                len(bad), LIST_NAME), note]
        out_path = os.path.join(OUT_DIR, os.path.basename(path))
        if os.path.normcase(os.path.abspath(out_path)) == os.path.normcase(os.path.abspath(path)):
            return ['사본을 쓸 자리가 원본과 같다. 아무것도 하지 않았다. 할 일: 원본을 다른 폴더에 두고 다시 실행한다.']
        size, off = len(d), collections.Counter()
        for n in picked:
            off[state(kids[n - 1][0])] += 1
            d[kids[n - 1][0]] = 0
        assert len(d) == size
        os.makedirs(OUT_DIR, exist_ok=True)
        with open(out_path, 'wb') as f:
            f.write(d)
        return lines + ['끈 것: input %d개, output %d개. 바꾼 것은 %d바이트이고 길이는 같다.' % (
                            off['input'], off['output'], len(picked)),
                        '사본: 실행한 폴더의 %s 폴더에 같은 이름. 원본은 그대로다.' % OUT_DIR, note]
    except Exception as e:
        with open(LIST_NAME, 'w', encoding='utf-8') as f:
            f.write(traceback.format_exc())
        return ['오류: 종류=%s. 할 일: 경로가 맞는지, 번호가 숫자인지 확인하고 다시 실행' % type(e).__name__,
                '자세한 내용(이 PC에서만 볼 것): 실행한 폴더의 %s' % LIST_NAME]


def main():
    warnings.simplefilter('ignore')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    if len(sys.argv) < 2:
        print('사용: python ct_flag.py "<테스트 파일>" [<번호> ...]')
        return
    lines = run(*sys.argv[1:])
    os.system('cls' if os.name == 'nt' else 'clear')  # 고정된 명령만 넘긴다(입력값 없음)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
