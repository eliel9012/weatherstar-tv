"""Compara cada quadro de um ciclo com a referencia. Regravar: python3 tests/test_quadros.py --gravar"""
import json, sys, unittest
from ciclo import AQUI, assinaturas, dados, tv

REF = f'{AQUI}/dados/referencia.json'


class Quadros(unittest.TestCase):
    def test_pixels_identicos(self):
        with open(REF) as f:
            ref = json.load(f)
        novo = assinaturas()
        self.assertEqual(list(ref), list(novo), 'ordem ou conjunto de telas mudou')
        self.assertEqual([k for k in ref if ref[k] != novo[k]], [], 'telas com pixels diferentes')

    def test_dados(self):
        d = dados()
        self.assertEqual((len(d.radar), len(d.obs), len(d.fc['days'])), (13, 7, 7))
        self.assertEqual(len(tv.moons()), 4)

    def test_sem_dados_mostra_espera(self):
        s = tv.Show(tv.Data())
        self.assertTrue(s.frame(0))
        self.assertIsNone(s.screen)

    def test_fonte_ausente_pula_tela(self):
        d = dados()
        d.radar = d.aqi = None
        s, vistas = tv.Show(d), set()
        for t in range(0, 300):
            s.frame(t)
            vistas.add(type(s.screen).__name__)
        self.assertFalse(vistas & {'Radar', 'Air'})
        self.assertIn('Almanac', vistas)


if __name__ == '__main__':
    if '--gravar' in sys.argv:
        with open(REF, 'w') as f:
            json.dump(assinaturas(), f, indent=1)
    else:
        unittest.main()
