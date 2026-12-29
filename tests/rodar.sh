#!/bin/sh
# Uso: tests/rodar.sh [teste|bench|gravar]   (roda dentro da imagem, com as mesmas bibliotecas do canal)
set -e
cd "$(dirname "$0")/.."
IMG=${IMG:-weatherstar-tv-teste}
[ -n "$SEM_BUILD" ] || docker build -q -t "$IMG" . >/dev/null
case ${1:-teste} in
  teste) c="tests/test_quadros.py" ;;
  bench) c="tests/bench.py" ;;
  gravar) c="tests/test_quadros.py --gravar" ;;
  *) echo "uso: $0 [teste|bench|gravar]"; exit 2 ;;
esac
exec docker run --rm --network none -v "$PWD:/src" -w /src "$IMG" python3 $c
