"""Um ciclo completo do canal com dados e relogio congelados, sem rede e sem ffmpeg."""
import datetime as dt, hashlib, io, json, os, sys
for k in ('CITY', 'LAT', 'LON', 'CITIES', 'TZ', 'FPS'):  # sempre a configuracao padrao
    os.environ.pop(k, None)
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get('APP', os.path.dirname(AQUI)))
import tv
from PIL import Image, ImageDraw

FALSO = {'api.open-meteo.com/v1/forecast?latitude=-23.5475&': 'previsao', 'api.open-meteo.com/v1/forecast': 'observacoes',
         'air-quality-api': 'ar', 'rainviewer.com/public': 'radar'}
clock = [0.0]


def fake_get(url, raw=False):
    """Respostas gravadas; mapa e radar sao desenhos sinteticos, mas deterministicos."""
    if raw:
        n = sum(url.encode())
        im = Image.new('RGBA', (256, 256), (0, 0, 0, 0) if 'rainviewer' in url else (200, 210 + n % 40, 220, 255))
        d = ImageDraw.Draw(im)
        for i in range(4):
            x, y = (n * (i + 3)) % 200, (n * (i + 7)) % 200
            d.ellipse((x, y, x + 50, y + 40), (n % 256, 80 * i % 256, 200, 255 if i % 2 else 120))
        b = io.BytesIO()
        im.save(b, 'PNG')
        return b.getvalue()
    for k, v in FALSO.items():
        if k in url:
            with open(f'{AQUI}/dados/{v}.json') as f:
                return json.load(f)
    raise ValueError(url)


with open(f'{AQUI}/dados/agora.txt') as f:
    T0 = dt.datetime.fromisoformat(f.read().strip())
tv.now = lambda: T0 + dt.timedelta(seconds=clock[0])
tv.Data.get = staticmethod(fake_get)


def dados():
    d = tv.Data()
    for f in (d.forecast, d.observations, d.air, d.rain):
        f()
    return d


def ciclo(show, cada=None, segundos=118.5, inicio=0.0):
    """Percorre um ciclo. cada(show, tela, t, novo) e chamada a cada quadro."""
    ultimo = None
    for i in range(int(segundos * tv.FPS)):
        clock[0] = t = inicio + i / tv.FPS
        buf = show.frame(t)
        if cada:
            cada(show, type(show.screen).__name__, t, buf is not ultimo)
        ultimo = buf


def assinaturas():
    """sha256 dos pixels RGB, por tela. Todos os quadros contam, inclusive os repetidos."""
    r, memo = {}, [None, b'']
    def cada(show, tela, t, novo):
        if show.image is not memo[0]:
            memo[:] = show.image, hashlib.sha256(show.image.convert('RGB').tobytes()).digest()
        r.setdefault(tela, hashlib.sha256()).update(memo[1])
    ciclo(tv.Show(dados()), cada)
    return {k: v.hexdigest() for k, v in r.items()}
