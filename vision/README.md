# Visão Computacional

## Setup inicial da câmera

Para rodar a fase com a câmera real, crie o ambiente Python uma única vez dentro da pasta `vision/`.

Com `uv`:

```bash
cd vision
uv sync
```

Sem `uv`, usando Python 3.11 ou 3.12 e `pip`:

Linux / macOS:
```bash
cd vision
python3.11 -m venv .venv
.venv/bin/pip install -e .
```

Windows (PowerShell):
```powershell
cd vision
py -3.11 -m venv .venv
.venv\Scripts\pip install -e .
```

O modelo da mão (`hand_landmarker.task`) já está incluído no projeto e a pasta `vision/` já tem um `.gdignore` para a Godot ignorar a `.venv`. Depois disso não precisa rodar nada no terminal, basta abrir o projeto na Godot.
