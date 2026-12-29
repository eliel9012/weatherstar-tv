# weatherstar-tv

Um canal de TV do tempo no estilo **WeatherStar 4000**, em português, transmitido em HLS para Jellyfin, VLC ou qualquer player.
**Sem navegador:** um único processo Python desenha os quadros e o ffmpeg codifica.

![Condições atuais](docs/condicoes.png)

## Por que existe

O jeito comum de transformar o [ws4kp](https://github.com/netbymatt/ws4kp) em canal é abrir a página num Chromium invisível e filmar a tela.
Funciona, mas mantém um navegador inteiro ligado 24 horas. Aqui as mesmas telas são desenhadas direto com Pillow.

Medido na mesma máquina (Ryzen 9 PRO 8945HS, 720p a 15 qps, VAAPI):

| | Chromium + Xvfb | weatherstar-tv |
|---|---|---|
| RAM | 0,3 GB ao iniciar, 1,8 GB após 41 h | cerca de 120 MB |
| CPU (de um núcleo) | 28% | 20% na tela com rolagem, a mais pesada |
| VRAM do ffmpeg | 25 MB | 18 MB |

O valor de 120 MB foi medido nos primeiros minutos, não depois de dias no ar.

## Telas

| | |
|---|---|
| ![Observações](docs/observacoes.png) | ![Previsão horária](docs/horaria.png) |
| ![Gráfico](docs/grafico.png) | ![Previsão estendida](docs/estendida.png) |
| ![Almanaque](docs/almanaque.png) | ![Radar](docs/radar.png) |
| ![Qualidade do ar](docs/ar.png) | |

## Como usar

```sh
git clone https://github.com/eliel9012/weatherstar-tv
cd weatherstar-tv
# ajuste cidade e coordenadas em docker-compose.yml
docker compose up -d --build
```

- Vídeo: `http://localhost:8097/stream.m3u8`
- Lista M3U: `http://localhost:8097/channel.m3u`
- Guia XMLTV: `http://localhost:8097/xmltv.xml`

**Jellyfin:** em *TV ao vivo*, adicione um sintonizador M3U com o `channel.m3u` e um guia XMLTV com o `xmltv.xml`.
Ajuste `PUBLIC_BASE` para um endereço que o Jellyfin alcance.

**Música:** ponha arquivos `.mp3` em `music/`. Eles tocam em ordem aleatória; sem nenhum, o canal fica mudo. O repositório não inclui músicas.

## Configuração

| Variável | Padrão | O que é |
|---|---|---|
| `CITY`, `LAT`, `LON` | São Paulo | cidade principal |
| `CITIES` | 7 cidades paulistas | tela de observações: `Nome,lat,lon;Nome,lat,lon` (até 7) |
| `TZ` | `America/Sao_Paulo` | fuso horário |
| `PUBLIC_BASE` | `http://localhost:8097` | endereço usado na M3U e no guia |
| `CHANNEL_NAME`, `CHANNEL_NUMBER`, `CHANNEL_ID` | `WeatherStar <cidade>`, `7`, `weatherstar.tv` | identificação do canal |
| `FPS` | `15` | quadros por segundo |
| `HTTP_PORT` | `8097` | porta |

Sem GPU VAAPI, ele passa sozinho para `libx264`, com mais uso de CPU.

## Como funciona

- Os fundos fixos (`assets/plates`) foram extraídos uma vez das telas do ws4kp-international. No ar só se desenha o que muda.
- Um quadro só é refeito quando algo na tela muda; nos demais, o mesmo buffer é reenviado.
- Os dados são buscados em segundo plano (previsão a cada 15 min, radar a cada 10). Se uma fonte falhar, fica o último dado bom.
- O índice de qualidade do ar é o US AQI médio do dia.

## Créditos

- [ws4kp](https://github.com/netbymatt/ws4kp), de Matt Walsh, e [ws4kp-international](https://github.com/mwood77/ws4kp-international), de mwood77: desenho das telas, ícones e fontes (MIT)
- Dados: [Open-Meteo](https://open-meteo.com/) · Radar: [RainViewer](https://www.rainviewer.com/) · Mapa: Esri World Ocean Base

Projeto de fã, sem vínculo com The Weather Channel ou NOAA. As marcas são de seus donos. Confira os termos de uso de cada serviço de dados antes de uso comercial.
O código é [MIT](LICENSE).
