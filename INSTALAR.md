# Como instalar o Ditado

Fale e o texto aparece onde o cursor estiver. Grátis, e tudo roda no seu computador.

## 1. Instalar (só uma vez)

### Mac (com chip Apple: M1, M2, M3, M4...)

Abra o app **Terminal** (aperte `Cmd + Espaço`, digite "Terminal" e aperte Enter), cole a linha abaixo e aperte Enter:

```sh
curl -LsSf https://raw.githubusercontent.com/Castro-o/ditado/main/install.sh | sh
```

### Windows

Abra o **PowerShell** (menu Iniciar, digite "PowerShell" e aperte Enter), cole a linha abaixo e aperte Enter:

```powershell
irm https://raw.githubusercontent.com/Castro-o/ditado/main/install.ps1 | iex
```

Quando terminar, **feche o Terminal (ou o PowerShell) e abra de novo.**

## 2. Usar

No Terminal (ou PowerShell), digite:

```
ditado
```

Deixe essa janela aberta (pode minimizar). Agora, em qualquer programa:

1. Clique onde quer escrever.
2. **Segure** a tecla **Option da direita** (Mac) ou **Ctrl da direita** (Windows).
3. Fale.
4. Solte a tecla. O texto aparece sozinho.

**Mãos livres:** se não quiser ficar segurando, **toque duas vezes rápido** na mesma tecla. Ele começa a gravar
sozinho. Quando terminar de falar, toque duas vezes de novo para parar e colar o texto.

Para desligar: aperte `Ctrl + C` na janela do Terminal ou feche a janela.

Se você não tiver clicado em nenhum lugar, nada se perde: o texto aparece no Terminal, com data e hora,
e fica salvo no arquivo `historico.md`, dentro da pasta `ditado`.

## Na primeira vez

- Ele baixa o modelo de voz (cerca de 1 GB). Isso acontece só uma vez. Detalhes sobre os modelos em [MODELOS.md](MODELOS.md).
- **No Mac**, o sistema pede permissão para o Terminal usar o **Microfone**, a **Acessibilidade** e o
  **Monitoramento de Entrada**. Libere os três em *Ajustes do Sistema → Privacidade e Segurança*.
  Depois, feche o Terminal por completo (`Cmd + Q`) e abra de novo.

## No Mac: ícone lá em cima

Um microfone aparece na barra de menus, perto do relógio:

- **microfone**: pronto para usar
- **microfone cheio com ondas**: gravando (as ondas acompanham a sua voz)
- **⚠︎ com uma linha reta**: a tecla está apertada, mas o microfone não está ouvindo nada
- **três pontinhos**: escrevendo o texto

Clicando no ícone, você escolhe entre o modo **Preciso** e o **Rápido**, liga ou desliga os sons e abre o histórico.

## Atualizar

Rode de novo o mesmo comando de instalação.
