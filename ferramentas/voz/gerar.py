"""Passo 2: grava em voz/ um MP3 para cada frase de frases.json que ainda não tem áudio.

Voz: Supertonic 3 (modelo com licença OpenRAIL-M), masculina 5 para a coruja e feminina 1, mais aguda, para a raposa.
Cada frase é gravada até 5 vezes, e um reconhecedor de voz (Whisper) escolhe a tentativa mais bem entendida.
Precisa de: pip install sherpa-onnx numpy ; ffmpeg ; e, extraídos na mesma pasta, os modelos
https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2
https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-small.tar.bz2
Uso: MODELOS=<pasta dos modelos> python3 ferramentas/voz/gerar.py
"""
import difflib, hashlib, json, os, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(AQUI, '..', '..', 'voz')
MODELOS = os.environ.get('MODELOS', 'modelos')
VERSAO = 'st1'  # mude para gravar tudo de novo
CORUJA, RAPOSA = 5, 1
# trechos que a voz lê errado -> como escrever para ela ler certo
DIZER = json.load(open(os.path.join(AQUI, 'pronuncia.json'), encoding='utf8'))
UN = 'zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove'.split()
DZ = '0 0 vinte trinta quarenta cinquenta sessenta setenta oitenta noventa'.split()
est = {}


def numero(n):
    if n < 20:
        return UN[n]
    if n < 100:
        return DZ[n // 10] + (' e ' + UN[n % 10] if n % 10 else '')
    if n < 200:
        return 'cem' if n == 100 else 'cento e ' + numero(n - 100)
    return str(n)


def escrita(texto):
    for a, b in DIZER.items():
        texto = texto.replace(a, b)
    texto = re.sub(r'\b1 minuto', 'um minuto', texto)
    texto = re.sub(r'\b2 vezes', 'duas vezes', texto)
    return re.sub(r'\d+', lambda m: numero(int(m[0])), texto)


def abre():
    import sherpa_onnx as so
    d = os.path.join(MODELOS, 'sherpa-onnx-supertonic-3-tts-int8-2026-05-11', '')
    w = os.path.join(MODELOS, 'sherpa-onnx-whisper-small', 'small-')
    c = so.OfflineTtsSupertonicModelConfig(
        duration_predictor=d + 'duration_predictor.int8.onnx', text_encoder=d + 'text_encoder.int8.onnx',
        vector_estimator=d + 'vector_estimator.int8.onnx', vocoder=d + 'vocoder.int8.onnx',
        tts_json=d + 'tts.json', unicode_indexer=d + 'unicode_indexer.bin', voice_style=d + 'voice.bin')
    est['so'] = so
    est['t'] = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(supertonic=c, num_threads=1)))
    est['r'] = so.OfflineRecognizer.from_whisper(encoder=w + 'encoder.int8.onnx', decoder=w + 'decoder.int8.onnx',
                                                 tokens=w + 'tokens.txt', language='pt', num_threads=1)


def fala(texto, voz, vel):
    g = est['so'].GenerationConfig()
    g.sid, g.speed, g.num_steps, g.extra = voz, vel, 12, {'lang': 'pt'}
    a = est['t'].generate(texto, g)
    return np.array(a.samples, np.float32), a.sample_rate


def ouve(x, hz):
    s = est['r'].create_stream()
    s.accept_waveform(hz, np.concatenate([np.zeros(hz // 3, np.float32), x, np.zeros(hz // 2, np.float32)]))
    est['r'].decode_stream(s)
    return s.result.text.strip()


# palavra solta sai com sotaque: é gravada depois de uma frase brasileira, que é cortada na pausa
PUXA = ('Que bonito! ... ', 'Esta palavra é: ... ')


def solta(texto):
    return len(texto) < 16 and bool(re.fullmatch(r"[^.!?,:]+\.", texto))


def corta(x, hz):
    b = hz // 100
    alto = np.where([np.abs(x[i:i + b]).max() > .02 for i in range(0, len(x) - b, b)])[0]
    i = np.argmax(np.diff(alto))
    return x[(alto[i] + alto[i + 1]) // 2 * b:], alto[i + 1] - alto[i]


def limpo(t):
    t = re.sub(r'\d+', lambda m: ' ' + numero(int(m[0])) + ' ', t.lower())
    return ' '.join(re.sub(r'[^\w ]', ' ', t).split())


def apara(x):
    """Tira o silêncio das pontas e deixa um respiro curto: a TV pode cortar o começo do som."""
    alto = np.where(np.abs(x) > .012)[0]
    x = x[max(0, alto[0] - 1300):alto[-1] + 2600].copy()
    x[:360] *= np.linspace(0, 1, 360)
    x[-1100:] *= np.linspace(1, 0, 1100)
    return np.concatenate([np.zeros(2600, np.float32), x, np.zeros(1800, np.float32)])


def grava(item):
    k, texto, nome = item
    rap = k.startswith('raposa|')
    dito = escrita(texto)
    melhor = (-1, None, 0, '')
    for v in range(5):
        # frases curtas mais devagar, para a criança entender
        puxa = PUXA[v % 2] if solta(texto) and not rap else ''
        x, hz = fala(puxa + dito, RAPOSA if rap else CORUJA, .87 if len(texto) < 12 else .95)
        o = ouve(x, hz)
        if puxa:
            y, pausa = corta(x, hz)
            certo = pausa > 15 and .25 < len(y) / hz < 3
            x = y if certo else x
        n = max(difflib.SequenceMatcher(None, limpo(a), limpo(o)).ratio() for a in (puxa + dito, puxa + texto))
        n = 0 if puxa and not certo else n
        if n > melhor[0]:
            melhor = (n, x, hz, o)
        if n >= .95:
            break
    n, x, hz, o = melhor
    x = apara(x)
    f = f'asetrate={int(hz * 1.14)},aresample=44100,atempo=0.9,' if rap else ''
    if solta(texto) and not rap and len(texto) < 11 and not texto.startswith('Fase'):
        f = 'atempo=0.87,'  # palavra curta um pouco mais devagar
    # volume igual em todas as frases e sem estourar
    rms = np.sqrt(np.mean(x[np.abs(x) > .02] ** 2))
    f += f'volume={.17 / rms:.3f},alimiter=limit=0.89:level=false'
    destino = os.path.join(SAIDA, nome + '.mp3')
    subprocess.run(['ffmpeg', '-nostdin' , '-v', 'error', '-y', '-f', 'f32le', '-ar', str(hz), '-ac', '1', '-i', 'pipe:0', '-af', f,
                    '-ar', '44100', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '48k', '-map_metadata', '-1', destino],
                   input=x.astype(np.float32).tobytes(), check=True)
    return k, round(n, 2), o


def dura(nome):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0',
                        os.path.join(SAIDA, nome + '.mp3')], capture_output=True, text=True, check=True)
    return round(float(r.stdout) * 1000)


def main():
    frases = json.load(open(os.path.join(AQUI, 'frases.json'), encoding='utf8'))
    # o nome do arquivo muda junto com a pronúncia, para o navegador não usar o áudio antigo
    nomes = {x['k']: hashlib.sha1(f"{VERSAO}|{x['k']}|{escrita(x['t'])}{'|solta2' if solta(x['t']) and len(x['t']) < 11 and not x['t'].startswith('Fase') else '|solta' if solta(x['t']) else ''}".encode()).hexdigest()[:10] for x in frases}
    falta = [(x['k'], x['t'], nomes[x['k']]) for x in frases
             if not os.path.exists(os.path.join(SAIDA, nomes[x['k']] + '.mp3'))]
    print(len(falta), 'para gravar', flush=True)
    with ProcessPoolExecutor(os.cpu_count(), initializer=abre) as p:
        for i, (k, n, o) in enumerate(p.map(grava, falta), 1):
            if n < .8:
                print(f'conferir {n}: {k} -> {o}', flush=True)
            if i % 50 == 0:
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
