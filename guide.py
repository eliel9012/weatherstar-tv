"""Writes channel.m3u and xmltv.xml for the WeatherStar channel into /hls."""
import datetime as dt
import os
import sys
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape

out = sys.argv[1]
host = os.environ.get("PUBLIC_BASE", "http://localhost:8097")
chid = os.environ.get("CHANNEL_ID", "weatherstar.tv")
city = os.environ.get("CITY", "São Paulo")
name = os.environ.get("CHANNEL_NAME", f"WeatherStar {city}")
chno = os.environ.get("CHANNEL_NUMBER", "7")
logo = f"{host}/logo.png"

with open(f"{out}/channel.m3u", "w") as f:
    f.write("#EXTM3U\n")
    f.write(f'#EXTINF:-1 tvg-id="{chid}" tvg-chno="{chno}" tvg-name="{name}" '
            f'tvg-logo="{logo}" group-title="Tempo",{name}\n')
    f.write(f"{host}/stream.m3u8\n")

tz = ZoneInfo(os.environ.get("TZ", "America/Sao_Paulo"))
start = dt.datetime.now(tz).replace(minute=0, second=0, microsecond=0) - dt.timedelta(hours=2)
fmt = "%Y%m%d%H%M%S %z"
progs = []
for i in range(24 * 4):
    s = start + dt.timedelta(hours=i)
    e = s + dt.timedelta(hours=1)
    progs.append(
        f'  <programme start="{s.strftime(fmt)}" stop="{e.strftime(fmt)}" channel="{chid}">\n'
        f'    <title lang="pt">Previsão do Tempo — {city}</title>\n'
        f'    <desc lang="pt">Condições atuais, previsão horária, estendida e radar para {city}, '
        f'no estilo WeatherStar 4000. Dados: Open-Meteo.</desc>\n'
        f'    <icon src="{host}/thumb.jpg?h={s.strftime("%Y%m%d%H")}"/>\n'
        f'    <category lang="en">News</category>\n'
        f'  </programme>\n')

with open(f"{out}/xmltv.tmp", "w") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv>\n')
    f.write(f'  <channel id="{chid}">\n    <display-name>{escape(name)}</display-name>\n'
            f'    <icon src="{logo}"/>\n  </channel>\n')
    f.writelines(progs)
    f.write("</tv>\n")
os.replace(f"{out}/xmltv.tmp", f"{out}/xmltv.xml")
