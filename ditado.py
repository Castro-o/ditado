# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "mlx-whisper; sys_platform == 'darwin'",
#   "parakeet-mlx; sys_platform == 'darwin'",
#   "rumps; sys_platform == 'darwin'",
#   "faster-whisper; sys_platform != 'darwin'",
#   "pyperclip",
#   "sounddevice",
#   "numpy",
#   "pynput",
# ]
# ///
"""
Ditado (macOS e Windows): segure a tecla de atalho, fale, solte. O texto e colado onde o cursor estiver,
e tambem fica registrado no terminal e em historico.md (na pasta do script).
No Mac, um icone na barra de menus mostra o estado e permite trocar entre o motor preciso e o rapido.

Variaveis de ambiente opcionais:
  DITADO_TECLA   = padrao: alt_r no Mac (Option direito), ctrl_r no Windows (Ctrl direito)
                   outras: cmd_r, f8, f9, ... (nomes do pynput.keyboard.Key)
  DITADO_IDIOMA  = pt (padrao) | en | auto
  DITADO_COLAR   = 1 (padrao) | 0 para so registrar sem colar
  DITADO_MODELO  = troca o modelo do motor preciso (ex.: "small" no Windows sem placa NVIDIA)
"""
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import pyperclip
import sounddevice as sd
from pynput import keyboard

MAC = sys.platform == "darwin"
if os.name == "nt":
    os.system("")  # liga cores ANSI no terminal do Windows
    sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
HISTORICO = PASTA / "historico.md"
CONFIG = PASTA / "config.json"
SAMPLE_RATE = 16000
NOME_TECLA = os.environ.get("DITADO_TECLA", "alt_r" if MAC else "ctrl_r")
TECLA = getattr(keyboard.Key, NOME_TECLA)
TECLA_COLAR = keyboard.Key.cmd if MAC else keyboard.Key.ctrl
IDIOMA = os.environ.get("DITADO_IDIOMA", "pt")
COLAR = os.environ.get("DITADO_COLAR", "1") == "1"

MOTORES = {
    # nome: (rotulo no menu, modelo)
    "preciso": ("Preciso (Whisper turbo, ~1,2 s)",
                os.environ.get("DITADO_MODELO",
                               "mlx-community/whisper-large-v3-turbo-q4" if MAC else "large-v3-turbo")),
    "rapido": ("Rápido (Parakeet, ~0,5 s)", "mlx-community/parakeet-tdt-0.6b-v3"),
}

CINZA, VERDE, VERMELHO, AMARELO, NEGRITO, RESET = (
    "\033[90m", "\033[92m", "\033[91m", "\033[93m", "\033[1m", "\033[0m",
)


# ---------- configuracao salva ----------
def ler_config() -> dict:
    cfg = {"motor": "preciso", "sons": True}
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except Exception:
        pass
    if not MAC:
        cfg["motor"] = "preciso"  # Parakeet/MLX so existe no Mac
    return cfg


def salvar_config():
    CONFIG.write_text(json.dumps(cfg))


cfg = ler_config()

# ---------- estado ----------
# carregando | pronto | gravando | transcrevendo | sem_permissao | erro
estado = "carregando"
gravando = False
blocos: list[np.ndarray] = []
lock = threading.Lock()
fila: "queue.Queue[tuple]" = queue.Queue()
kb = keyboard.Controller()
ultimo_dia_impresso = None
niveis: deque = deque([0.0] * 60, maxlen=60)  # volume (RMS) de cada bloco de 50 ms
inicio_gravacao = 0.0
NIVEL_SILENCIO = 0.005  # abaixo disso consideramos que o microfone nao esta captando voz

# transcricao enquanto voce fala: a cada pausa (depois de ~8 s) o trecho ja vai sendo transcrito,
# entao ao soltar a tecla so falta o ultimo pedaco, nao importa quanto tempo voce falou
BLOCO_S = 0.05            # cada bloco do microfone tem 50 ms
TRECHO_MIN_S = 8.0        # so corta depois de juntar pelo menos isso
TRECHO_MAX_S = 25.0       # se nao houver pausa, corta assim mesmo
rms_blocos: list[float] = []
cortado = 0               # quantos blocos da gravacao atual ja foram mandados para transcrever
gravacao_id = 0
t_soltar = 0.0


def status(msg: str, cor: str = CINZA):
    sys.stdout.write(f"\r\033[K{cor}{msg}{RESET}")
    sys.stdout.flush()


def som(nome: str):
    if MAC and cfg["sons"]:
        subprocess.Popen(["afplay", "-v", "0.4", f"/System/Library/Sounds/{nome}.aiff"])


# ---------- teclado e microfone ----------
def callback_audio(indata, frames, t, st):
    if gravando:
        bloco = indata[:, 0].copy()
        rms = float(np.sqrt(np.mean(bloco**2)))
        with lock:
            blocos.append(bloco)
            rms_blocos.append(rms)
        niveis.append(rms)


# Dois jeitos de usar a mesma tecla:
#   segurar      -> grava enquanto estiver apertada, solta e cola
#   toque duplo  -> "maos livres": grava sem segurar; outro toque duplo para e cola
TOQUE_MAX_S = 0.3       # apertar e soltar mais rapido que isso conta como "toque"
DUPLO_MAX_S = 0.5       # dois toques dentro desse intervalo = toque duplo
modo = None             # None | "segurar" | "maos_livres"
tecla_baixa = False
t_press = 0.0
ultimo_toque = 0.0


def iniciar_gravacao():
    global gravando, estado, cortado, gravacao_id, inicio_gravacao
    with lock:
        blocos.clear()
        rms_blocos.clear()
        cortado = 0
        gravacao_id += 1
    niveis.extend([0.0] * niveis.maxlen)
    inicio_gravacao = time.time()
    gravando = True
    estado = "gravando"


def finalizar_gravacao():
    global gravando, estado, cortado, t_soltar, modo
    modo = None
    gravando = False
    t_soltar = time.time()
    estado = "transcrevendo"
    som("Pop")
    with lock:
        resto = blocos[cortado:]
        cortado = len(blocos)
        audio = np.concatenate(resto) if resto else np.zeros(0, dtype=np.float32)
        gid = gravacao_id
    fila.put(("final", (gid, audio)))


def cancelar_se_foi_toque_simples(toque):
    """Um toque so (sem o segundo) nao e para gravar: descarta em silencio."""
    global gravando, estado, modo
    time.sleep(DUPLO_MAX_S)
    if modo == "segurar" and ultimo_toque == toque and not tecla_baixa:
        modo = None
        gravando = False
        estado = "pronto"
        status(pronto_msg())


def ao_pressionar(tecla):
    global modo, tecla_baixa, t_press
    if tecla != TECLA or tecla_baixa:
        return
    tecla_baixa = True
    t_press = time.time()
    if modo is None and estado in ("pronto", "transcrevendo"):
        iniciar_gravacao()
        modo = "segurar"
        som("Tink")
        status("● gravando... (solte para colar, ou toque 2x para maos livres)", VERMELHO)


def ao_soltar(tecla):
    global modo, tecla_baixa, ultimo_toque
    if tecla != TECLA:
        return
    tecla_baixa = False
    agora = time.time()
    toque = agora - t_press < TOQUE_MAX_S
    duplo = toque and agora - ultimo_toque < DUPLO_MAX_S

    if modo == "segurar":
        if not toque:
            finalizar_gravacao()  # segurou e soltou: jeito normal
        elif duplo:
            modo = "maos_livres"  # toque duplo: continua gravando sem segurar
            ultimo_toque = 0.0
            som("Tink")
            status("● gravando em MAOS LIVRES... (toque 2x para parar e colar)", VERMELHO)
        else:
            ultimo_toque = agora  # primeiro toque: espera para ver se vem o segundo
            threading.Thread(target=cancelar_se_foi_toque_simples, args=(agora,), daemon=True).start()
    elif modo == "maos_livres" and toque:
        if duplo:
            ultimo_toque = 0.0
            finalizar_gravacao()
        else:
            ultimo_toque = agora


def fatiador():
    """Enquanto voce fala, corta o audio nas pausas e manda os trechos para transcrever."""
    global cortado
    while True:
        time.sleep(0.25)
        if not gravando:
            continue
        with lock:
            n = len(blocos)
            pendente_s = (n - cortado) * BLOCO_S
            if pendente_s < TRECHO_MIN_S:
                continue
            ini = cortado + int(6.0 / BLOCO_S)  # procura a pausa entre 6 s e agora
            r = np.array(rms_blocos[ini : n - 2])
            if len(r) < 4:
                continue
            janela = np.convolve(r, np.ones(4) / 4, mode="valid")  # 200 ms
            i = int(np.argmin(janela))
            limite = max(NIVEL_SILENCIO * 2, 0.25 * float(np.median(rms_blocos[cortado:n])))
            if janela[i] >= limite and pendente_s < TRECHO_MAX_S:
                continue  # ainda sem pausa: espera mais um pouco
            corte = ini + i + 2  # meio da pausa
            audio = np.concatenate(blocos[cortado:corte])
            cortado = corte
            gid = gravacao_id
        fila.put(("parte", (gid, audio)))


# ---------- colar ----------
def colar(texto: str):
    try:
        anterior = pyperclip.paste()
    except Exception:
        anterior = None
    pyperclip.copy(texto)
    time.sleep(0.03)
    with kb.pressed(TECLA_COLAR):
        kb.press("v")
        kb.release("v")
    # devolve o clipboard original depois de colar
    time.sleep(0.4)
    if anterior is not None:
        pyperclip.copy(anterior)


# ---------- registro ----------
def registrar(texto: str):
    global ultimo_dia_impresso
    agora = datetime.now()
    dia = agora.strftime("%d/%m/%Y")
    hora = agora.strftime("%H:%M:%S")

    if dia != ultimo_dia_impresso:
        print(f"\r\033[K\n{NEGRITO}━━━━━━━━━━ {dia} ━━━━━━━━━━{RESET}")
        ultimo_dia_impresso = dia
    print(f"\r\033[K{AMARELO}[{hora}]{RESET} {texto}")

    cabecalho = f"## {dia}"
    existente = HISTORICO.read_text(encoding="utf-8") if HISTORICO.exists() else ""
    with HISTORICO.open("a", encoding="utf-8") as f:
        if cabecalho not in existente:
            f.write(f"\n{cabecalho}\n\n")
        f.write(f"- **{hora}** — {texto}\n")


# ---------- transcricao ----------
_modelos: dict = {}


def travar_na_memoria():
    """Impede o macOS de mandar o modelo para o swap (era isso que deixava lento depois de um tempo parado)."""
    import mlx.core as mx

    info = mx.device_info() if hasattr(mx, "device_info") else mx.metal.device_info()
    mx.set_wired_limit(min(3 * 2**30, int(info["max_recommended_working_set_size"])))


def desligar_app_nap():
    """O macOS deixa lentos os programas sem janela em foco (App Nap). Pedimos para nao fazer isso."""
    from Foundation import NSProcessInfo

    NSActivityUserInitiated, NSActivityLatencyCritical = 0x00FFFFFF, 0xFF00000000
    global _atividade  # precisa ficar guardado, senao o pedido e cancelado
    _atividade = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(
        NSActivityUserInitiated | NSActivityLatencyCritical, "Ditado por voz responde na hora"
    )


def carregar(motor: str):
    if motor in _modelos:
        return
    if MAC and not _modelos:
        travar_na_memoria()
    modelo = MOTORES[motor][1]
    if motor == "rapido":
        from parakeet_mlx import from_pretrained

        _modelos[motor] = from_pretrained(modelo)
    elif MAC:
        import mlx_whisper  # o modelo fica em cache dentro do mlx_whisper

        _modelos[motor] = mlx_whisper
    else:
        import ctranslate2
        from faster_whisper import WhisperModel

        gpu = ctranslate2.get_cuda_device_count() > 0
        _modelos[motor] = WhisperModel(
            modelo, device="cuda" if gpu else "cpu", compute_type="float16" if gpu else "int8"
        )
    transcrever(np.zeros(SAMPLE_RATE, dtype=np.float32), motor)  # aquece


def transcrever(audio: np.ndarray, motor: str, contexto: str = "") -> str:
    audio = audio.astype(np.float32)
    idioma = None if IDIOMA == "auto" else IDIOMA
    m = _modelos[motor]

    if motor == "rapido":
        import mlx.core as mx
        from parakeet_mlx.audio import get_logmel

        mel = get_logmel(mx.array(audio), m.preprocessor_config)
        return m.generate(mel)[0].text.strip()

    if MAC:
        # temperature=0 fixo: sem "tentar de novo", que causava demoras longas de vez em quando
        # contexto = o que ja foi transcrito antes, para continuar a frase com a pontuacao certa
        r = m.transcribe(
            audio, path_or_hf_repo=MOTORES[motor][1], language=idioma, temperature=0.0,
            condition_on_previous_text=False, no_speech_threshold=0.6,
            initial_prompt=contexto or None,
        )
        return r["text"].strip()

    segs, _ = m.transcribe(
        audio, language=idioma, temperature=0.0, condition_on_previous_text=False, vad_filter=True,
        initial_prompt=contexto or None,
    )
    return "".join(s.text for s in segs).strip()


def pronto_msg():
    return f"pronto [{cfg['motor']}]. segure [{NOME_TECLA}] para falar, solte para colar. Ctrl+C sai."


def worker():
    global estado
    partes: dict[int, list[str]] = {}  # textos ja transcritos de cada gravacao
    while True:
        tipo, dado = fila.get()

        if tipo == "carregar":
            estado = "carregando"
            status(f"carregando motor {dado} (na primeira vez ele baixa o modelo)...", AMARELO)
            try:
                carregar(dado)
            except Exception as e:
                estado = "erro"
                status(f"erro ao carregar {dado}: {e}\n", VERMELHO)
                continue
            estado = "pronto"
            status(pronto_msg(), VERDE)
            continue

        # "parte" = trecho cortado enquanto voce ainda fala; "final" = o resto, ao soltar a tecla
        gid, audio = dado
        motor = cfg["motor"]
        textos = partes.setdefault(gid, [])
        dur = len(audio) / SAMPLE_RATE
        # ignora toques acidentais e silencio (evita "alucinacoes" do Whisper)
        if dur >= 0.4 and np.sqrt(np.mean(audio**2)) >= 0.003:
            if tipo == "final":
                status(f"… transcrevendo o ultimo trecho ({dur:.1f}s)", AMARELO)
            try:
                txt = transcrever(audio, motor, contexto=" ".join(textos)[-200:])
                if txt:
                    textos.append(txt)
            except Exception as e:
                status(f"erro na transcricao: {e}\n", VERMELHO)
        if tipo == "parte":
            continue

        partes.pop(gid, None)
        if estado == "transcrevendo":
            estado = "pronto"
        texto = " ".join(textos)
        if not texto:
            status("nada reconhecido. " + pronto_msg())
            continue
        if COLAR:
            colar(texto)
        espera = time.time() - t_soltar
        registrar(texto)
        status(f"✓ colou {espera:.1f}s depois de soltar · " + pronto_msg(), VERDE)


# ---------- permissoes (Mac) ----------
def checar_permissoes_mac() -> bool:
    """Sem Acessibilidade + Monitoramento de Entrada o macOS nao entrega as teclas (e falha calado)."""
    import ctypes
    import ctypes.util

    from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt

    iokit = ctypes.cdll.LoadLibrary(ctypes.util.find_library("IOKit"))
    iokit.IOHIDCheckAccess.restype = ctypes.c_uint32
    iokit.IOHIDRequestAccess.restype = ctypes.c_bool
    entrada_ok = iokit.IOHIDCheckAccess(1) == 0
    if not entrada_ok:
        iokit.IOHIDRequestAccess(1)  # faz o macOS mostrar o pedido
    acess_ok = bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True}))

    if entrada_ok and acess_ok:
        return True
    app = os.environ.get("TERM_PROGRAM", "seu terminal").replace("Apple_Terminal", "Terminal")
    print(f"\n{VERMELHO}{NEGRITO}Faltam permissoes para o app \"{app}\":{RESET}")
    if not acess_ok:
        print(f"  {VERMELHO}✗{RESET} Acessibilidade")
    if not entrada_ok:
        print(f"  {VERMELHO}✗{RESET} Monitoramento de Entrada")
    print(
        f"\nAbra Ajustes do Sistema → Privacidade e Seguranca, ligue \"{app}\" nos itens acima\n"
        f"(se nao estiver na lista, clique em + e adicione em Aplicativos/Utilitarios).\n"
        f"Depois {NEGRITO}feche o {app} por completo (Cmd+Q){RESET} e abra de novo.\n"
    )
    abrir_ajustes()
    return False


def abrir_ajustes(_=None):
    subprocess.run(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])


# ---------- barra de menus (Mac) ----------
TEXTOS = {
    "carregando": "Carregando modelo...",
    "pronto": "Pronto: segure Option direito, ou toque 2x para mãos livres",
    "gravando": "Gravando: solte para colar",
    "transcrevendo": "Transcrevendo...",
    "sem_permissao": "Sem permissão de teclado: clique para abrir os Ajustes",
    "erro": "Erro: veja o terminal",
}
SIMBOLOS = {  # SF Symbols, os icones nativos do macOS
    "carregando": "hourglass",
    "pronto": "mic",
    "gravando": "mic.fill",
    "transcrevendo": "mic",
    "sem_permissao": "mic.slash",
    "erro": "exclamationmark.triangle",
}
N_BARRAS, LARG_BARRA, ESPACO, ALTURA = 9, 2.0, 1.6, 18.0


def sair():
    print(f"\r\033[K\nate mais.")
    sys.stdout.flush()
    os._exit(0)


def captando_voz() -> bool:
    """Falso quando a tecla esta apertada ha um tempo e nao chega som nenhum."""
    if time.time() - inicio_gravacao < 0.7:
        return True
    return max(list(niveis)[-14:]) >= NIVEL_SILENCIO


def desenhar_icone(cache: dict):
    """Monta a imagem da barra de menus: simbolo + ondas da voz (ou pontinhos ao transcrever)."""
    from AppKit import NSBezierPath, NSColor, NSImage, NSImageSymbolConfiguration, NSMakeRect

    silencio = estado == "gravando" and not captando_voz()
    nome = "exclamationmark.triangle" if silencio else SIMBOLOS[estado]
    if nome not in cache:
        img = NSImage.imageWithSystemSymbolName_accessibilityDescription_(nome, "Ditado")
        conf = NSImageSymbolConfiguration.configurationWithPointSize_weight_(14, 0)
        cache[nome] = img.imageWithSymbolConfiguration_(conf) if img else None
    simbolo = cache[nome]

    extra = estado in ("gravando", "transcrevendo")
    larg_simbolo = simbolo.size().width if simbolo else 14
    largura = larg_simbolo + (4 + N_BARRAS * (LARG_BARRA + ESPACO) if extra else 0)
    img = NSImage.alloc().initWithSize_((largura, ALTURA))
    img.lockFocus()
    if simbolo:
        h = simbolo.size().height
        simbolo.drawInRect_(NSMakeRect(0, (ALTURA - h) / 2, larg_simbolo, h))
    NSColor.blackColor().set()
    x0 = larg_simbolo + 4
    meio = ALTURA / 2

    if estado == "gravando" and silencio:
        # linha reta: nao esta chegando som
        NSBezierPath.fillRect_(NSMakeRect(x0, meio - 0.75, N_BARRAS * (LARG_BARRA + ESPACO) - ESPACO, 1.5))
    elif estado == "gravando":
        recentes = list(niveis)[-N_BARRAS:]
        for i, rms in enumerate(recentes):
            voz = max(0.0, rms - NIVEL_SILENCIO)  # desconta o ruido de fundo
            alt = LARG_BARRA if voz == 0 else 3 + 12 * min(1.0, (voz / 0.12) ** 0.7)
            r = NSMakeRect(x0 + i * (LARG_BARRA + ESPACO), meio - alt / 2, LARG_BARRA, alt)
            # sem voz: vira uma bolinha; com voz: barra arredondada
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(r, LARG_BARRA / 2, LARG_BARRA / 2).fill()
    elif estado == "transcrevendo":
        # tres pontinhos pulsando
        fase = int(time.time() * 4) % 3
        for i in range(3):
            d = 3.2 if i == fase else 2.2
            cx = x0 + 4 + i * 7
            NSBezierPath.bezierPathWithOvalInRect_(NSMakeRect(cx - d / 2, meio - d / 2, d, d)).fill()
    img.unlockFocus()
    img.setTemplate_(True)  # fica branco/preto sozinho, igual aos icones do sistema
    return img, silencio


def rodar_barra_de_menus():
    desligar_app_nap()
    import rumps
    from AppKit import NSApplication

    app = rumps.App("Ditado", title="Ditado", quit_button=None)
    item_status = rumps.MenuItem(TEXTOS[estado])
    itens_motor = {}

    def escolher_motor(sender):
        for nome, item in itens_motor.items():
            item.state = item is sender
            if item is sender and cfg["motor"] != nome:
                cfg["motor"] = nome
                salvar_config()
                fila.put(("carregar", nome))

    for nome, (rotulo, _) in MOTORES.items():
        item = rumps.MenuItem(rotulo, callback=escolher_motor)
        item.state = cfg["motor"] == nome
        itens_motor[nome] = item

    def alternar_sons(sender):
        cfg["sons"] = not cfg["sons"]
        sender.state = cfg["sons"]
        salvar_config()

    item_sons = rumps.MenuItem("Sons ao gravar", callback=alternar_sons)
    item_sons.state = cfg["sons"]

    app.menu = [
        item_status,
        None,
        "Motor:",
        *itens_motor.values(),
        None,
        item_sons,
        rumps.MenuItem("Abrir histórico", callback=lambda _: subprocess.run(["open", str(HISTORICO)])),
        None,
        rumps.MenuItem("Sair", callback=lambda _: sair()),
    ]

    cache_simbolos: dict = {}
    ultimo = [None]

    def atualizar(_):
        animado = estado in ("gravando", "transcrevendo")
        if not animado and estado == ultimo[0]:
            return
        botao = app._nsapp.nsstatusitem.button()
        img, silencio = desenhar_icone(cache_simbolos)
        botao.setImage_(img)
        botao.setTitle_("")
        texto = "Não estou ouvindo nada: confira o microfone" if silencio else TEXTOS[estado]
        if estado == "gravando" and modo == "maos_livres" and not silencio:
            texto = "Gravando (mãos livres): toque 2x no Option direito para parar"
        if item_status.title != texto:
            item_status.title = texto
        if estado != ultimo[0]:
            ultimo[0] = estado
            item_status.set_callback(abrir_ajustes if estado == "sem_permissao" else None)

    rumps.Timer(atualizar, 0.05).start()
    signal.signal(signal.SIGINT, lambda *_: sair())
    NSApplication.sharedApplication().setActivationPolicy_(1)  # sem icone no Dock
    app.run()


def garantir_uma_copia():
    """Impede dois ditados abertos ao mesmo tempo (cada um colaria o texto de novo)."""
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 47913))
    except OSError:
        print(f"{AMARELO}O Ditado ja esta aberto em outra janela. Feche aquele (Ctrl+C) antes de abrir outro.{RESET}")
        sys.exit(1)
    return s  # precisa continuar vivo enquanto o programa roda


def main():
    global estado
    _trava = garantir_uma_copia()
    print(f"{NEGRITO}Ditado{RESET} · idioma {IDIOMA} · historico em {HISTORICO}")
    if MAC and not checar_permissoes_mac():
        estado = "sem_permissao"
    if estado != "sem_permissao":
        fila.put(("carregar", cfg["motor"]))
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=fatiador, daemon=True).start()

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=800, callback=callback_audio):
        listener = keyboard.Listener(on_press=ao_pressionar, on_release=ao_soltar)
        listener.start()
        if MAC:
            rodar_barra_de_menus()
        else:
            listener.join()
    print("\nate mais.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nate mais.")
