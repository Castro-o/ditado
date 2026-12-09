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

Pelo menu do ícone você escolhe o motor (**Preciso**, ~1,2 s, ou **Rápido**, ~0,5 s), liga ou desliga os sons e abre o histórico.
A escolha fica salva.

| Sistema | Motor | Tecla padrão |
|---|---|---|
| macOS (Apple Silicon) | `mlx-whisper` | **Option direito** |
| Windows | `faster-whisper` (usa GPU NVIDIA se tiver) | **Ctrl direito** |

Quais modelos de voz são usados, de onde vêm e a velocidade de cada um: **[MODELOS.md](MODELOS.md)**.

## Instalação

Passo a passo completo: **[INSTALAR.md](INSTALAR.md)**.

**macOS** (chip Apple). No Terminal:
```sh
curl -LsSf https://raw.githubusercontent.com/Castro-o/ditado/main/install.sh | sh
```

**Windows**. No PowerShell:
```powershell
irm https://raw.githubusercontent.com/Castro-o/ditado/main/install.ps1 | iex
```

Depois, feche o terminal, abra um novo e digite **`ditado`**. Para atualizar, rode o mesmo comando de novo.

Na primeira vez ele baixa o modelo de voz (~1 GB). No Mac, o sistema pede permissões para o Terminal
(**Microfone**, **Acessibilidade** e **Monitoramento de Entrada**): libere, feche o Terminal com Cmd+Q e abra de novo.

Para usar: segure **Option direito** (Mac) ou **Ctrl direito** (Windows), fale e solte.
Ou, sem segurar: **toque 2x** na tecla para começar a gravar e **toque 2x** de novo para parar e colar.

## Configuração (variáveis de ambiente)

| Variável | Padrão | Exemplo |
|---|---|---|
| `DITADO_TECLA` | `alt_r` (Mac) / `ctrl_r` (Win) | `f8`, `cmd_r`, `alt_r` |
| `DITADO_IDIOMA` | `pt` | `en`, `auto` |
| `DITADO_COLAR` | `1` | `0` para só registrar |
| `DITADO_MODELO` | large-v3-turbo | no Windows sem placa NVIDIA, `small` é mais rápido |
