"""CT 테스트 파일에서 변수의 output 표시를 다룬다.

output 표시는 변수마다 1바이트다(견본에서 02 = 찍음, 00 = 안 찍음).

사용: python ct_outputs.py look "<테스트 파일>" <위치> [<위치> ...]
  look: 표시 바이트의 위치(ct_diff.py 가 알려 준 숫자) 주변을 보여 준다. 어느 문자열이 변수 이름인지,
        같은 모양이 파일에 몇 곳 있는지 알아내는 데 쓴다.

화면에서는 문자열을 글자 종류만 남기고 가린다. 가리지 않은 내용은 임시 폴더의 ct_outputs_full.txt 에 쓴다.
"""
import bisect
import collections
import os
import sys
import tempfile
import traceback
import warnings

from ct_diff import show, tokens

FULL_NAME = 'ct_outputs_full.txt'
SCREEN_LINES, SCREEN_COLS = 40, 118
SIG = 8  # 표시 바이트 앞에서 같은 모양인지 볼 바이트 수


def find_all(d, sig):
    res, i = [], d.find(sig)
    while i >= 0:
        res.append(i + len(sig))
        i = d.find(sig, i + 1)
    return res


def tally(values, fmt, limit=6):
    return ', '.join((fmt + ' %d곳') % kv for kv in collections.Counter(values).most_common(limit)) or '없음'


def look(d, offsets):
    """(화면 줄들, 전체 줄들)"""
    out, full = [], []
    toks = tokens(d)
    index = {t[3]: n for n, t in enumerate(toks)}
    strs = [n for n, t in enumerate(toks) if len(t[0]) > 1]         # 문자열 토큰의 번호
    ends = [toks[n][3] + len(toks[n][0]) for n in strs]              # 그 문자열이 끝나는 위치
    starts = [toks[n][3] for n in strs]
    for off in offsets:
        if off not in index or off < SIG:
            out.append('@%d: 이 위치는 바이트 하나로 읽히지 않는다(문자열 안이거나 파일 밖). 위치를 확인한다.' % off)
            continue
        k = bisect.bisect_right(ends, off)                           # off 앞에서 끝나는 문자열의 수
        out.append('@%d 값 %02x. 앞 %d바이트와 같은 모양이 파일에 나오는 곳: %s' % (off, d[off], SIG, ', '.join(
            '%d바이트 %d곳' % (n, len(find_all(d, d[off - n:off]))) for n in (8, 6, 4, 3))))
        full.append(out[-1])
        for col, dest, width in ((1, out, SCREEN_COLS), (2, full, 100000)):
            for back in (1, 2, 3):
                if k - back >= 0:
                    dest.append('  앞 %d번째 문자열(%d바이트 앞에서 끝남): %s' % (
                        back, off - ends[k - back], show([toks[strs[k - back]]], col, width - 40)))
            for fwd in (0, 1):
                if k + fwd < len(strs):
                    dest.append('  뒤 %d번째 문자열(%d바이트 뒤에서 시작): %s' % (
                        fwd + 1, starts[k + fwd] - off - 1, show([toks[strs[k + fwd]]], col, width - 40)))
            first = strs[k - 1] if k else 0
            dest.append('  앞 문자열부터 값 뒤 4바이트까지: ' + show(toks[first:index[off] + 5], col, width - 34))
    good = [off for off in offsets if off in index and off >= SIG]
    if good:
        flags = find_all(d, d[good[0] - SIG:good[0]])
        prev = [bisect.bisect_right(ends, f) for f in flags]
        lines = ['첫 위치와 앞 %d바이트가 같은 곳 %d개를 모두 보면:' % (SIG, len(flags)),
                 '  그 자리의 값: ' + tally((d[f] for f in flags if f < len(d)), '%02x'),
                 '  앞 문자열 끝에서 그 자리까지의 거리: ' + tally((f - ends[k - 1] for f, k in zip(flags, prev) if k), '%d바이트'),
                 '  이웃한 두 곳 사이에 든 문자열 수: ' + tally((b - a for a, b in zip(prev, prev[1:])), '%d개'),
                 '  앞 문자열이 서로 다른 것: %d가지' % len(set(toks[strs[k - 1]][0] for k in prev if k))]
        out += lines
        full += lines
        full += ['  @%d 값 %02x 앞 문자열: %s' % (f, d[f], toks[strs[k - 1]][2] if k else '')
                 for f, k in zip(flags, prev) if f < len(d)]
    return out, full


def run(args):
    """화면에 찍을 줄들을 돌려준다."""
    out, full = [], []
    try:
        if len(args) < 3 or args[0] != 'look':
            return ['사용: python ct_outputs.py look "<테스트 파일>" <위치> [<위치> ...]']
        with open(args[1], 'rb') as f:
            d = f.read()
        out, full = look(d, [int(x) for x in args[2:]])
    except Exception as e:
        out.append('오류: 종류=%s. 할 일: 경로가 맞는지, 위치가 숫자인지 확인하고 다시 실행' % type(e).__name__)
        full.append(traceback.format_exc())
    with open(os.path.join(tempfile.gettempdir(), FULL_NAME), 'w', encoding='utf-8') as f:
        f.write('\n'.join(full))
    lines = [ln[:SCREEN_COLS] for ln in out]
    if len(lines) > SCREEN_LINES - 2:
        lines = lines[:SCREEN_LINES - 2] + ['... %d줄 생략' % (len(lines) - (SCREEN_LINES - 2))]
    return lines + ['가리지 않은 전체 내용(이 PC에서만 볼 것): %%TEMP%%\\%s' % FULL_NAME]


def main():
    warnings.simplefilter('ignore')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    lines = run(sys.argv[1:])
    os.system('cls' if os.name == 'nt' else 'clear')  # 고정된 명령만 넘긴다(입력값 없음)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
