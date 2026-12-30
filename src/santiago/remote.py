import io, zipfile, struct, zlib, requests, concurrent.futures as cf
from pathlib import Path
import pandas as pd
dt = 'https://www.dtpm.cl'
target = {
    'Apr': (dt + '/descargas/modelos_y_matrices/Viajes_2026-04.zip', 1658733451),
    'GT': (dt + '/descargas/gtfs/2026.zip', 142588232),
}


def fetch(k, start, n):
    url, size = target[k]
    end = min(size, start + n) - 1
    f = Path(k + str(start) + '-' + str(end))
    if f.exists():
        return f.read_bytes()
    with requests.get(url, headers={'Range': f'bytes={start}-{end}', 'Accept-Encoding': 'identity'}, stream=True, timeout=60) as r:
        assert r.status_code == 206 and r.headers['Content-Range'].startswith(f'bytes {start}-'), (r.status_code, r.headers.get('Content-Range'))
        data = r.content
        assert len(data) == end - start + 1
        f.write_bytes(data)
        return data


def dirs(k):
    a = fetch(k, target[k][1] - 65536, 65536)
    return {x.filename: (x.header_offset + target[k][1] - 65536, x.compress_size, x.compress_type) for x in zipfile.ZipFile(io.BytesIO(a)).infolist()}


def getdata(b):
    start = 30 + sum(struct.unpack_from('<HH', b, 26))
    return b[start:]


def getday(d):
    start = dirs('Apr')[f'Tabla de Viajes/2026-04-{d}.viajes.csv.gz'][0]
    return zlib.decompressobj(31).decompress(getdata(fetch('Apr', start, 1048576)))


def gt():
    start, n, _ = dirs('GT')['2026/GTFS_20260321_v3.zip']
    with cf.ThreadPoolExecutor(4) as pool:
        b = b''.join(pool.map(lambda i: fetch('GT', start + i, min(1048576, n + 150 - i)), range(0, n + 150, 1048576)))
    return zipfile.ZipFile(io.BytesIO(zlib.decompress(getdata(b), -15)))


def day(d):
    return pd.read_csv(io.BytesIO(getday(d).rsplit(b'\n', 1)[0]), sep='|', encoding='latin1', dtype=str, keep_default_na=False)
