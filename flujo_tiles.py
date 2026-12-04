# 4-dic-2026: lee el mapa de flujo de TomTom (mosaicos .pbf) y da la velocidad del tramo de calle más cercano a cada punto.
# flowSegmentData agrupa avenidas distintas en un mismo tramo; los mosaicos no. Sin dependencias.
import math, struct, urllib.request
Z = 15
def _v(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 127) << s; s += 7
        if c < 128: return r, i
def _campos(b):
    i = 0
    while i < len(b):
        k, i = _v(b, i); t = k & 7
        if t == 0: x, i = _v(b, i)
        elif t == 2: n, i = _v(b, i); x = b[i:i+n]; i += n
        elif t == 5: x = b[i:i+4]; i += 4
        else: x = b[i:i+8]; i += 8
        yield k >> 3, x
def _pack(b):
    i = 0; o = []
    while i < len(b): x, i = _v(b, i); o.append(x)
    return o
def _valor(b):
    for f, x in _campos(b):
        if f == 1: return x.decode('utf-8', 'replace')
        if f == 2: return struct.unpack('<f', x)[0]
        if f == 3: return struct.unpack('<d', x)[0]
        if f == 6: return (x >> 1) ^ -(x & 1)
        return x
def decodificar(b):
    """[(propiedades, [lineas de (px,py)], extent)]"""
    out = []
    for f, capa in _campos(b):
        if f != 3: continue
        K, V, F, ext = [], [], [], 4096
        for g, x in _campos(capa):
            if g == 3: K.append(x.decode())
            elif g == 4: V.append(_valor(x))
            elif g == 2: F.append(x)
            elif g == 5: ext = x
        for fe in F:
            tags, geo = [], []
            for g, x in _campos(fe):
                if g == 2: tags = _pack(x)
                elif g == 4: geo = _pack(x)
            p = {K[tags[i]]: V[tags[i+1]] for i in range(0, len(tags), 2)}
            x = y = i = 0; L = []
            while i < len(geo):
                c = geo[i]; i += 1
                if c & 7 == 7: continue
                for _ in range(c >> 3):
                    x += (geo[i] >> 1) ^ -(geo[i] & 1); y += (geo[i+1] >> 1) ^ -(geo[i+1] & 1); i += 2
                    if c & 7 == 1: L.append([])
                    L[-1].append((x, y))
            out.append((p, L, ext))
    return out
def _dist(p, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]; n = dx*dx+dy*dy
    t = 0 if not n else max(0, min(1, ((p[0]-a[0])*dx+(p[1]-a[1])*dy)/n))
    return math.hypot(p[0]-a[0]-t*dx, p[1]-a[1]-t*dy)
class Flujo:
    def __init__(self, key): self.key, self.cache = key, {}
    def mosaico(self, tipo, x, y):
        k = (tipo, x, y)
        if k not in self.cache:
            u = f"https://api.tomtom.com/traffic/map/4/tile/flow/{tipo}/{Z}/{x}/{y}.pbf?key={self.key}"
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "xalapa-trafico/1.0"}), timeout=25) as r: self.cache[k] = decodificar(r.read())
        return self.cache[k]
    def punto(self, lat, lon, tope_m=60):
        """{'cs': km/h, 'ratio': 0-1, 'cerrado': bool, 'm': distancia, 'via': tipo} del peor sentido a menos de 25 m del más cercano."""
        n = 2**Z; fx = (lon+180)/360*n; fy = (1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
        x, y = int(fx), int(fy); res = {}
        for tipo in ("absolute", "relative"):
            c = []
            for p, L, ext in self.mosaico(tipo, x, y):
                esc = 40075016.7*math.cos(math.radians(lat))/n/ext; q = ((fx-x)*ext, (fy-y)*ext)
                d = min((_dist(q, l[i], l[i+1]) for l in L for i in range(len(l)-1)), default=1e9)*esc
                if d <= tope_m: c.append((d, p))
            if not c: return None
            c.sort(key=lambda t: t[0]); m = c[0][0]; res[tipo] = [(d, p) for d, p in c if d <= m+8 and p.get('road_type') == c[0][1].get('road_type')]
        A = min(res["absolute"], key=lambda t: t[1].get("traffic_level", 1e9)); R = min(res["relative"], key=lambda t: t[1].get("traffic_level", 1e9))
        return {"cs": A[1].get("traffic_level"), "ratio": R[1].get("traffic_level"), "cerrado": bool(R[1].get("road_closure")), "m": round(R[0]), "via": R[1].get("road_type")}
