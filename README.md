# Ditado

Ditado por voz no terminal, grátis e 100% local (Whisper). Segure uma tecla, fale e solte: o texto é colado onde o cursor estiver.
Tudo também fica registrado no terminal (separado por dia e hora) e em `historico.md`, na própria pasta. Assim, se você não estava com nenhum campo selecionado, o texto não se perde.

## No Mac: ícone na barra de menus

Ícones nativos do macOS (SF Symbols), que seguem o tema claro/escuro da barra:

| Ícone | Significa |
|---|---|
| microfone | pronto, pode segurar a tecla |
| microfone cheio + ondas | gravando: as barras mostram o volume da sua voz ao vivo |
| ⚠︎ + linha reta | tecla apertada, mas o microfone não está captando som |
| microfone + três pontos | transcrevendo |
| ampulheta | carregando o modelo |
| microfone riscado | sem permissão de teclado (clique para abrir os Ajustes) |

Pelo menu do ícone você escolhe o motor (**Preciso**, ~1,3 s, ou **Rápido**, ~0,5 s), liga ou desliga os sons e abre o histórico.
A escolha fica salva.

| Sistema | Motor | Tecla padrão |
|---|---|---|
| macOS (Apple Silicon) | `mlx-whisper` | **Option direito** |
| Windows | `faster-whisper` (usa GPU NVIDIA se tiver) | **Ctrl direito** |

Na primeira execução ele baixa o modelo `large-v3-turbo` (~1,5 GB).

## Instalação

Só precisa do [uv](https://docs.astral.sh/uv/). Ele instala o Python e as dependências sozinho.

**macOS**
```sh
brew install uv
git clone https://github.com/Castro-o/ditado.git ~/ditado
cd ~/ditado && uv run ditado.py
```
Na primeira vez, dê ao app do terminal as permissões de **Microfone**, **Acessibilidade** e **Monitoramento de Entrada**
(Ajustes do Sistema → Privacidade e Segurança). Depois reabra o terminal.

**Windows (PowerShell)**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
git clone https://github.com/Castro-o/ditado.git $HOME\ditado
cd $HOME\ditado; uv run ditado.py
```
Se o Windows pedir acesso ao microfone, autorize.

## Atalho opcional

macOS (`~/.zshrc`): `alias ditado="uv run ~/Documents/dev_/ditado/ditado.py"`
Windows (`notepad $PROFILE`): `function ditado { uv run $HOME\ditado\ditado.py }`

## Configuração (variáveis de ambiente)

| Variável | Padrão | Exemplo |
|---|---|---|
| `DITADO_TECLA` | `alt_r` (Mac) / `ctrl_r` (Win) | `f8`, `cmd_r`, `alt_r` |
| `DITADO_IDIOMA` | `pt` | `en`, `auto` |
| `DITADO_COLAR` | `1` | `0` para só registrar |
| `DITADO_MODELO` | large-v3-turbo | no Windows sem placa NVIDIA, `small` é mais rápido |
