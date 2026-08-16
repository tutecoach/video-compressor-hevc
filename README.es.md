# Video Compressor & Real-Time Dashboard (v2.0) 🎬⚡

[![CI](https://github.com/tutecoach/video-compressor-hevc/actions/workflows/ci.yml/badge.svg)](https://github.com/tutecoach/video-compressor-hevc/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Supported-green.svg)](https://ffmpeg.org/)
[![Code style: standard](https://img.shields.io/badge/code%20style-pep8-green.svg)](https://www.python.org/dev/peps/pep-0008/)

> 🌐 **[Read this documentation in English](README.md)**

Sistema local automatizado para recomprimir lotes de video a **H.265/HEVC** con un pipeline estricto de control de calidad (QA) de 5 pasos y un panel de control web en tiempo real con zero dependencias externas.

---

## 📌 Características Principales

- 🚀 **Compresión Inteligente H.265/HEVC**: Reducción drástica del tamaño de archivo (típicamente 50%–75%) preservando la calidad visual con CRF configurable y presets optimizados.
- 🛡️ **Pipeline de Control de Calidad de 5 Pasos**: Verificación rigurosa antes de alterar o reemplazar cualquier archivo original para evitar corrupción y pérdida de datos.
- 🔄 **Reemplazo Atómico con Backup Seguro**: El archivo original se traslada automáticamente a `_originals_backup/` y el archivo comprimido ocupa su lugar de forma atómica en el mismo sistema de archivos.
- 📊 **Panel Web en Tiempo Real**: Dashboard interactivo servido localmente que muestra KPIs de ahorro de almacenamiento, velocidad de codificación (x2.0), FPS, ETA, logs y reproductor de vista previa para archivos procesados.
- ⚡ **Aceleración por Hardware Opcional**: Compatible con `libx265` (software de alta eficiencia) y codificadores acelerados por GPU (`hevc_nvenc`, `hevc_qsv`, `hevc_amf`, `hevc_videotoolbox`).
- 🪶 **Zero Dependencias Externas de Python**: Corre 100% sobre la biblioteca estándar de Python (`http.server`, `subprocess`, `threading`, `sqlite3`/JSON state). Solo requiere el binario de **FFmpeg** en el sistema.

---

## 🏗️ Pipeline de Control de Calidad (5 Pasos)

Para garantizar integridad absoluta en el almacenamiento del usuario:

```mermaid
flowchart TD
    A[Video Original] --> B[1. Compresión a .tmp_compress.mp4]
    B --> C{Paso B: Exit Code == 0?}
    C -- No --> ERR[Marcar Error y Eliminar .tmp]
    C -- Sí --> D{Paso C: Decodificación Completa OK?\n'ffmpeg -v error -f null -'}
    D -- No (Corrupto) --> ERR
    D -- Sí --> E{Paso D: Duración coincide?\n'Delta <= 0.5s'}
    E -- No --> ERR
    E -- Sí --> F{Paso E: Es más liviano?\n'Size_tmp < Size_orig'}
    F -- No --> G[Descartar .tmp y Mantener Original]
    F -- Sí --> H[Paso F: Mover Original a Backup y Reemplazo Atómico]
    H --> I[Estado: Completado Exitosamente]
```

---

## 📋 Requisitos del Sistema

1. **Python 3.9+** ([python.org](https://www.python.org/))
2. **FFmpeg** (incluye `ffmpeg` y `ffprobe` en el `PATH` del sistema):
   - **Windows**: `winget install Gyan.FFmpeg`
   - **macOS**: `brew install ffmpeg`
   - **Linux (Ubuntu/Debian)**: `sudo apt update && sudo apt install ffmpeg`

Verifica la disponibilidad con:
```bash
ffmpeg -version
ffprobe -version
```

---

## 🚀 Guía de Inicio Rápido

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/tutecoach/video-compressor-hevc.git
   cd video-compressor-hevc
   ```

2. **Ejecutar el escáner y dashboard:**
   ```bash
   python compressor_app.py --dir "/ruta/a/tus/videos"
   ```

3. **Abrir el Panel de Control:**
   El navegador se abrirá automáticamente en `http://localhost:8080`. Podrás revisar la cola de videos, métricas estimadas y presionar **Iniciar**.

---

## ⚙️ Opciones de Línea de Comandos

| Parámetro | Valor por Defecto | Descripción |
|---|---|---|
| `--dir` | *(Requerido)* | Directorio raíz a escanear recursivamente |
| `--port` | `8080` | Puerto HTTP para el dashboard web |
| `--crf` | `24` | Factor de Calidad Constante (18–28; menor = mayor calidad) |
| `--preset` | `medium` | Preset de codificación (`ultrafast` … `veryslow`) |
| `--encoder` | `libx265` | `libx265` (CPU) o `hevc_nvenc`, `hevc_qsv`, `hevc_amf` (GPU) |
| `--extensions` | `.mp4,.mov,.mkv,.avi` | Extensiones de video a incluir |
| `--min-size-mb` | `5.0` | Tamaño mínimo de archivo en MB a procesar |
| `--no-skip-hevc` | `False` | Fuerza el reprocesamiento de videos que ya están en HEVC |
| `--no-backup` | `False` | Elimina el original en lugar de moverlo a `_originals_backup/` |
| `--dry-run` | `False` | Escanea y puebla el panel sin modificar ningún archivo |
| `--auto-start` | `False` | Inicia la compresión inmediatamente sin esperar confirmación |

---

## 🧪 Pruebas Unitarias

El proyecto incluye pruebas unitarias para todas las funciones puras del pipeline (análisis de progreso, cálculo de tasas de compresión, parsing de streams y validaciones):

```bash
# Con unittest estándar
python -m unittest test_compressor.py

# Con pytest
pip install pytest
pytest test_compressor.py -v
```

---

## 👤 Autor

**tutecoach**
- GitHub: [@tutecoach](https://github.com/tutecoach)
- Repositorio: [video-compressor-hevc](https://github.com/tutecoach/video-compressor-hevc)

---

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Consulta el archivo [LICENSE](LICENSE) para más detalles.
