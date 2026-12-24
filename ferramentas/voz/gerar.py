"""Passo 2: grava em voz/ um MP3 para cada frase de frases.json que ainda não tem áudio.

Voz: Kokoro-82M (licença Apache 2.0), feminina pf_dora para a coruja e pm_alex, mais aguda, para a raposa.
Precisa de: pip install onnxruntime numpy piper-tts ; ffmpeg ; e o modelo em
https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_0.tar.bz2
Uso: KOKORO=<pasta do modelo> python3 ferramentas/voz/gerar.py
"""
import hashlib, json, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, '..', '..', 'voz')
MODELO = os.environ.get('KOKORO', 'kokoro')
VERSAO = '1'  # mude para gravar tudo de novo
HZ = 24000
CORUJA, RAPOSA = 42, 43
# palavras que a voz lê errado -> como escrever para ela ler certo
DIZER = json.load(open(os.path.join(AQUI, 'pronuncia.json'), encoding='utf8'))
# sons que esta voz erra, na escrita fonética do espeak -> como ela acerta (conferido com reconhecimento de voz)
SONS = (('tʃ', 'ʧ'), ('dʒ', 'ʤ'), ('g', 'ɡ'),
        ('mˈũɪ̃t', 'mˈuint'),  # muito
        ('ʎ', 'li'),  # folha, abelha
        ('ʲ', ''),  # violão
        ('eɪm', 'eɪŋ'),  # bem
        ('x', 'ʁ'))  # raio, carro
est = {}


def abre():
    import onnxruntime as ort
    from piper.phonemize_espeak import EspeakPhonemizer
    o = ort.SessionOptions()
    o.intra_op_num_threads = 1
    est['s'] = ort.InferenceSession(f'{MODELO}/model.onnx', o)
    est['p'] = EspeakPhonemizer()
    est['v'] = np.fromfile(f'{MODELO}/voices.bin', np.float32).reshape(54, 510, 1, 256)
    est['t'] = {}
    for l in open(f'{MODELO}/tokens.txt', encoding='utf8'):
        a, b = l.rstrip('\n').rsplit(' ', 1)
        est['t'][a or ' '] = int(b)


def fonemas(texto):
    for a, b in DIZER.items():
        texto = texto.replace(a, b)
    s = ' '.join(''.join(x) for x in est['p'].phonemize('pt-br', texto))
    for a, b in SONS:
        s = s.replace(a, b)
    return s


def fala(s, voz, vel):
    ids = [est['t'][c] for c in s if c in est['t']]
    e = [i.name for i in est['s'].get_inputs()]
    return est['s'].run(None, {
        e[0]: np.array([[0, *ids, 0]], np.int64),
        e[1]: est['v'][voz, min(len(ids), 509)],
        e[2]: np.array([vel], np.float32)})[0].ravel()


def apara(x):
    """Tira o silêncio das pontas e deixa um respiro curto: a TV pode cortar o começo do som."""
    alto = np.where(np.abs(x) > .012)[0]
    x = x[max(0, alto[0] - 700):alto[-1] + 1400].copy()
    x[:200] *= np.linspace(0, 1, 200)
    x[-600:] *= np.linspace(1, 0, 600)
    return np.concatenate([np.zeros(1400, np.float32), x, np.zeros(1000, np.float32)])


def grava(item):
    k, texto, nome = item
    rap = k.startswith('raposa|')
    # frases curtas mais devagar, para a criança entender
    x = apara(fala(fonemas(texto), RAPOSA if rap else CORUJA, .85 if len(texto) < 12 else .92))
    f = 'asetrate=28800,aresample=44100,atempo=0.87,' if rap else ''
    # volume igual em todas as frases e sem estourar
    rms = np.sqrt(np.mean(x[np.abs(x) > .02] ** 2))
    f += f'volume={.17 / rms:.3f},alimiter=limit=0.89:level=false'
    destino = os.path.join(SAIDA, nome + '.mp3')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(HZ), '-ac', '1', '-i', '-', '-af', f,
                    '-ar', '44100', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '48k', '-map_metadata', '-1', destino],
                   input=x.astype(np.float32).tobytes(), check=True)


def dura(nome):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                        os.path.join(SAIDA, nome + '.mp3')], capture_output=True, text=True, check=True)
    return round(float(r.stdout) * 1000)


def main():
    frases = json.load(open(os.path.join(AQUI, 'frases.json'), encoding='utf8'))
    abre()
    # o nome do arquivo muda junto com a pronúncia, para o navegador não usar o áudio antigo
    nomes = {x['k']: hashlib.sha1(f"{VERSAO}|{x['k']}|{fonemas(x['t'])}".encode()).hexdigest()[:10] for x in frases}
    falta = [(x['k'], x['t'], nomes[x['k']]) for x in frases
             if not os.path.exists(os.path.join(SAIDA, nomes[x['k']] + '.mp3'))]
    print(len(falta), 'para gravar', flush=True)
    with ProcessPoolExecutor(os.cpu_count(), initializer=abre) as p:
        for i, _ in enumerate(p.map(grava, falta), 1):
            if i % 100 == 0:
                print(i, flush=True)
    usados = {n + '.mp3' for n in nomes.values()}
    for f in os.listdir(SAIDA):
        if f.endswith('.mp3') and f not in usados:
            os.remove(os.path.join(SAIDA, f))
    with ProcessPoolExecutor(os.cpu_count()) as p:
        ms = dict(zip(nomes, p.map(dura, nomes.values(), chunksize=20)))
    with open(os.path.join(SAIDA, 'lista.js'), 'w', encoding='utf8') as f:
        f.write('/* gerado por ferramentas/voz/gerar.py: frase -> arquivo e duração em ms */\nwindow.VOZES={\n')
        f.write(',\n'.join(json.dumps(k, ensure_ascii=False) + f':["{n}",{ms[k]}]' for k, n in nomes.items()))
        f.write('\n};\n')
    print('pronto', len(nomes))


if __name__ == '__main__':
    sys.exit(main())
