"""CT 테스트 파일(FST 형식)을 읽는 데 여러 도구가 함께 쓰는 함수. 형식은 FORMAT.md."""


def is_ct(d):
    """첫머리가 00 01 + 길이 + 점이 든 ASCII 클래스 이름인가."""
    name = d[3:3 + d[2]] if len(d) > 3 else b''
    return d[:2] == b'\x00\x01' and b'.' in name and max(name) < 128 and len(name) == d[2]


def fint(d, i):
    """i 위치의 FInt(길이, enum 순서 번호, 참조 위치에 쓰는 정수). (값, 다음 위치)"""
    if d[i] in (0x80, 0x81):
        size = 2 if d[i] == 0x80 else 4
        return int.from_bytes(d[i + 1:i + 1 + size], 'little', signed=True), i + 1 + size
    return (d[i] - 256 if d[i] > 127 else d[i]), i + 1


def string_at(d, i):
    """i 위치의 길이 + 글자들. (문자열, 다음 위치) 또는 None."""
    if i >= len(d):
        return None
    length = d[i]
    i += 1
    if length == 0x80:
        # 127자를 넘는 길이와 255 이상 글자(한글 등)는 낮은 바이트 먼저다(FST 소스에서 확인. 실제 파일로는 못 봄).
        # shortcut: 32767자를 넘는 길이(81 + 4바이트)는 읽지 않는다. 그런 문자열을 다뤄야 하면 여기에 더한다.
        if i + 2 > len(d):
            return None
        length = d[i] | d[i + 1] << 8
        i += 2
    elif length > 127:
        return None
    chars = []
    for _ in range(length):
        if i >= len(d):
            return None
        c = d[i]
        i += 1
        if c == 0xff:
            if i + 2 > len(d):
                return None
            c = d[i] | d[i + 1] << 8
            i += 2
        chars.append(chr(c))
    s = ''.join(chars)
    return (s, i) if s and s.isprintable() else None
