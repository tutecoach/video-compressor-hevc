#!/usr/bin/env python3
"""
start.py - Lanzador inteligente del Video Compressor
Ejecuta este script para iniciar la compresion sin pasos manuales.

Uso:
    python start.py          # Inicia normalmente (continua desde donde quedo)
    python start.py --force  # Reprocesa todo desde cero
"""

import os
import sys
import json
import socket
import subprocess
import argparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(SCRIPT_DIR, "compressor_state.json")
COMPRESSOR = os.path.join(SCRIPT_DIR, "compressor_app.py")
DEFAULT_PORT = 8080
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi"}


def _cprint(color, text):
    codes = {"green": "\033[92m", "yellow": "\033[93m", "red": "\033[91m", "cyan": "\033[96m", "bold": "\033[1m", "reset": "\033[0m"}
    print(f"{codes.get(color,'')}{text}{codes['reset']}")


def check_server_running(port):
    """Returns True if something is already listening on the port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        try:
            s.connect(("127.0.0.1", port))
            return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False


def clean_temp_files():
    """Remove any orphaned .tmp_compress.mp4 files left by interrupted runs."""
    removed = []
    for root, dirs, files in os.walk(SCRIPT_DIR):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "_originals_backup"]
        for f in files:
            if f.endswith(".tmp_compress.mp4"):
                path = os.path.join(root, f)
                try:
                    os.remove(path)
                    removed.append(os.path.relpath(path, SCRIPT_DIR))
                except Exception as e:
                    _cprint("yellow", f"  - No se pudo eliminar {path}: {e}")
    return removed


def clean_stale_state():
    """
    Elimina entradas 'skipped' del estado para videos que siguen en disco
    con el mismo tamano (es decir, nunca fueron comprimidos realmente).
    Esto cubre el caso donde un video fue omitido como 'Ya HEVC' bajo la
    logica anterior, pero ahora califica para recompresion por bitrate alto.
    """
    if not os.path.exists(STATE_FILE):
        return [], []

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        return [], []

    skipped = state.get("skipped", [])
    results = state.get("results", {})
    removed_skipped = []

    new_skipped = []
    for rel in skipped:
        full_path = os.path.join(SCRIPT_DIR, rel)
        if not os.path.exists(full_path):
            new_skipped.append(rel)
            continue

        res = results.get(rel, {})
        orig = res.get("original_size", 0)
        comp = res.get("compressed_size", 0)
        current_size = os.path.getsize(full_path)

        if orig == comp or (comp == current_size and orig == current_size):
            removed_skipped.append(rel)
        else:
            new_skipped.append(rel)

    if removed_skipped:
        state["skipped"] = new_skipped
        for rel in removed_skipped:
            results.pop(rel, None)
        state["results"] = results
        try:
            with open(STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            _cprint("yellow", f"  - No se pudo actualizar el estado: {e}")

    return removed_skipped, new_skipped


def count_pending(state_file):
    """Count how many videos on disk have not been completed yet."""
    completed = set()
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                s = json.load(f)
                completed = set(s.get("completed", []))
        except Exception:
            pass

    total = 0
    pending = 0
    for root, dirs, files in os.walk(SCRIPT_DIR):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "_originals_backup"]
        for f in files:
            ext = os.path.splitext(f)[1].lower()
            if ext in VIDEO_EXTS and not f.endswith(".tmp_compress.mp4"):
                total += 1
                rel = os.path.relpath(os.path.join(root, f), SCRIPT_DIR)
                if rel not in completed:
                    pending += 1
    return total, pending


def main():
    parser = argparse.ArgumentParser(description="Lanzador inteligente del Video Compressor HEVC")
    parser.add_argument("--force", action="store_true", help="Reprocesar todo desde cero, ignorando el estado previo")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Puerto del dashboard (default: {DEFAULT_PORT})")
    parser.add_argument("--dry-run", action="store_true", help="Simular sin modificar archivos")
    args = parser.parse_args()

    print()
    _cprint("bold", "===================================================")
    _cprint("bold", "  Video Compressor HEVC - Lanzador Inteligente")
    _cprint("bold", "===================================================")
    print()

    # -- 1. Check if already running
    if check_server_running(args.port):
        _cprint("yellow", f"El compresor ya esta corriendo en http://localhost:{args.port}")
        print("   Abri el dashboard para ver el estado actual.")
        import webbrowser
        webbrowser.open(f"http://localhost:{args.port}")
        sys.exit(0)

    # -- 2. Clean orphaned temp files
    removed_tmp = clean_temp_files()
    if removed_tmp:
        _cprint("yellow", f"[limpieza] Archivos temporales eliminados ({len(removed_tmp)}):")
        for r in removed_tmp:
            print(f"   - {r}")
    else:
        _cprint("green", "[ok] Sin archivos temporales huerfanos")

    # -- 3. Clean stale skipped entries
    if not args.force:
        removed_skipped, _ = clean_stale_state()
        if removed_skipped:
            _cprint("yellow", f"[estado] Videos re-encolados para evaluacion ({len(removed_skipped)}):")
            for r in removed_skipped:
                print(f"   - {r}")
        else:
            _cprint("green", "[ok] Estado persistido limpio")

    # -- 4. Count pending
    total, pending = count_pending(STATE_FILE if not args.force else "")
    print()
    if pending == 0:
        _cprint("green", f"[ok] Todos los videos ya estan procesados ({total} en total)")
        print("   No hay nada nuevo que comprimir.")
        print()
        sys.exit(0)
    else:
        _cprint("cyan", f"[cola] Videos detectados: {total} total, {pending} por procesar")

    # -- 5. Build compressor command
    cmd = [sys.executable, COMPRESSOR, "--auto-start", "--no-browser"]
    if args.force:
        cmd.append("--force")
    if args.dry_run:
        cmd.append("--dry-run")
    if args.port != DEFAULT_PORT:
        cmd.extend(["--port", str(args.port)])

    print()
    _cprint("green", f"Iniciando compresor...")
    print(f"   Dashboard: http://localhost:{args.port}")
    if args.dry_run:
        _cprint("yellow", "   [MODO DRY-RUN - no se modificaran archivos]")
    if args.force:
        _cprint("yellow", "   [MODO FORCE - se reprocesara todo desde cero]")
    print()
    _cprint("bold", "===================================================")
    print()

    # -- 6. Launch
    try:
        subprocess.run(cmd)
    except KeyboardInterrupt:
        print("\nDetenido por el usuario.")


if __name__ == "__main__":
    main()
