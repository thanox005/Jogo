# Voz do jogo

O jogo fala com áudios gravados em `voz/`, para funcionar também na TV, que não tem voz própria.
`voz/lista.js` liga cada frase ao seu MP3. Frase sem áudio usa a voz do aparelho, quando ele tem uma.

Quando criar cartas, fases ou frases novas:

1. Nomes, frases e curiosidades das cartas entram sozinhos. Frases fixas novas vão em `frases.txt`. As do Siga a coruja vão em `falas-coruja.json`.
2. `PW=<pasta do playwright> node ferramentas/voz/lista.cjs`
3. `KOKORO=<pasta do modelo> python3 ferramentas/voz/gerar.py` (grava só o que falta; o começo do arquivo diz o que instalar)

Se a voz ler uma palavra errado, escreva em `pronuncia.json` como ela deve ser lida (`{"errada":"jeito certo"}`) e repita o passo 3.

A voz é do Kokoro-82M (licença Apache 2.0).
