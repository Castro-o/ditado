#!/bin/sh
# Instalador do Ditado para macOS. Uso:
#   pasta recebida (ZIP):   sh install.sh   (de dentro da pasta, ou arrastando o arquivo para o Terminal)
#   repositorio publico:    curl -LsSf https://raw.githubusercontent.com/Castro-o/ditado/main/install.sh | sh
# Rodar de novo atualiza para a versao mais nova.
set -e

REPO="https://github.com/Castro-o/ditado"
PASTA="$HOME/ditado"

echo "==> Instalando o Ditado em $PASTA"

if [ "$(uname -s)" != "Darwin" ]; then
  echo "Este instalador e para macOS. No Windows, use o install.ps1 (veja o README)."
  exit 1
fi
if [ "$(uname -m)" != "arm64" ]; then
  echo "Aviso: o Ditado foi feito para Macs com chip Apple (M1 ou mais novo). Em Mac Intel ele nao vai funcionar."
  exit 1
fi

# 1. uv (instala o Python e as dependencias sozinho)
if ! command -v uv >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ]; then
  echo "==> Instalando o uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV="$(command -v uv 2>/dev/null || echo "$HOME/.local/bin/uv")"

# 2. pega os arquivos: da pasta onde este instalador esta (ZIP recebido) ou do GitHub
ORIGEM="$(cd "$(dirname "$0")" 2>/dev/null && pwd)"
mkdir -p "$PASTA"
if [ "$(basename "$0")" = "install.sh" ] && [ -f "$ORIGEM/ditado.py" ]; then
  if [ "$ORIGEM" != "$PASTA" ]; then
    echo "==> Copiando arquivos de $ORIGEM"
    # copia tudo, mas nunca apaga o historico e as configuracoes de quem ja usa
    cp -R "$ORIGEM"/. "$PASTA"/
  fi
else
  echo "==> Baixando do GitHub"
  TMP="$(mktemp -d)"
  curl -LsSf "${DITADO_TAR:-$REPO/archive/refs/heads/main.tar.gz}" | tar -xz -C "$TMP"
  cp -R "$TMP"/ditado-main/. "$PASTA"/
  rm -rf "$TMP"
fi
# arquivos vindos da internet ficam "em quarentena" e o macOS bloqueia o duplo clique
xattr -dr com.apple.quarantine "$PASTA" 2>/dev/null || true
chmod +x "$PASTA/Abrir Ditado.command"

# 3. comando "ditado" no terminal
LINHA="alias ditado=\"$UV run $PASTA/ditado.py\""
RC="$HOME/.zshrc"
touch "$RC"
if grep -q "alias ditado=" "$RC"; then
  sed -i '' "s|^alias ditado=.*|$LINHA|" "$RC"
else
  printf '\n# Ditado por voz\n%s\n' "$LINHA" >> "$RC"
fi

# 4. ja baixa as dependencias agora, para o primeiro uso ser rapido
echo "==> Baixando dependencias (pode levar alguns minutos)"
"$UV" sync --script "$PASTA/ditado.py" >/dev/null 2>&1 || true

cat <<EOF

Pronto! Feche este Terminal, abra um novo e digite:

    ditado

Na primeira vez:
  - ele baixa o modelo de voz (~1,5 GB), so uma vez;
  - o macOS vai pedir permissoes para o Terminal (Microfone, Acessibilidade e
    Monitoramento de Entrada). Libere, feche o Terminal (Cmd+Q) e abra de novo.

Depois e so segurar a tecla Option da direita, falar e soltar.
EOF
