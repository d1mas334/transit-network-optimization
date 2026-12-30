from remote import *
import time, gzip, os


def retrieve():
    start, n, comp = dirs('Apr')['Tabla de Viajes/2026-04-15.viajes.csv.gz']
    M = 1048576
    first = fetch('Apr', start, M)
    offset = M - len(getdata(first))
    assert comp == 0 and getdata(first)[:2] == b'\x1f\x8b'

    def part(ab):
        i, l = ab
        for trial in range(3):
            try:
                return fetch('Apr', start + i, l)
            except Exception as e:
                if trial == 2:
                    print(i, l, str(e)[:110], flush=True)
                time.sleep(1 + trial)
        if l > M:
            h = (l // 2 // M or 1) * M
            return part((i, h)) + part((i + h, l - h))
        raise IOError(i)
    out = Path('day15.csv.gz')
    if not out.exists():
        jobs = [(i, min(4 * M, n + offset - i)) for i in range(M, n + offset, 4 * M)]
        with cf.ThreadPoolExecutor(5) as pool, open('day15.tmp', 'wb') as f:
            f.write(getdata(first))
            for j, b in enumerate(pool.map(part, jobs)):
                f.write(b)
                if j % 10 == 0:
                    print(j + 1, len(jobs), flush=True)
        assert Path('day15.tmp').stat().st_size == n
        Path('day15.tmp').rename(out)
    assert out.stat().st_size == n
    tail = fetch('Apr', target['Apr'][1] - 65536, 65536)
    expected = zipfile.ZipFile(io.BytesIO(tail)).getinfo('Tabla de Viajes/2026-04-15.viajes.csv.gz').CRC
    with out.open('rb') as f:
        crc = 0
        while (data := f.read(4 * M)):
            crc = zlib.crc32(data, crc)
    assert crc == expected
    print('CRC OK', out.stat().st_size, flush=True)
    return out


if __name__ == '__main__':
    retrieve()
