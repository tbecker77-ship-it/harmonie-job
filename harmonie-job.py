#!/usr/bin/env python3
"""AEMET HARMONIE-AROME -> kleine JSON je Spot (Wind, Boe, Richtung).
Quelle: AEMET (c) AEMET, Nutzung erlaubt mit Nennung. Lauf alle 6 h per GitHub Actions.
Aufruf: python harmonie-job.py [--out harmonie-es.json] [--pb datei.tgz --can datei.tgz]"""
import sys, os, io, re, ast, json, math, gzip, tarfile, argparse, datetime, urllib.request
import numpy as np, tifffile

SPOTS_URL = 'https://spot-db.stfag.workers.dev/spots?country='
COUNTRIES = ['ES', 'IB', 'IC']
AEMET = 'https://www.aemet.es/es/api-eltiempo/modelos/download/harmonie/'
UA = {'User-Agent': 'Mozilla/5.0 (harmonie-job)'}
COAST_KM = 1.0   # wie COAST_OFFSET_KM in der App

def get(url, tries=3):
    last = None
    for _ in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()
        except Exception as e:
            last = e
    raise last

def load_archive(path_or_area, local):
    raw = open(local, 'rb').read() if local else get(AEMET + path_or_area)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as t:
        for m in t.getmembers():
            if m.isfile():
                files[os.path.basename(m.name)] = t.extractfile(m).read()
    return files

def spot_point(s):
    lat, lon = s['lat'], s['lon']
    if s.get('type') == 'kueste' and s.get('heading') is not None:
        h = math.radians(s['heading'])
        lat += COAST_KM * math.cos(h) / 111.0
        lon += COAST_KM * math.sin(h) / (111.0 * math.cos(math.radians(lat)))
    return lat, lon

def read_tif(data):
    with tifffile.TiffFile(io.BytesIO(data)) as t:
        p = t.pages[0]
        md = p.tags['GDAL_METADATA'].value
        esc = ast.literal_eval(re.search(r'name="ESCALA">(.*?)</Item>', md, re.S).group(1))
        tp = p.tags['ModelTiepointTag'].value; sc = p.tags['ModelPixelScaleTag'].value
        img = p.asarray()[..., :3].astype(np.int32)
    pal = np.array([[int(x) for x in e['RGBA'][:3]] for e in esc['Lista RGBA']], dtype=np.int32)
    low = [e['Valores'][0] for e in esc['Lista RGBA']]
    return img, pal, low, tp, sc

def sample(img, pal, low, tp, sc, lat, lon):
    col = int((lon - tp[3]) / sc[0]); row = int((tp[4] - lat) / sc[1])
    if not (0 <= row < img.shape[0] and 0 <= col < img.shape[1]):
        return 'out'
    d = np.sqrt(((pal - img[row, col]) ** 2).sum(1)); i = int(d.argmin())
    return low[i] if d[i] <= 40 else 'bad'   # untere Stufengrenze in km/h

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='harmonie-es.json')
    ap.add_argument('--pb'); ap.add_argument('--can')
    a = ap.parse_args()
    spots = []
    for c in COUNTRIES:
        spots += json.loads(get(SPOTS_URL + c))
    print('Spots:', len(spots))
    areas = {'PB': load_archive('PB', a.pb), 'CAN': load_archive('CAN', a.can)}
    out = {}; stats = {'ok': 0, 'bad': 0, 'out': 0}; run = None; hours_n = 0
    for name, files in areas.items():
        times = sorted({re.search(r'down_(.*?)\+00:00', f).group(1) for f in files if f.endswith('_32.tif')})
        if not times: raise SystemExit('Keine Windbilder in ' + name)
        if name == 'PB': run = times[0]; hours_n = len(times)
        # welche Spots liegen in diesem Gebiet?  Wind-Bild des ersten Zeitpunkts als Rahmen
        img0, pal0, low0, tp0, sc0 = read_tif(files['down_%s+00:00_32.tif' % times[0]])
        mine = []
        for s in spots:
            la, lo = spot_point(s)
            col = (lo - tp0[3]) / sc0[0]; row = (tp0[4] - la) / sc0[1]
            if 0 <= row < img0.shape[0] and 0 <= col < img0.shape[1] and str(s['id']) not in out:
                mine.append((s, la, lo))
        print(name, 'Zeitpunkte', len(times), 'Spots', len(mine))
        for s, la, lo in mine:
            out[str(s['id'])] = {'w': [], 'g': [], 'd': []}
        for ts in times:
            for prod, key in (('32', 'w'), ('228', 'g')):
                img, pal, low, tp, sc = read_tif(files['down_%s+00:00_%s.tif' % (ts, prod)])
                for s, la, lo in mine:
                    v = sample(img, pal, low, tp, sc, la, lo)
                    if v in ('out', 'bad'):
                        stats[v] += 1; v = None
                    else:
                        stats['ok'] += 1
                    out[str(s['id'])][key].append(v)
            feats = json.loads(files['down_%s+00:00_direcc_viento_33.geojson' % ts])['features']
            xs = np.array([f['geometry']['coordinates'] for f in feats]); ang = [f['properties']['ang_viento'] for f in feats]
            for s, la, lo in mine:
                i = int(((xs[:, 0] - lo) ** 2 + (xs[:, 1] - la) ** 2).argmin())
                # AEMET gibt an, wohin der Wind weht -> 180 drehen = Wind kommt aus
                out[str(s['id'])]['d'].append((int(ang[i]) + 180) % 360)
    total = sum(stats.values())
    print('Pixel', stats)
    if not out or hours_n < 40 or total == 0 or (stats['bad'] + stats['out']) / total > 0.05:
        raise SystemExit('Pruefung fehlgeschlagen, JSON wird NICHT geschrieben')
    t0 = datetime.datetime.strptime(run, '%Y-%m-%dT%H:%M:%S')
    res = {'quelle': 'AEMET HARMONIE-AROME 2,5 km, (c) AEMET', 'start': run + 'Z',
           'erzeugt': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'stunden': hours_n, 'einheit': 'w,g = untere Stufengrenze km/h (Stufe 10 km/h); d = Wind kommt aus Grad',
           'spots': out}
    json.dump(res, open(a.out, 'w'), separators=(',', ':'))
    print('geschrieben', a.out, os.path.getsize(a.out), 'Bytes, Start', run)

if __name__ == '__main__':
    main()
