# Modelos de voz usados no Ditado

O Ditado não usa nenhum serviço na nuvem. A voz é transcrita **no seu próprio computador**, com modelos
de código aberto. Nada do que você fala sai da máquina.

## Resumo

| Modo | Modelo | Criado por | Formato usado | Tamanho | Licença |
|---|---|---|---|---|---|
| **Preciso** (padrão) | Whisper large-v3-turbo | OpenAI | [`mlx-community/whisper-large-v3-turbo-q4`](https://huggingface.co/mlx-community/whisper-large-v3-turbo-q4), MLX, 4 bits | ~0,9 GB | MIT |
| **Rápido** | Parakeet TDT 0.6B v3 | NVIDIA | [`mlx-community/parakeet-tdt-0.6b-v3`](https://huggingface.co/mlx-community/parakeet-tdt-0.6b-v3), MLX | ~2,5 GB | CC-BY-4.0 |
| Windows | Whisper large-v3-turbo | OpenAI | `large-v3-turbo` do [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (CTranslate2) | — | MIT |

Originais: [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) ·
[nvidia/parakeet-tdt-0.6b-v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)

## Whisper large-v3-turbo (modo Preciso)

- Modelo de reconhecimento de fala da OpenAI, treinado em 99 idiomas. Vai muito bem em **português do Brasil**,
  inclusive com pontuação e letras maiúsculas.
- A versão "turbo" é uma versão enxuta do large-v3: bem mais rápida e com qualidade quase igual.
- No Mac usamos a versão de **4 bits** convertida para o [MLX](https://github.com/ml-explore/mlx), a biblioteca da Apple
  para os chips M. Nos nossos testes ela escreveu **exatamente o mesmo texto** que a versão completa, usando
  3,4× menos memória (0,9 GB em vez de 3 GB).
- É o padrão porque erra menos nomes e palavras.

## Parakeet TDT 0.6B v3 (modo Rápido)

- Modelo da NVIDIA, com 25 idiomas europeus, **incluindo português**.
- É bem mais rápido que o Whisper, mas nos nossos testes errou um pouco mais em português do Brasil
  (num deles, escreveu "reunião **ou** na quarta" em vez de "reunião na quarta").
- Só funciona no Mac. Dá para trocar para ele no ícone da barra de menus → **Motor**.

## Velocidade medida

MacBook com chip M4 e 16 GB de RAM. "Espera" é o tempo entre soltar a tecla e o texto aparecer.

| Quanto tempo você falou | Preciso | Rápido |
|---|---|---|
| 5 a 20 s | ~1,2 s | ~0,3 s |
| 71 s | ~1,2 s | ~0,2 s |

A espera não aumenta com falas longas porque o Ditado **transcreve enquanto você fala**: a cada pausa natural
(depois de uns 8 segundos), o trecho já vai sendo processado. Ao soltar a tecla, só falta o último pedaço.

## Por que os modelos não estão aqui no repositório

São arquivos grandes (0,9 GB e 2,5 GB), e o GitHub não aceita arquivos acima de 100 MB. Então eles são
**baixados automaticamente do [Hugging Face](https://huggingface.co) na primeira vez** que você usa cada modo,
e ficam guardados em `~/.cache/huggingface/hub`. Depois disso, o Ditado funciona até sem internet.

Para liberar espaço, pode apagar essa pasta: os modelos são baixados de novo quando precisar.

## Bibliotecas

- [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) e [parakeet-mlx](https://github.com/senstella/parakeet-mlx): rodam os modelos no Mac
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper): roda o Whisper no Windows (usa a placa NVIDIA se houver)
- [sounddevice](https://github.com/spatialaudio/python-sounddevice): microfone
- [pynput](https://github.com/moses-palmer/pynput): tecla de atalho e colar
- [rumps](https://github.com/jaredks/rumps): ícone na barra de menus do Mac
