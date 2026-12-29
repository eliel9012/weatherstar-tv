#!/usr/bin/env python3
"""Canal WeatherStar sem navegador: desenha os quadros com Pillow e manda para o ffmpeg (HLS).

Os fundos fixos de cada tela estao em assets/plates (gerados uma vez, ver README.md).
Aqui so se desenha o que muda: textos, icones animados, grafico, radar, relogio e rodape.
"""
import datetime as dt, functools, io, json, math, os, random, runpy, shutil, subprocess, sys, threading, time
import urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from PIL import Image, ImageChops, ImageDraw, ImageFont

A = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
OUT = os.environ.get('OUT', '/hls')
MUSIC = os.environ.get('MUSIC', '/music')
PORT = int(os.environ.get('HTTP_PORT', '8097'))
CITY = os.environ.get('CITY', 'São Paulo')
LAT, LON = float(os.environ.get('LAT', '-23.5475')), float(os.environ.get('LON', '-46.6361'))
W, H, FPS = 1280, 720, int(os.environ.get('FPS', '15'))
S, X0 = 1.49889, 160.4  # escala da tela logica 640x480 e margem esquerda
TZ_NAME = os.environ.get('TZ', 'America/Sao_Paulo')
TZ = ZoneInfo(TZ_NAME)
# cidades de 'Ultimas Observacoes' (ate 7): Nome,lat,lon;Nome,lat,lon;...
OBS = [(n, float(a), float(b)) for n, a, b in (c.split(',') for c in os.environ.get('CITIES', (
    'São Paulo,-23.5475,-46.6361;Campinas,-22.9056,-47.0608;Santos,-23.9608,-46.3336;S. J. Campos,-23.1794,-45.8869;'
    'Sorocaba,-23.5017,-47.4581;Jundiaí,-23.1864,-46.8842;Guarulhos,-23.4628,-46.5333')).split(';') if c)][:7]
WHITE, YELLOW = (255, 255, 255), (255, 255, 0)
log = functools.partial(print, flush=True)
now = lambda: dt.datetime.now(TZ)

# ---------------------------------------------------------------- textos do tempo
PT = {0: 'Céu Limpo', 1: 'Pouco Nublado', 2: 'Parc. Nublado', 3: 'Encoberto', 45: 'Neblina', 48: 'Nevoeiro',
      51: 'Garoa Fraca', 53: 'Garoa', 55: 'Garoa Forte', 56: 'Garoa Gelada', 57: 'Garoa Gelada', 61: 'Chuva Fraca',
      63: 'Chuva', 65: 'Chuva Forte', 66: 'Chuva Gelada', 67: 'Chuva Gelada', 71: 'Neve Fraca', 73: 'Neve', 75: 'Neve Forte',
      77: 'Neve', 80: 'Pancadas Fracas', 81: 'Pancadas', 82: 'Temporal', 85: 'Neve Fraca', 86: 'Neve Forte', 95: 'Trovoada',
      96: 'Trovoada Granizo', 99: 'Granizo Forte'}
SHORT = {0: 'Limpo', 1: 'Pouc Nuv', 2: 'Parc Nubl', 3: 'Encoberto', 45: 'Neblina', 48: 'Nevoeiro', 51: 'Garoa', 53: 'Garoa',
         55: 'Garoa', 56: 'Garoa Gel', 57: 'Garoa Gel', 61: 'Chuva Fr', 63: 'Chuva', 65: 'Chuva Fte', 66: 'Chuva Gel',
         67: 'Chuva Gel', 80: 'Pancadas', 81: 'Pancadas', 82: 'Temporal', 95: 'Trovoada', 96: 'Granizo', 99: 'Granizo'}
BIG = {0: 'CC_Clear1', 1: 'CC_Clear1', 2: 'CC_PartlyCloudy1', 3: 'Cloudy', 45: 'CC_Fog', 48: 'CC_Fog', 51: 'CC_Showers',
       53: 'CC_Rain', 55: 'CC_Rain', 56: 'Freezing-Rain', 57: 'Freezing-Rain', 61: 'CC_Showers', 63: 'CC_Rain', 65: 'CC_Rain',
       66: 'CC_FreezingRain', 67: 'CC_FreezingRain', 71: 'CC_SnowShowers', 73: 'CC_Snow', 75: 'Heavy-Snow', 77: 'Sleet',
       80: 'CC_Showers', 81: 'Rain', 82: 'Rain', 85: 'CC_Mix', 86: 'CC_Mix', 95: 'CC_TStorm', 96: 'ThunderSnow', 99: 'ThunderSnow'}
SMALL = {0: ('Sunny', 'Clear-1992'), 1: ('Sunny', 'Mostly-Clear'), 2: ('Partly-Cloudy', 'Mostly-Clear'),
         3: ('Partly-Cloudy', 'Mostly-Clear'), 45: 'Fog', 48: 'Fog', 51: ('Scattered-Showers-1994-2', 'Scattered-Showers-Night'),
         53: 'Shower', 55: 'Shower', 56: 'Freezing-Rain-1992', 57: 'Freezing-Rain-1992', 61: 'Shower', 63: 'Shower', 65: 'Shower',
         66: 'Freezing-Rain-1992', 67: 'Freezing-Rain-1992', 71: 'Light-Snow', 73: 'Heavy-Snow', 75: 'Heavy-Snow', 77: 'Sleet',
         80: 'Shower', 81: 'Rain-1992', 82: 'Rain-1992', 85: 'Scattered-Snow-Showers-1994-2', 86: 'Scattered-Snow-Showers-1994-2',
         95: 'Thunderstorm', 96: 'ThunderSnow', 99: 'ThunderSnow'}
DIAS = ['Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo']
MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
rnd = lambda v: math.floor(v + .5)
num = lambda v: f'{v:.2f}'.rstrip('0').rstrip('.')
nsew = lambda d: ['N', 'NNE', 'NE', 'ENE', 'L', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO'][rnd(d / 22.5) % 16]


def wind(speed, deg):
    if rnd(speed) <= 0:
        return 'Calmo'
    d, s = nsew(deg), str(rnd(speed))
    return d + ' ' * max(1, 6 - len(d) - len(s)) + s


# ---------------------------------------------------------------- dados
class Data:
    """Busca em segundo plano; se uma fonte falhar, mantem o ultimo dado bom."""
    fc = obs = aqi = radar = map = None
    version = 0

    @staticmethod
    def get(url, raw=False):
        req = urllib.request.Request(url, headers={'User-Agent': 'weatherstar-tv/1.0'})
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read()
        return b if raw else json.loads(b)

    def forecast(self):
        j = self.get(f'https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}'
                     '&daily=temperature_2m_max,temperature_2m_min,sunrise,sunset&hourly=temperature_2m,relative_humidity_2m,'
                     'dew_point_2m,apparent_temperature,precipitation_probability,weather_code,pressure_msl,cloud_cover,visibility,'
                     'uv_index,is_day,wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=' + urllib.parse.quote(TZ_NAME, safe=''))
        h = j['hourly']
        hours = [dict(zip(h, v)) for v in zip(*h.values())]
        hours = [x for x in hours if x['temperature_2m'] is not None and x['weather_code'] is not None]
        for x in hours:
            x['t'] = dt.datetime.fromisoformat(x['time']).replace(tzinfo=TZ)
        d = j['daily']
        self.fc = {'hours': hours, 'days': [dict(zip(d, v)) for v in zip(*d.values())]}

    def observations(self):
        j = self.get('https://api.open-meteo.com/v1/forecast?latitude=' + ','.join(str(c[1]) for c in OBS) + '&longitude='
                     + ','.join(str(c[2]) for c in OBS)
                     + '&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m&timezone=' + urllib.parse.quote(TZ_NAME, safe=''))
        self.obs = [(c[0], r['current']) for c, r in zip(OBS, j if isinstance(j, list) else [j])]

    def air(self):
        j = self.get(f'https://air-quality-api.open-meteo.com/v1/air-quality?latitude={LAT}&longitude={LON}'
                     '&hourly=us_aqi&forecast_days=1&timezone=' + urllib.parse.quote(TZ_NAME, safe=''))
        v = [x for x in j['hourly']['us_aqi'] if x is not None]
        self.aqi = rnd(sum(v) / len(v)) if v else None

    def tiles(self, url, mode):
        """Mosaico de tiles (zoom 7) centrado na cidade, no tamanho da area do mapa."""
        n, T = 2 ** 7, 256 * S
        x0 = (LON + 180) / 360 * n - MW / 2 / T
        y0 = (1 - math.asinh(math.tan(math.radians(LAT))) / math.pi) / 2 * n - MH / 2 / T
        im = Image.new(mode, (MW, MH))
        pos = [(x, y) for x in range(int(x0), int(x0 + MW / T) + 1) for y in range(int(y0), int(y0 + MH / T) + 1)]
        with ThreadPoolExecutor(8) as pool:
            for (x, y), b in zip(pos, pool.map(lambda c: self.get(url.format(x=c[0], y=c[1]), raw=True), pos)):
                t, px, py = Image.open(io.BytesIO(b)).convert(mode), rnd((x - x0) * T), rnd((y - y0) * T)
                im.paste(t.resize((rnd((x + 1 - x0) * T) - px, rnd((y + 1 - y0) * T) - py), Image.BILINEAR), (px, py))
        return im

    def rain(self):
        if self.map is None:
            b = io.BytesIO()
            self.tiles('https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/7/{y}/{x}',
                       'RGB').save(b, 'PNG')
            self.map = b.getvalue()
        j = self.get('https://api.rainviewer.com/public/weather-maps.json')
        old, frames = {f[0]: f for f in (self.radar or [])}, []
        for f in j['radar']['past']:
            if f['time'] in old:
                frames.append(old[f['time']])
                continue
            im = self.tiles(j['host'] + f['path'] + '/256/7/{x}/{y}/4/1_1.png', 'RGBA')
            im.putalpha(im.getchannel('A').point(lambda v: int(v * .8)))
            b = io.BytesIO()
            im.save(b, 'PNG')
            frames.append((f['time'], b.getvalue()))
        if frames:
            self.radar = frames

    def loop(self):
        jobs = [[self.forecast, 900, 0], [self.observations, 900, 0], [self.air, 3600, 0], [self.rain, 600, 0]]
        while True:
            for j in jobs:
                if time.time() >= j[2]:
                    try:
                        j[0]()
                        self.version += 1
                        j[2] = time.time() + j[1]
                    except Exception as e:
                        log(f'dados: {j[0].__name__} falhou: {e!r}; tento de novo em 1 min')
                        j[2] = time.time() + 60
            time.sleep(5)

    def upcoming(self, n=None):
        t = now().replace(minute=0, second=0, microsecond=0)
        return [h for h in self.fc['hours'] if h['t'] >= t][:n]


MX, MY, MW, MH = 160, 169, 960, 551  # area do mapa


def moon_phase(t):
    """Fase da lua 0..1 (mesmas formulas do SunCalc)."""
    r, d = math.radians, t.timestamp() / 86400 - .5 + 2440588 - 2451545
    e = r(23.4397)
    m = r(357.5291 + .98560028 * d)
    l = m + r(1.9148 * math.sin(m) + .02 * math.sin(2 * m) + .0003 * math.sin(3 * m)) + r(102.9372) + math.pi
    sd, sr = math.asin(math.sin(e) * math.sin(l)), math.atan2(math.sin(l) * math.cos(e), math.cos(l))
    L, M, F = r(218.316 + 13.176396 * d), r(134.963 + 13.064993 * d), r(93.272 + 13.229350 * d)
    lo, la, dist = L + r(6.289) * math.sin(M), r(5.128) * math.sin(F), 385001 - 20905 * math.cos(M)
    md = math.asin(math.sin(la) * math.cos(e) + math.cos(la) * math.sin(e) * math.sin(lo))
    mr = math.atan2(math.sin(lo) * math.cos(e) - math.tan(la) * math.sin(e), math.cos(lo))
    phi = math.acos(math.sin(sd) * math.sin(md) + math.cos(sd) * math.cos(md) * math.cos(sr - mr))
    inc = math.atan2(149598000 * math.sin(phi), dist - 149598000 * math.cos(phi))
    ang = math.atan2(math.cos(sd) * math.sin(sr - mr), math.sin(sd) * math.cos(md) - math.cos(sd) * math.sin(md) * math.cos(sr - mr))
    return .5 + .5 * inc * (-1 if ang < 0 else 1) / math.pi


def moons():
    out, t = [], now().replace(hour=0, minute=0, second=0, microsecond=0)
    last = moon_phase(t)
    for _ in range(24 * 32):
        t += dt.timedelta(hours=1)
        p = moon_phase(t)
        for lim, nome, img in ((.25, 'Crescente', 'First-Quarter'), (.5, 'Cheia', 'Full-Moon'), (.75, 'Minguante', 'Last-Quarter')):
            if last < lim <= p and p - last < .5:
                out.append((nome, img, t))
        if last - p > .5:
            out.append(('Nova', 'New-Moon', t))
        last = p
    return out[:4]


# ---------------------------------------------------------------- desenho
@functools.lru_cache(16)
def font(name, px):
    path = f'{A}/fonts/{name}' + ('.ttf' if name == 'Star4000 Large' else '.woff')
    return ImageFont.truetype(path, px * S), ImageFont.truetype(path, px)


def width(s, name, px):
    small = font(name, px)[1]
    return sum(rnd(small.getlength(c)) for c in s) * S  # o navegador arredonda o avanco de cada letra


@functools.lru_cache(16)  # basta para os textos que se repetem de um quadro para o outro; mais que isso so gasta RAM
def masks(s, name, px, bold, fx):
    """Letras e sombra prontas para colar; fx = fracao de pixel da posicao x. Nao altere as imagens devolvidas."""
    big, small = font(name, px)
    pad = 8
    asc = big.getmetrics()[0]
    m = Image.new('L', (int(width(s, name, px)) + 2 * pad + 12, asc + big.getmetrics()[1] + 2 * pad))
    d = ImageDraw.Draw(m)
    for c in s:
        d.text((pad + fx, pad + asc), c, 255, big, anchor='ls')
        fx += rnd(small.getlength(c)) * S
    if bold:
        m = ImageChops.lighter(m, ImageChops.lighter(ImageChops.offset(m, 1, 0), ImageChops.offset(m, 2, 0)))
    sh = m  # contorno de 2 px nas 8 direcoes (um eixo de cada vez) e sombra em (4, 4)
    for dx, dy in ((2, 0), (0, 2)):
        sh = ImageChops.lighter(sh, ImageChops.lighter(ImageChops.offset(sh, dx, dy), ImageChops.offset(sh, -dx, -dy)))
    return m, ImageChops.lighter(sh, ImageChops.offset(m, 4, 4))


def text(im, x, y, s, name='Star4000', px=32, color=WHITE, align='l', bold=False):
    """y = topo da caixa de texto; x = esquerda, centro ou direita conforme align."""
    s = str(s)
    w = width(s, name, px)
    x -= {'l': 0, 'c': w / 2, 'r': w}[align]
    m, sh = masks(s, name, px, bold, x - math.floor(x))
    pos = math.floor(x) - 8, math.floor(y) - 8
    im.paste((0, 0, 0), pos, sh)
    im.paste(color, pos, m)


@functools.lru_cache(24)
def gif(path, max_h=None):
    """Quadros RGBA ja na escala da tela, e a duracao de cada um em segundos."""
    g = Image.open(f'{A}/{path}')
    k = S * (min(1, max_h / g.height) if max_h else 1)
    size, frames, dur = (rnd(g.width * k), rnd(g.height * k)), [], []
    for i in range(getattr(g, 'n_frames', 1)):
        g.seek(i)
        frames.append(g.convert('RGBA').resize(size, Image.BILINEAR))
        dur.append(max(g.info.get('duration', 100), 20) / 1000)
    return frames, dur


class Sprite:
    def __init__(self, path, cx, y, max_h=None):
        self.f, self.d = gif(path, max_h)
        self.pos, self.total = (rnd(cx - self.f[0].width / 2), rnd(y)), sum(self.d)

    def index(self, t):
        t %= self.total
        for i, d in enumerate(self.d):
            t -= d
            if t < 0:
                return i
        return 0

    def draw(self, im, i, dy=0):
        im.paste(self.f[i], (self.pos[0], self.pos[1] + dy), self.f[i])


@functools.lru_cache(2)
def plate(name):
    return Image.open(f'{A}/plates/{name}.png').convert('RGB')


def big_icon(code, day=None):
    n = BIG.get(code, 'CC_Clear1')
    if day is False and code in (0, 1, 2):
        n = {'CC_Clear1': 'CC_Clear0', 'CC_PartlyCloudy1': 'CC_PartlyCloudy0'}[n]
    return f'icons/{n}.gif'


class Screen:
    seconds, clock, ticker = 9, True, True

    def __init__(self, data):
        self.data, self.sprites = data, []
        self.im = plate(self.plate).copy()
        self.build()

    def build(self): ...
    def state(self, t): return tuple(s.index(t) for s in self.sprites)

    def paint(self, im, st):
        for s, i in zip(self.sprites, st):
            s.draw(im, i)


class Current(Screen):
    plate = 'current-weather'

    def build(self):
        d, im = current(self.data), self.im
        text(im, 447.4, 149.9, d['temp'] + '°', 'Star4000 Large', align='c')
        text(im, 447.4, 208.3, d['cond'], 'Star4000 Extended', align='c')
        self.wind = f"{d['dir']} {rnd(d['wind'])}km/h"
        if d['gust'] > 0:
            text(im, 263.8, 484.1, f"Rajadas {rnd(d['gust'])}km/h", 'Star4000 Extended')
        text(im, 641.5, 149.9, CITY, 'Star4000 Large', 21.3333, YELLOW, bold=True)
        press = num(d['press']) + 'hPa'
        for i, v in enumerate((f"{d['hum']}%", num(d['dew']) + '°', 'Ilimitado' if not d['ceil'] else num(d['ceil']) + 'km',
                               num(d['vis']) + 'km', press, f"{d['cloud']}%", d['uv'])):
            arrow = i == 4 and d['trend']
            text(im, 1008.7 - (21 if arrow else 0), 202.3 + 55.47 * i, v, 'Star4000 Large', 21.3333, align='r', bold=True)
        if d['trend']:
            a = Image.open(f'{A}/icons/pressure-arrow.png').convert('RGBA').resize((21, 32), Image.BILINEAR)
            if d['trend'] < 0:
                a = a.transpose(Image.FLIP_TOP_BOTTOM)
            im.paste(a, (988, 424), a)
        self.sprites = [Sprite(big_icon(d['code'], d['day']), 447.4, 263.8)]

    def paint(self, im, st):  # o texto do vento passa por cima do icone
        super().paint(im, st)
        text(im, 263.8, 413.7, 'Vento:', 'Star4000 Extended')
        text(im, 640, 413.7, self.wind, 'Star4000 Extended', align='r')


class Observations(Screen):
    plate = 'latest-observations'

    def build(self):
        for i, (n, o) in enumerate(self.data.obs):
            y = 161.9 + 59.95 * i
            text(self.im, 256.3, y, n)
            text(self.im, 646, y, rnd(o['temperature_2m']), align='r')
            text(self.im, 676, y, SHORT.get(o['weather_code'], '')[:9])
            text(self.im, 1019, y, wind(o['wind_speed_10m'], o['wind_direction_10m']), align='r')


class Hourly(Screen):
    plate, seconds = 'hourly', 36
    TOP, BOTTOM, ROW, SPAN = 165, 599, 72 * S, 1650  # SPAN: rolagem total, em pixels logicos

    def build(self):
        rows = self.data.upcoming(28)
        full = rnd((10 + 72 * len(rows)) * S)
        self.max = min(self.SPAN * S, full - (self.BOTTOM - self.TOP))
        g = Image.new('RGB', (1, full))
        a, b, p = (0, 16, 64), (16, 32, 128), 338 * S
        for y in range(full):
            q = (full - y) % p / S
            k = q / 136 if q < 136 else 1 if q < 202 else (338 - q) / 136
            g.putpixel((0, y), tuple(rnd(i + (j - i) * k) for i, j in zip(a, b)))
        self.long = g.resize((959, full))
        for i, h in enumerate(rows):
            y, X = 18 * S + self.ROW * i, lambda v: v * S
            t, f = rnd(h['temperature_2m']), rnd(h['apparent_temperature'])
            put = lambda x, s, al='l': text(self.long, x, y, s, 'Star4000 Large', color=YELLOW, align=al)
            put(X(25), f"{DIAS[h['t'].weekday()][:3]} {h['t']:%H}h")
            put(X(407), t, 'r')
            if t != f:
                put(X(477), f, 'r')
            put(X(605), wind(h['wind_speed_10m'], h['wind_direction_10m']), 'r')
            n = SMALL.get(h['weather_code'], 'Fog')
            n = n if isinstance(n, str) else n[0 if h['is_day'] else 1]
            self.sprites.append(Sprite(f'icons/r/{n}.gif', X(290), 10 * S + self.ROW * i))

    def state(self, t):
        off = int(min(max(0, (t - 3) * 50 * S), self.max))
        vis = range(max(0, int((off - 10 * S) / self.ROW)), min(len(self.sprites), int((off + self.BOTTOM - self.TOP) / self.ROW) + 1))
        return off, tuple((i, self.sprites[i].index(t)) for i in vis)

    def paint(self, im, st):
        off, vis = st
        v = self.long.crop((0, off, 959, off + self.BOTTOM - self.TOP))
        for i, k in vis:
            self.sprites[i].draw(v, k, -off)
        im.paste(v, (161, self.TOP))


class Graph(Screen):
    plate, clock = 'hourly-graph', False

    def build(self):
        rows, im = self.data.upcoming(25), self.im
        X, Y, GW, GH = 235.3, 134.9, 532, 285
        temps = [r['temperature_2m'] for r in rows]
        lo, hi = min(temps), max(temps)
        k = 3
        layer = Image.new('RGBA', (GW * k, GH * k))
        d = ImageDraw.Draw(layer)
        pct = lambda v: 275 - 265 * v / 100
        tmp = lambda v: 275 - 265 * (v - lo) / ((hi - lo) or 1)
        for vals, f, col in (([r['cloud_cover'] or 0 for r in rows], pct, (211, 211, 211)),
                             ([r['precipitation_probability'] or 0 for r in rows], pct, (0, 255, 255)), (temps, tmp, (255, 0, 0))):
            pts = [((i * GW / (len(rows) - 1)) * k, f(v) * k) for i, v in enumerate(vals)]
            d.line([(x, y + 2 * k) for x, y in pts], (0, 0, 0), 5 * k, 'curve')
            d.line(pts, col, 3 * k, 'curve')
        layer = layer.resize((rnd(GW * S), rnd(GH * S)), Image.LANCZOS)
        im.paste(layer, (rnd(X), rnd(Y)), layer)
        for y, v in ((112.4, hi), (322.2, (lo + hi) / 2), (506.6, lo)):
            text(im, 235.3, y, f'{rnd(v)}°', 'Star4000 Small', color=YELLOW, align='r')
        for i in range(5):
            r = rows[min(i * 6, len(rows) - 1)]
            text(im, 235.3 + 199.35 * i, 547.1, f"{r['t']:%H}", 'Star4000 Small', color=YELLOW, align='c')


class Extended(Screen):
    plate, first = 'extended-forecast', 0

    def build(self):
        days = [d for d in self.data.fc['days'] if d['time'] >= now().date().isoformat()][self.first:self.first + 3]
        for i, d in enumerate(days):
            cx, im = 347 + 292.3 * i, self.im
            codes = [h['weather_code'] for h in self.data.fc['hours'] if h['time'].startswith(d['time'])]
            code = max(sorted(set(codes)), key=codes.count) if codes else 0
            text(im, cx, 166.4, DIAS[dt.date.fromisoformat(d['time']).weekday()].split('-')[0].upper(), color=YELLOW, align='c')
            lines = ['']
            for w in PT.get(code, '').split():
                if lines[-1] and width(lines[-1] + ' ' + w, 'Star4000', 32) > 232:
                    lines.append(w)
                else:
                    lines[-1] = (lines[-1] + ' ' + w).strip()
            for n, l in enumerate(lines[:2]):
                text(im, cx, 349.2 + 55.5 * n, l, align='c')
            text(im, cx - 65.1, 529.1, rnd(d['temperature_2m_min']), 'Star4000 Large', align='c')
            text(im, cx + 59.6, 529.1, rnd(d['temperature_2m_max']), 'Star4000 Large', align='c')
            self.sprites.append(Sprite(big_icon(code), cx, 221.8, 75))


class Extended2(Extended):
    first = 3


class Almanac(Screen):
    plate = 'almanac'

    def build(self):
        im, today = self.im, now().date()
        for i, d in enumerate([d for d in self.data.fc['days'] if d['time'] >= today.isoformat()][:2]):
            r = 788.4 + 299.8 * i
            text(im, r - 15, 127.4, DIAS[dt.date.fromisoformat(d['time']).weekday()], color=YELLOW, align='r')
            text(im, r, 175.4, d['sunrise'][-5:], align='r')
            text(im, r, 223.3, d['sunset'][-5:], align='r')
        for i, (nome, img, t) in enumerate(moons()):
            cx = 347.7 + 194.85 * i
            # nomes compridos nao cabem lado a lado; ficam um pouco menores
            text(im, cx, 341.7, nome, px=32 if len(nome) < 9 else 28, align='c')
            text(im, cx, 535.1, f'{t.day} {MES[t.month - 1]}', align='c')
            m = Image.open(f'{A}/moon/{img}.gif').convert('RGBA').resize((150, 141), Image.BILINEAR)
            im.paste(m, (rnd(cx - 72.4), 397), m)


class Radar(Screen):
    plate, seconds, clock, ticker = 'radar', 19.5, False, False

    def build(self):
        self.frames = list(self.data.radar)
        self.seconds = .5 * 3 * len(self.frames)
        self.last = None
        self.im.paste(Image.open(io.BytesIO(self.data.map)), (MX, MY))
        text(self.im, 1112, 690, 'Mapa: Esri  Radar: RainViewer', px=11, align='r')
        d = current(self.data)
        self.marker = (d['temp'], big_icon(d['code'], None))
        self.sprites = [Sprite(self.marker[1], 641, 398.7, 40)]

    def state(self, t):
        return int(t / .5) % len(self.frames), self.sprites[0].index(t)

    def paint(self, im, st):
        i, k = st
        ts, png = self.frames[i]
        if self.last != i:
            self.over, self.last = Image.open(io.BytesIO(png)).convert('RGBA'), i
        im.paste(self.over, (MX, MY), self.over)
        text(im, 850, 119.9, f'PASSADO: {dt.datetime.fromtimestamp(ts, TZ):%H:%M}', 'Star4000 Small', align='c')
        text(im, 550.1, 361.2, CITY, px=24)
        text(im, 550.1, 397.2, self.marker[0], px=36, color=YELLOW)
        self.sprites[0].draw(im, k)


class Air(Screen):
    plate = 'aqi-forecast'

    def build(self):
        im, v, y = self.im, self.data.aqi, 316
        text(im, X0 + 27 * S, y, CITY, px=29.333)
        text(im, X0 + 296 * S, y, v, px=29.333, align='r')
        w = 0
        for (a, p), (b, q) in zip(SCALE, SCALE[1:]):
            if a <= min(v, 500) <= b:
                w = p + (min(v, 500) - a) / (b - a) * (q - p)
                break
        w = max(w, 10)
        bar = Image.new('RGBA', (900, 72))
        d = ImageDraw.Draw(bar)
        P = lambda pts: [(x * 3, yy * 3) for x, yy in pts]
        light, dark = (218, 214, 212), (4, 8, 2)
        d.polygon(P([(0, 0), (4, 4), (4, 20), (0, 24)]), light)
        d.polygon(P([(w, 0), (w - 4, 4), (w - 4, 20), (w, 24)]), dark)
        d.polygon(P([(4, 4), (w - 4, 4), (w, 0), (0, 0)]), light)
        d.polygon(P([(0, 24), (w, 24), (w - 4, 20), (4, 20)]), dark)
        d.rectangle(P([(4, 4), (w - 4, 20)]), (157, 170, 163))
        bar = bar.resize((rnd(300 * S), rnd(24 * S)), Image.LANCZOS)
        im.paste(bar, (rnd(X0 + 323 * S), rnd(y + 6 * S)), bar)


SCALE = [(0, 0), (50, 60), (100, 120), (150, 180), (200, 220), (300, 300), (500, 300)]


def current(data):
    t = now()
    h = min(data.fc['hours'], key=lambda x: abs(x['t'] - t))
    p = min(data.fc['hours'], key=lambda x: abs(x['t'] - t + dt.timedelta(hours=3)))
    diff = (h['pressure_msl'] or 0) - (p['pressure_msl'] or 0)
    return {'temp': str(rnd(h['temperature_2m'])), 'cond': PT.get(h['weather_code'], ''), 'code': h['weather_code'],
            'day': 6 <= t.hour < 18, 'dir': nsew(h['wind_direction_10m']), 'wind': h['wind_speed_10m'], 'gust': h['wind_gusts_10m'] or 0,
            'hum': h['relative_humidity_2m'], 'dew': h['dew_point_2m'], 'press': h['pressure_msl'],
            'ceil': max(0, rnd((h['temperature_2m'] - h['dew_point_2m']) * 6.8) / 100), 'vis': rnd((h['visibility'] or 0) / 10) / 100,
            'cloud': h['cloud_cover'] or 0, 'uv': rnd(h['uv_index'] or 0), 'trend': (diff > .5) - (diff < -.5)}


def ticker_items(data):
    d = current(data)
    v = f"Vento: {d['dir']} {num(d['wind'])} km/h" if d['wind'] > 0 else 'Vento: Calmo'
    if d['gust'] > 0:
        v += f"   Rajadas {num(d['gust'])}"
    return [f'Condições em {CITY}', f"Condição: {d['cond']}", f"Temp: {d['temp']}°C",
            f"Umidade: {d['hum']}%   Orvalho: {num(d['dew'])}°C", f"Pressão: {num(d['press'])} hPa", v,
            f"Visib.: {num(d['vis'])} km   Teto: " + (f"{num(d['ceil'])} km" if d['ceil'] else 'Ilimitado')]


class Show:
    ORDER = [(Current, 'fc'), (Observations, 'obs'), (Hourly, 'fc'), (Graph, 'fc'), (Extended, 'fc'), (Extended2, 'fc'),
             (Almanac, 'fc'), (Radar, 'radar'), (Air, 'aqi')]

    def __init__(self, data):
        self.data, self.i, self.screen, self.key, self.buf = data, -1, None, None, None
        line = Image.new('1', (1, H))
        for y in range(H):  # linhas de varredura: 10% mais escuro em metade das linhas
            line.putpixel((0, y), (y / S) % 2 >= 1)
        self.light = line.resize((W, H))  # mascara das linhas que nao escurecem
        self.dark = [v * 230 // 255 for v in range(256)] * 3

    def next(self, t):
        for _ in self.ORDER:
            self.i = (self.i + 1) % len(self.ORDER)
            cls, need = self.ORDER[self.i]
            if getattr(self.data, need) is None or (cls is Radar and self.data.fc is None):
                continue
            try:
                self.screen, self.t0 = cls(self.data), t
                return
            except Exception as e:
                log(f'tela {cls.__name__} pulada: {e!r}')
        self.screen = None

    def frame(self, t):
        """Devolve o quadro em RGBX (4 bytes por pixel, como a GPU recebe); so redesenha quando algo na tela mudou."""
        if self.screen is None or t - self.t0 >= self.screen.seconds:
            self.next(t)
        n, s = now(), self.screen
        if s is None:
            key = ('espera', n.second)
            if key != self.key:
                im = Image.new('RGB', (W, H), (32, 0, 87))
                text(im, W / 2, 300, 'Carregando dados do tempo' + '.' * (n.second % 4), color=YELLOW, align='c')
                self.key, self.image, self.buf = key, im, im.tobytes('raw', 'RGBX')
            return self.buf
        st = s.state(t - self.t0)
        tick = (int(t / 4), min(3, int(t % 4 * FPS) + 1)) if s.ticker and self.data.fc else None
        key = (self.i, self.t0, st, n.strftime('%H%M%S') if s.clock else 0, tick)
        if key == self.key:
            return self.buf
        im = s.im.copy()
        s.paint(im, st)
        if s.clock and s.plate != 'aqi-forecast':
            text(im, 1037.2, 45, f'{n:%H:%M:%S}', 'Star4000 Small', align='r')
            text(im, 1037.2, 77.9, f'{DIAS[n.weekday()][:3]} {MES[n.month - 1]} {n.day:2d}'.upper(), 'Star4000 Small', align='r')
        if tick:
            items = ticker_items(self.data)
            msg = items[tick[0] % len(items)]
            if tick[1] < 3:  # o texto entra da esquerda para a direita em 0,2 s
                full = im.copy()
                text(full, 242.8, 614.5, msg)
                box = (0, 605, 242 + int(width(msg, 'Star4000', 32) * tick[1] / 3), 700)
                im.paste(full.crop(box), box)
            else:
                text(im, 242.8, 614.5, msg)
        out = im.point(self.dark)  # tabela + mascara: mesmos pixels de ImageChops.multiply, com menos CPU
        out.paste(im, (0, 0), self.light)
        self.key, self.image, self.buf = key, out, out.tobytes('raw', 'RGBX')
        return self.buf


# ---------------------------------------------------------------- transmissao
def ffmpeg():
    songs = sorted(f'{MUSIC}/{f}' for f in os.listdir(MUSIC) if f.endswith('.mp3')) if os.path.isdir(MUSIC) else []
    if songs:
        with open('/tmp/playlist.txt', 'w') as f:  # lista longa em vez de -stream_loop, que estragava os tempos do audio
            f.write('ffconcat version 1.0\n')
            for _ in range(300):
                random.shuffle(songs)
                f.writelines("file '" + s.replace("'", "'\\''") + "'\n" for s in songs)
        audio = ['-re', '-f', 'concat', '-safe', '0', '-i', '/tmp/playlist.txt']
    else:
        audio = ['-re', '-f', 'lavfi', '-i', 'anullsrc=channel_layout=stereo:sample_rate=48000']
    va = ['-init_hw_device', 'vaapi=va:/dev/dri/renderD128', '-filter_hw_device', 'va']
    # RGB -> NV12 na GPU (bem mais leve); se o driver nao souber converter, na CPU; sem VAAPI, libx264.
    # O Mesa converte sempre em BT.709, por isso a matriz e pedida e marcada no video.
    gpu = 'hwupload,scale_vaapi=format=nv12:out_range=tv:out_color_matrix=bt709:out_color_primaries=bt709:out_color_transfer=bt709'
    vf = next((f for f in (gpu, 'format=nv12,hwupload') if os.path.exists('/dev/dri/renderD128') and subprocess.run(
        ['ffmpeg', '-v', 'error', *va, '-f', 'lavfi', '-i', 'testsrc=s=320x240:d=0.2', '-vf', f'format=rgb0,{f}', '-c:v', 'h264_vaapi',
         '-f', 'null', '-'], stderr=subprocess.DEVNULL).returncode == 0), None)
    enc = ['-vf', vf, '-c:v', 'h264_vaapi', '-rc_mode', 'CBR'] if vf else \
          ['-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p']
    log('codificador:', 'h264_vaapi' if vf else 'libx264', '(cor na GPU)' if vf == gpu else '(cor na CPU)')
    return subprocess.Popen(
        ['ffmpeg', '-hide_banner', '-loglevel', 'warning', '-nostdin', *(va if vf else []),
         '-thread_queue_size', '8', '-f', 'rawvideo', '-pix_fmt', 'rgb0', '-video_size', f'{W}x{H}', '-framerate', str(FPS), '-i', 'pipe:0',
         '-thread_queue_size', '64', *audio, '-map', '0:v', '-map', '1:a', *enc, '-b:v', '2500k', '-maxrate', '2500k', '-bufsize', '5000k',
         '-g', str(FPS * 2), '-af', 'aresample=48000:async=1000', '-c:a', 'aac', '-b:a', '128k', '-ac', '2',
         '-f', 'hls', '-hls_time', '2', '-hls_list_size', '10', '-hls_flags', 'delete_segments+omit_endlist+independent_segments',
         f'{OUT}/stream.m3u8'], stdin=subprocess.PIPE)


class Web(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.m3u8': 'application/vnd.apple.mpegurl', '.ts': 'video/mp2t'}
    def __init__(self, *a, **k): super().__init__(*a, directory=OUT, **k)
    def log_message(self, *a): ...


def guide(show):
    """Guia (XMLTV/M3U) e miniatura, a cada 10 minutos."""
    while True:
        try:
            sys.argv = ['guide.py', OUT]
            runpy.run_path(os.path.join(os.path.dirname(A), 'guide.py'))
            if getattr(show, 'image', None):
                show.image.resize((960, 540)).save(f'{OUT}/thumb.tmp.jpg', quality=85)
                os.replace(f'{OUT}/thumb.tmp.jpg', f'{OUT}/thumb.jpg')
        except Exception as e:
            log(f'guia: {e!r}')
        time.sleep(600 if getattr(show, 'image', None) else 15)


def main():
    for f in os.listdir(OUT):
        os.remove(f'{OUT}/{f}')
    shutil.copy('/logo.png' if os.path.exists('/logo.png') else f'{A}/logo.png', f'{OUT}/logo.png')
    data = Data()
    show = Show(data)
    for fn, a in ((data.loop, ()), (guide, (show,)), (ThreadingHTTPServer(('', PORT), Web).serve_forever, ())):
        threading.Thread(target=fn, args=a, daemon=True).start()
    ff = ffmpeg()
    start, n = time.monotonic(), 0
    while ff.poll() is None:
        try:
            ff.stdin.write(show.frame(n / FPS))
        except BrokenPipeError:
            break
        n += 1
        time.sleep(max(0, start + n / FPS - time.monotonic()))
    log('ffmpeg terminou; saindo para o Docker reiniciar')
    ff.kill()
    sys.exit(1)


if __name__ == '__main__':
    main()
