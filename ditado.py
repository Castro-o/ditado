# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = [
#   "mlx-whisper; sys_platform == 'darwin'",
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

Variaveis de ambiente opcionais:
  DITADO_TECLA   = padrao: alt_r no Mac (Option direito), ctrl_r no Windows (Ctrl direito)
                   outras: cmd_r, f8, f9, ... (nomes do pynput.keyboard.Key)
  DITADO_IDIOMA  = pt (padrao) | en | auto
  DITADO_MODELO  = padrao: whisper large-v3-turbo (MLX no Mac, faster-whisper no Windows)
  DITADO_COLAR   = 1 (padrao) | 0 para so registrar sem colar
"""
import os
import queue
import subprocess
import sys
import threading
import time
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

SAMPLE_RATE = 16000
NOME_TECLA = os.environ.get("DITADO_TECLA", "alt_r" if MAC else "ctrl_r")
TECLA = getattr(keyboard.Key, NOME_TECLA)
TECLA_COLAR = keyboard.Key.cmd if MAC else keyboard.Key.ctrl
IDIOMA = os.environ.get("DITADO_IDIOMA", "pt")
MODELO = os.environ.get(
    "DITADO_MODELO", "mlx-community/whisper-large-v3-turbo" if MAC else "large-v3-turbo"
)
COLAR = os.environ.get("DITADO_COLAR", "1") == "1"
HISTORICO = Path(__file__).resolve().parent / "historico.md"

CINZA, VERDE, VERMELHO, AMARELO, NEGRITO, RESET = (
    "\033[90m", "\033[92m", "\033[91m", "\033[93m", "\033[1m", "\033[0m",
)

# ---------- estado ----------
gravando = False
blocos: list[np.ndarray] = []
lock = threading.Lock()
fila: "queue.Queue[np.ndarray]" = queue.Queue()
kb = keyboard.Controller()
ultimo_dia_impresso = None


def status(msg: str, cor: str = CINZA):
    sys.stdout.write(f"\r\033[K{cor}{msg}{RESET}")
    sys.stdout.flush()


def callback_audio(indata, frames, t, st):
    if gravando:
        with lock:
            blocos.append(indata[:, 0].copy())


def ao_pressionar(tecla):
    global gravando
    if tecla == TECLA and not gravando:
        with lock:
            blocos.clear()
        gravando = True
        status("● gravando... (solte para transcrever)", VERMELHO)


def ao_soltar(tecla):
    global gravando
    if tecla == TECLA and gravando:
        gravando = False
        with lock:
            audio = np.concatenate(blocos) if blocos else np.zeros(0, dtype=np.float32)
        fila.put(audio)


# ---------- clipboard / colar ----------
def colar(texto: str):
    try:
        anterior = pyperclip.paste()
    except Exception:
        anterior = None
    pyperclip.copy(texto)
    time.sleep(0.05)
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

    HISTORICO.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = f"## {dia}"
    existente = HISTORICO.read_text(encoding="utf-8") if HISTORICO.exists() else ""
    with HISTORICO.open("a", encoding="utf-8") as f:
        if cabecalho not in existente:
            f.write(f"\n{cabecalho}\n\n")
        f.write(f"- **{hora}** — {texto}\n")


# ---------- transcricao ----------
_fw_model = None


def transcrever(audio: np.ndarray) -> str:
    global _fw_model
    audio = audio.astype(np.float32)
    idioma = None if IDIOMA == "auto" else IDIOMA

    if MAC:
        import mlx_whisper

        r = mlx_whisper.transcribe(
            audio, path_or_hf_repo=MODELO, language=idioma,
            condition_on_previous_text=False, no_speech_threshold=0.6,
        )
        return r["text"].strip()

    # Windows / Linux: faster-whisper (usa GPU NVIDIA se houver, senao CPU)
    if _fw_model is None:
        import ctranslate2
        from faster_whisper import WhisperModel

        gpu = ctranslate2.get_cuda_device_count() > 0
        _fw_model = WhisperModel(
            MODELO, device="cuda" if gpu else "cpu", compute_type="float16" if gpu else "int8"
        )
    segs, _ = _fw_model.transcribe(
        audio, language=idioma, condition_on_previous_text=False, vad_filter=True
    )
    return "".join(s.text for s in segs).strip()


def worker():
    while True:
        audio = fila.get()
        dur = len(audio) / SAMPLE_RATE
        # ignora toques acidentais e silencio (evita "alucinacoes" do Whisper)
        if dur < 0.4 or np.sqrt(np.mean(audio**2)) < 0.003:
            status("pronto. segure a tecla para falar.")
            continue
        status(f"… transcrevendo {dur:.1f}s de audio", AMARELO)
        t0 = time.time()
        try:
            texto = transcrever(audio)
        except Exception as e:
            status(f"erro na transcricao: {e}\n", VERMELHO)
            continue
        if not texto:
            status("nada reconhecido. segure a tecla para falar.")
            continue
        registrar(texto)
        if COLAR:
            colar(texto)
        status(f"✓ {time.time() - t0:.1f}s · pronto. segure a tecla para falar.", VERDE)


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
    subprocess.run(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
    return False


def main():
    if MAC and not checar_permissoes_mac():
        return
    print(f"{NEGRITO}Ditado{RESET} · modelo {MODELO} · idioma {IDIOMA}")
    print(f"Historico em {HISTORICO}")
    status("carregando modelo (na primeira vez ele baixa ~1.5 GB)...", AMARELO)
    # aquece o modelo para a primeira transcricao ja ser rapida
    transcrever(np.zeros(SAMPLE_RATE, dtype=np.float32))
    print()
    status(f"pronto. segure [{NOME_TECLA}] para falar, solte para colar. Ctrl+C sai.", VERDE)

    threading.Thread(target=worker, daemon=True).start()
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=callback_audio):
        with keyboard.Listener(on_press=ao_pressionar, on_release=ao_soltar) as l:
            l.join()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nate mais.")
