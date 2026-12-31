"""Gera dados/moveis.bin: trechos onde pode haver radar movel (portatil) + radares fixos do DER-SP que faltam no Pardal.
Uso: python ferramentas/moveis/gerar.py [pasta das fontes ja baixadas]     (sem pasta: baixa tudo para dados/fontes)
Fontes: DER-SP (lista de radares), Artesp (marcos de km), Cetesb (malha estadual), PRF/DNIT e SIE-SC via Pardal, OpenStreetMap.
Formato (little-endian): "MOV1", u32 zonas, u32 segmentos, u32 fixos, u32 data; zonas {u8 limite, u8 sentido(1=so o do tracado), u16 classe};
segmentos {i32 lat, i32 lon, i16 dlat, i16 dlon, u16 zona, u16 0} por latitude; fixos no formato de radares.bin; no fim, u32 crc32 de tudo."""
import csv, os, struct, sys, time, urllib.error, urllib.parse, urllib.request, zlib
sys.path.insert(0, os.path.dirname(__file__))
from pistas import *
RAIZ = os.environ.get('SAIDA') or os.path.join(os.path.dirname(__file__), '..', '..')
F = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAIZ, 'dados', 'fontes')
UFS = 'AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO'.split()
PARDAL = 'https://raw.githubusercontent.com/Murkiriel/pardal/main/'
CETESB = 'https://arcgis.cetesb.sp.gov.br/server/rest/services/Hosted/Malha_Rodovi%C3%A1ria_Estadual_SP/FeatureServer/0/query'

def baixa(url, nome, dados=None):
    alvo = os.path.join(F, nome)
    r = urllib.request.Request(url, dados, {'User-Agent': 'RotaSegura/1.0 (alertas de radar; dados abertos)'})
    for t in range(4):
        try: b = urllib.request.urlopen(r, timeout=120).read(); break
        except urllib.error.HTTPError as e:
            if e.code == 404 or t == 3: raise
        except OSError:
            if t == 3: raise
        print('tentando de novo:', nome, flush=True); time.sleep(20 * (t + 1))
    open(alvo, 'wb').write(b); return b
def baixar_tudo():
    os.makedirs(F, exist_ok=True)
    baixa('https://dersp.der.sp.gov.br/Upload/XML/radares.xml', 'der.xml')
    baixa('https://drive.usercontent.google.com/download?id=13CzWezf7YNeCEz_8bi3C2WOPcC83yPwS&export=download&confirm=t', 'marcos.geojson')
    baixa(PARDAL + 'brasil/radares.csv', 'radares.csv')
    for u in UFS:
        try: baixa(f'{PARDAL}estados/{u}/radar_portatil.csv', f'p_{u}.csv')
        except urllib.error.HTTPError as e:
            if e.code != 404: raise
            print('sem trechos em', u)
    t, o = [], 0
    while True:
        j = json.loads(baixa(f'{CETESB}?where=1%3D1&outFields=rodovia,kminicial,kmfinal&outSR=4326&geometryPrecision=6&resultOffset={o}&resultRecordCount=2000&orderByFields=fid&f=json', 'malha.json'))
        t += j['features']; o += 2000
        if not j.get('exceededTransferLimit'): break
    json.dump(t, open(os.path.join(F, 'malha.json'), 'w'))
    q = '[out:json][timeout:90];(way["highway"]["ref"~"SP-(150|160)"](-24.35,-47.0,-23.55,-45.9);node["highway"="milestone"](-24.35,-47.0,-23.55,-45.9););out body geom;'
    baixa('https://overpass-api.de/api/interpreter', 'vias.json', urllib.parse.urlencode({'data': q}).encode())
if len(sys.argv) < 2: baixar_tudo()
arq = lambda n: os.path.join(F, n)

R = ler_der(arq('der.xml')); fixos = {}
for r in R:
    if r['pos'] and not r['TipoRadar'].startswith('Port'): fixos[(r['rod'], r['a'], r['Orientacao'], r['pos'])] = r
anc = C.defaultdict(list)
for rod, km, _, p in fixos: anc[rod].append((km, p))
K = Km(Malha(arq('malha.json'), {}), arq('marcos.geojson'), anc)

# Anchieta e Imigrantes: cada pista separada (na serra, subida e descida sao estradas diferentes)
vias = json.load(open(arq('vias.json'), encoding='utf-8'))['elements']; PISTA = {}
for rod, ref, s0, s1 in (('SP 150', 'SP-150', 39, 56), ('SP 160', 'SP-160', 40, 60)):
    A = {'S': {}, 'N': {}}
    for o in 'SN':
        for k, p in K.lista(rod, o):
            if not s0 < k < s1: A[o][k] = p
    for (r_, k, o, p) in fixos:
        if r_ == rod and s0 - 1 < k < s1 + 3 and k != 32.381: A[o[0]][k] = p
    for x in vias:
        t = x['tags']
        if x['type'] == 'node' and t.get('ref') == ref and t.get('carriageway_ref', '')[:1] in ('S', 'N') and float(t['distance']) not in (43, 44, 54):
            A[t['carriageway_ref'][0]][float(t['distance'])] = (x['lat'], x['lon'])
    PISTA[rod] = Pistas(vias, ref, A)

def simplifica(P, tol):
    if len(P) < 3: return P
    a, b = P[0], P[-1]; c = math.cos(math.radians(a[0])); vx, vy = (b[1] - a[1]) * c, b[0] - a[0]; q = vx * vx + vy * vy; pior, m = 0, 0
    for i in range(1, len(P) - 1):
        px, py = (P[i][1] - a[1]) * c, P[i][0] - a[0]; k = max(0, min(1, (px * vx + py * vy) / q)) if q else 0
        d = math.hypot(px - k * vx, py - k * vy) * 111195
        if d > pior: pior, m = d, i
    return [a, b] if pior <= tol else simplifica(P[:m + 1], tol)[:-1] + simplifica(P[m:], tol)

ORD = {'Norte': 'N', 'Sul': 'S', 'Leste': 'L', 'Oeste': 'O'}
zonas, segs, rel = [], [], C.Counter()
def zona(P, limite, sentido, km):
    # classe 0: ate 3 km, avisa o trecho todo; 1: ate 6 km, so um aviso curto na entrada;
    # 2: a lista cobre a estrada quase inteira (ex.: Expresso Sul, 10,5 km) e nao ajuda: sem aviso, so informa o limite
    classe = 0 if km <= 3.05 else 1 if km <= 6.05 else 2; rel[f'classe {classe}'] += 1
    P = simplifica(P, 8); z = len(zonas); zonas.append((limite, sentido, classe))
    for a, b in zip(P, P[1:]):
        n = max(1, math.ceil(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / .01))
        for i in range(n):
            u = [round((a[j] + (b[j] - a[j]) * i / n) * 1e6) for j in (0, 1)]; v = [round((a[j] + (b[j] - a[j]) * (i + 1) / n) * 1e6) for j in (0, 1)]
            if u != v: segs.append((u[0], u[1], v[0] - u[0], v[1] - u[1], z))
def limite(r):
    m = re.match(r'\d+', r.get('rad_vel_regul', '')); v = int(m[0]) if m else 0
    return v if 0 < v <= 130 else 0

for r in R:
    if not r['TipoRadar'].startswith('Port'): continue
    a, b = sorted((r['a'], r['b'])); rod = r['rod']; o = ORD.get(r['Orientacao'])
    if b - a > 60: rel['DER descartado: comprimento impossivel'] += 1; continue
    if rod in PISTA and o:
        f = lambda k: PISTA[rod].pos(k, o); marg = .15; como = 'pista'
    else:
        f = lambda k: K.pos(rod, k, o or '*')[0]; como = (K.pos(rod, (a + b) / 2, o or '*')[1] or 'sem')[:5]; marg = .15 if como == 'marco' else .4
    a0, b0 = a - marg, b + marg
    while not f(a0) and a0 < a: a0 = min(a, a0 + .05)
    while not f(b0) and b0 > b: b0 = max(b, b0 - .05)
    n = max(1, round((b0 - a0) / .04)); P = [f(a0 + (b0 - a0) * i / n) for i in range(n + 1)]; P = [p for i, p in enumerate(P) if p and (not i or p != P[i - 1])]
    if len(P) < 2 or sum(dist(u, v) for u, v in zip(P, P[1:])) > ((b0 - a0) * 1.6 + .6) * 1000: rel['DER sem posicao confiavel'] += 1; continue
    # O sentido escrito pelo DER esta invertido em ~10% dos radares conferidos: fora das pistas tracadas, avisa nos dois
    s = (1 if o == 'S' else -1) if rod in PISTA and o else 0
    zona(P if s >= 0 else P[::-1], limite(r), int(s != 0), b - a); rel['DER ' + como] += 1; rel['DER com sentido'] += s != 0

for u in UFS:
    if not os.path.exists(arq(f'p_{u}.csv')): continue
    for r in csv.DictReader(open(arq(f'p_{u}.csv'), encoding='utf-8')):
        if r['road'].startswith('BR') and int(r['speed_fines_12m'] or 0) == 0: rel['PRF sem multa em 12 meses (fora)'] += 1; continue
        P = [tuple(map(float, x.split()))[::-1] for x in r['wkt'][r['wkt'].index('(') + 1:-1].split(',')]
        zona(P, 0, 0, abs(float(r['km_to']) - float(r['km_from']))); rel['PRF' if r['road'].startswith('BR') else 'SC estadual'] += 1

# fixos do DER ausentes no Pardal; so entram se a coordenada concordar com o km
G = C.defaultdict(list)
for r in csv.DictReader(open(arq('radares.csv'), encoding='utf-8')):
    p = (float(r['lat']), float(r['lng']))
    if r['active'] != '0': G[(int(p[0] // .01), int(p[1] // .01))].append(p)
extra = {}
for (rod, km, o, p), r in fixos.items():
    if r['TipoRadar'][:4] not in ('Cont', 'Redu') or any(dist(p, q) < 200 for j in (-1, 0, 1) for k in (-1, 0, 1) for q in G.get((int(p[0] // .01) + j, int(p[1] // .01) + k), [])): continue
    q = PISTA[rod].pos(km, o[0]) if rod in PISTA else None
    q = q or K.pos(rod, km, ORD.get(o, '*'), sem=(km, p))[0]
    if q and dist(p, q) < 300: extra[(round(p[0], 4), round(p[1], 4))] = (round(p[0] * 1e6), round(p[1] * 1e6), limite(r), 0, -1)
    else: rel['fixo do DER ausente no Pardal, posicao nao confere (fora)'] += 1
extra = sorted(extra.values()); rel['fixos do DER incluidos'] = len(extra)
segs.sort()
assert len(zonas) < 65536 and all(abs(s[2]) < 32768 and abs(s[3]) < 32768 for s in segs)
der = sum(v for k, v in rel.items() if k in ('DER pista', 'DER marco', 'DER radar', 'DER malha')); destino = os.path.join(RAIZ, 'dados', 'moveis.bin')
antes = struct.unpack_from('<I', open(destino, 'rb').read(8), 4)[0] if os.path.exists(destino) else 0
# Nunca trocar uma lista boa por fontes incompletas
if der < 1500 or rel['PRF'] < 600 or rel['DER pista'] < 20 or len(zonas) < .8 * antes: sys.exit(f'fontes incompletas (DER {der}, PRF {rel["PRF"]}, pistas {rel["DER pista"]}): lista mantida')
b = b'MOV1' + struct.pack('<4I', len(zonas), len(segs), len(extra), int(os.path.getmtime(arq('der.xml'))))
b += b''.join(struct.pack('<BBH', *z) for z in zonas) + b''.join(struct.pack('<iihhHH', *s, 0) for s in segs) + b''.join(struct.pack('<iiBBh', *e) for e in extra)
b += struct.pack('<I', zlib.crc32(b))
open(destino, 'wb').write(b)
for k, v in sorted(rel.items()): print(f'{v:6} {k}')
print(len(zonas), 'trechos,', len(segs), 'segmentos,', len(b), 'bytes')
