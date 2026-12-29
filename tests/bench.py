"""CPU do renderizador por ciclo (mediana de 5) e RAM. Rode via tests/rodar.sh bench"""
import time
rss = lambda: int(open('/proc/self/statm').read().split()[1]) * 4 / 1024
from ciclo import ciclo, dados, tv

d = dados()
ciclo(tv.Show(d))
tempos = []
for _ in range(5):
    s, c = tv.Show(d), time.process_time()
    ciclo(s)
    tempos.append(time.process_time() - c)
tempos.sort()
print(f'CPU por ciclo: mediana {tempos[2]:.3f} s (min {tempos[0]:.3f}, max {tempos[4]:.3f}) = {tempos[2] / 118.5 * 100:.2f}% de um nucleo')
print(f'RSS ao fim: {rss():.0f} MiB')
