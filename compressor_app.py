#!/usr/bin/env python3
"""
Video Compressor v2.0 - Backend & Servidor Local
Panel de control y motor de optimización H.265/HEVC con QC estricto de 5 pasos.
"""

import os
import sys
import json
import time
import shutil
import signal
import argparse
import tempfile
import threading
import subprocess
import urllib.parse
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# ---------------------------------------------------------
# 1. Funciones Puras y Utilidades
# ---------------------------------------------------------

def format_bytes(bytes_val):
    if bytes_val is None:
        return "0.00 B"
    try:
        bytes_val = float(bytes_val)
    except (ValueError, TypeError):
        return "0.00 B"

    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    unit_idx = 0
    while bytes_val >= 1024.0 and unit_idx < len(units) - 1:
        bytes_val /= 1024.0
        unit_idx += 1
    return f"{bytes_val:.2f} {units[unit_idx]}"

def format_duration(seconds):
    try:
        seconds = float(seconds)
        mins, secs = divmod(int(seconds), 60)
        hrs, mins = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs:02d}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"
    except Exception:
        return "00:00"

def parse_range_header(range_header, file_size):
    if not range_header or not range_header.startswith("bytes="):
        return None
    try:
        range_str = range_header.replace("bytes=", "").strip()
        parts = range_str.split("-")
        start_str = parts[0].strip()
        end_str = parts[1].strip() if len(parts) > 1 else ""

        if not start_str and not end_str:
            return None

        if start_str:
            start = int(start_str)
            end = int(end_str) if end_str else file_size - 1
        else:
            length = int(end_str)
            start = max(0, file_size - length)
            end = file_size - 1

        if start > end or start >= file_size or start < 0:
            return None

        end = min(end, file_size - 1)
        return (start, end, end - start + 1)
    except Exception:
        return None

def is_video_hevc(codec_name):
    if not codec_name:
        return False
    return str(codec_name).strip().lower() in {"hevc", "h265", "x265"}

def get_bitrate_threshold(width, height):
    """
    Returns the maximum acceptable bitrate (in bps) for a given resolution.
    Videos exceeding this threshold are candidates for recompression.
    Thresholds: <=720p: 10 Mbps, <=1080p: 15 Mbps, <=4K: 25 Mbps, >4K: 35 Mbps
    """
    pixels = (width or 0) * (height or 0)
    if pixels <= 0:
        return 15_000_000  # Default to 1080p threshold if resolution unknown
    if pixels <= 921_600:    # 1280x720 = 720p
        return 10_000_000
    if pixels <= 2_073_600:  # 1920x1080 = 1080p
        return 15_000_000
    if pixels <= 8_294_400:  # 3840x2160 = 4K
        return 25_000_000
    return 35_000_000        # >4K

def get_resolution_label(width, height):
    """Returns a human-readable resolution label."""
    pixels = (width or 0) * (height or 0)
    if pixels <= 0:
        return "desconocida"
    if pixels <= 921_600:
        return "720p"
    if pixels <= 2_073_600:
        return "1080p"
    if pixels <= 8_294_400:
        return "4K"
    return ">4K"

def should_recompress_hevc(codec, bitrate_bps, width, height):
    """
    Determines if an HEVC video should be recompressed based on its bitrate
    relative to its resolution threshold.
    Returns: (should_recompress, reason_str, threshold_bps)
    """
    if not is_video_hevc(codec) or not bitrate_bps or bitrate_bps <= 0:
        return False, "", 0
    threshold = get_bitrate_threshold(width, height)
    if bitrate_bps > threshold:
        res_label = get_resolution_label(width, height)
        br_mbps = bitrate_bps / 1_000_000
        thr_mbps = threshold / 1_000_000
        reason = f"Bitrate {br_mbps:.1f} Mbps > umbral {thr_mbps:.0f} Mbps ({res_label})"
        return True, reason, threshold
    return False, "", threshold


def compute_kpis(files):
    total_files = len(files)
    completed_count = 0
    failed_count = 0
    skipped_count = 0
    queued_count = 0
    encoding_count = 0

    total_orig = 0
    total_current = 0

    for f in files:
        orig = f.get("original_size", 0) or 0
        comp = f.get("compressed_size")
        st = f.get("status", "queued")

        total_orig += orig

        if st == "completed":
            completed_count += 1
            total_current += (comp if comp is not None else orig)
        elif st == "failed":
            failed_count += 1
            total_current += orig
        elif st == "skipped":
            skipped_count += 1
            total_current += orig
        elif st == "encoding":
            encoding_count += 1
            total_current += orig
        else:
            queued_count += 1
            total_current += orig

    saved = max(0, total_orig - total_current)
    saved_pct = (saved / total_orig * 100.0) if total_orig > 0 else 0.0

    return {
        "total_files": total_files,
        "completed_count": completed_count,
        "failed_count": failed_count,
        "skipped_count": skipped_count,
        "queued_count": queued_count,
        "encoding_count": encoding_count,
        "total_original_bytes": total_orig,
        "total_current_bytes": total_current,
        "total_saved_bytes": saved,
        "saved_percent": round(saved_pct, 2)
    }

def safe_atomic_replace(src, dst, max_retries=10, delay=0.3):
    """
    Safely replaces dst with src on Windows/POSIX with retry loop
    to handle transient locks from AV/indexers/recent subprocesses.
    """
    time.sleep(0.1)
    last_err = None
    for attempt in range(max_retries):
        try:
            os.replace(src, dst)
            return True
        except (PermissionError, OSError) as e:
            last_err = e
            time.sleep(delay)

    # Last resort fallback on Windows
    try:
        if os.path.exists(dst):
            os.remove(dst)
        shutil.move(src, dst)
        return True
    except Exception:
        if last_err:
            raise last_err
        raise

def sanitize_path(base_dir, requested_path):
    try:
        unquoted = urllib.parse.unquote(requested_path)
        # Normalize and resolve relative path
        abs_base = os.path.abspath(base_dir)
        full_path = os.path.abspath(os.path.join(abs_base, unquoted.lstrip("/\\")))
        # Check boundary
        if os.path.commonpath([abs_base]) == os.path.commonpath([abs_base, full_path]):
            return full_path
        return None
    except Exception:
        return None

def validate_config(crf=24, preset="medium", encoder="libx265", min_size_mb=5.0):
    valid_presets = {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}
    valid_encoders = {"libx265", "hevc_nvenc", "hevc_qsv", "hevc_amf", "hevc_videotoolbox"}

    crf = max(0, min(51, int(crf))) if isinstance(crf, (int, float)) else 24
    preset = preset if preset in valid_presets else "medium"
    encoder = encoder if encoder in valid_encoders else "libx265"
    min_size_mb = max(0.0, float(min_size_mb)) if isinstance(min_size_mb, (int, float)) else 5.0

    return {
        "crf": crf,
        "preset": preset,
        "encoder": encoder,
        "min_size_mb": min_size_mb
    }

def generate_csv_report(files):
    lines = [
        "Filename,Relative Path,Original Size,Compressed Size,Saved Bytes,Saved Percent,Codec,Duration,Status,Error Reason"
    ]
    for f in files:
        orig = f.get("original_size", 0) or 0
        comp = f.get("compressed_size")
        comp_str = str(comp) if comp is not None else ""
        saved = (orig - comp) if comp is not None else 0
        saved_pct = f"{(saved / orig * 100.0):.1f}%" if orig > 0 and comp is not None else "0.0%"
        
        name = f.get("name", "").replace('"', '""')
        rel = f.get("rel_path", "").replace('"', '""')
        codec = f.get("codec", "unknown")
        dur = format_duration(f.get("duration", 0))
        st = f.get("status", "")
        err = f.get("error_reason", "").replace('"', '""')

        lines.append(f'"{name}","{rel}",{orig},{comp_str},{saved},"{saved_pct}","{codec}","{dur}","{st}","{err}"')
    return "\n".join(lines)


# ---------------------------------------------------------
# 2. Motor de Compresión y Estado
# ---------------------------------------------------------

class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

class CompressorEngine:
    def __init__(self, config):
        self.config = config
        self.base_dir = os.path.abspath(config["dir"])
        self.backup_dir = os.path.join(self.base_dir, "_originals_backup")
        self.state_file = os.path.join(self.base_dir, "compressor_state.json")
        self.log_file = os.path.join(self.base_dir, "compressor.log")

        self.lock = threading.RLock()
        self.pause_event = threading.Event()
        self.pause_event.set() # Default is running (not paused)

        self.stop_requested = False
        self.skip_current_requested = False
        self.is_running = False
        self.is_paused = False

        self.current_process = None
        self.worker_thread = None

        self.app_state = {
            "config": {
                "dir": self.base_dir,
                "crf": config["crf"],
                "preset": config["preset"],
                "encoder": config["encoder"],
                "dry_run": config.get("dry_run", False),
                "backup_enabled": not config.get("no_backup", False),
                "skip_hevc": not config.get("no_skip_hevc", False),
                "recompress_hevc_crf": 22
            },
            "status": "idle", # idle, running, paused, stopped, finished
            "status_label": "Listo para iniciar",
            "is_finished": False,
            "kpis": compute_kpis([]),
            "current_file": None,
            "files": []
        }

    def log(self, message):
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{ts}] {message}\n"
        print(f"[{ts}] {message}")
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_line)
        except Exception:
            pass

    def load_persisted_state(self):
        if self.config.get("force", False) or not os.path.exists(self.state_file):
            return {}
        try:
            with open(self.state_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            self.log(f"Aviso: No se pudo leer {self.state_file}: {e}")
            return {}

    def save_persisted_state(self):
        try:
            persisted = {
                "updated_at": time.time(),
                "completed": [f["rel_path"] for f in self.app_state["files"] if f["status"] == "completed"],
                "skipped": [f["rel_path"] for f in self.app_state["files"] if f["status"] == "skipped"],
                "failed": {f["rel_path"]: f.get("error_reason", "") for f in self.app_state["files"] if f["status"] == "failed"},
                "results": {
                    f["rel_path"]: {
                        "compressed_size": f.get("compressed_size"),
                        "original_size": f.get("original_size")
                    } for f in self.app_state["files"] if f["status"] in ("completed", "skipped")
                }
            }
            tmp_state = self.state_file + ".tmp"
            with open(tmp_state, "w", encoding="utf-8") as f:
                json.dump(persisted, f, indent=2)
            safe_atomic_replace(tmp_state, self.state_file)
        except Exception as e:
            self.log(f"Error al persistir estado: {e}")

    def probe_video(self, file_path):
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration,size,bit_rate",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,duration",
            "-of", "json", file_path
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            data = json.loads(res.stdout)
            format_data = data.get("format", {})
            try:
                duration = float(format_data.get("duration", 0))
            except (ValueError, TypeError):
                duration = 0.0

            streams = data.get("streams", [])
            video_stream = next((s for s in streams if s.get("codec_name") in ["h264", "hevc", "h265", "vp9", "av1", "mpeg4"]), streams[0] if streams else {})

            if duration <= 0:
                for s in streams:
                    try:
                        d = float(s.get("duration", 0))
                        if d > 0:
                            duration = d
                            break
                    except (ValueError, TypeError):
                        pass

            size = int(format_data.get("size", os.path.getsize(file_path)))
            codec = video_stream.get("codec_name", "unknown")
            width = video_stream.get("width", 0)
            height = video_stream.get("height", 0)
            try:
                bitrate = int(format_data.get("bit_rate", 0))
            except (ValueError, TypeError):
                bitrate = 0

            return {
                "duration": duration,
                "size": size,
                "codec": codec,
                "width": width,
                "height": height,
                "bitrate": bitrate
            }
        except Exception as e:
            return {
                "duration": 0,
                "size": os.path.getsize(file_path) if os.path.exists(file_path) else 0,
                "codec": "unknown",
                "width": 0,
                "height": 0,
                "bitrate": 0,
                "error": str(e)
            }

    def scan_files(self):
        raw_exts = self.config.get("extensions", ".mp4,.mov,.mkv,.avi")
        valid_exts = {e.strip().lower() if e.strip().startswith(".") else f".{e.strip().lower()}" for e in raw_exts.split(",")}
        min_bytes = self.config.get("min_size_mb", 5.0) * 1024 * 1024
        skip_hevc = not self.config.get("no_skip_hevc", False)

        persisted = self.load_persisted_state()
        persisted_completed = set(persisted.get("completed", []))
        persisted_skipped = set(persisted.get("skipped", []))
        persisted_failed = persisted.get("failed", {})
        persisted_results = persisted.get("results", {})

        file_entries = []

        for root, dirs, files in os.walk(self.base_dir):
            # Exclude special internal dirs
            if "_originals_backup" in dirs:
                dirs.remove("_originals_backup")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if ".git" in dirs:
                dirs.remove(".git")

            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in valid_exts and not f.endswith(".tmp_compress.mp4") and not f.startswith("."):
                    full_path = os.path.join(root, f)
                    rel_path = os.path.relpath(full_path, self.base_dir)
                    try:
                        size = os.path.getsize(full_path)
                    except Exception:
                        continue

                    # Filter by minimum size
                    if size < min_bytes:
                        continue

                    info = self.probe_video(full_path)
                    codec = info.get("codec", "unknown")
                    duration = info.get("duration", 0)
                    bitrate_bps = info.get("bitrate", 0)
                    vid_width = info.get("width", 0)
                    vid_height = info.get("height", 0)

                    status = "queued"
                    status_label = "En cola"
                    comp_size = None
                    err_reason = ""
                    recompress_reason = ""
                    is_hevc_recompress = False

                    if rel_path in persisted_completed:
                        status = "completed"
                        status_label = "Completado (previo)"
                        comp_size = persisted_results.get(rel_path, {}).get("compressed_size", size)
                    elif rel_path in persisted_skipped:
                        status = "skipped"
                        status_label = "Omitido"
                    elif rel_path in persisted_failed:
                        status = "failed"
                        status_label = "Error previo"
                        err_reason = persisted_failed.get(rel_path, "")
                    elif skip_hevc and is_video_hevc(codec):
                        # Check if HEVC video has high bitrate and should be recompressed
                        needs_recompress, reason, threshold = should_recompress_hevc(
                            codec, bitrate_bps, vid_width, vid_height
                        )
                        if needs_recompress:
                            status = "queued"
                            status_label = "HEVC Optimización"
                            recompress_reason = reason
                            is_hevc_recompress = True
                        else:
                            status = "skipped"
                            status_label = "Omitido (Ya HEVC)"
                            comp_size = size

                    file_entries.append({
                        "id": len(file_entries) + 1,
                        "name": f,
                        "full_path": full_path,
                        "rel_path": rel_path,
                        "original_size": size,
                        "compressed_size": comp_size,
                        "codec": codec,
                        "duration": duration,
                        "width": vid_width,
                        "height": vid_height,
                        "bitrate_bps": bitrate_bps,
                        "recompress_reason": recompress_reason,
                        "is_hevc_recompress": is_hevc_recompress,
                        "status": status,
                        "status_label": status_label,
                        "progress_percent": 0.0,
                        "error_reason": err_reason
                    })

        with self.lock:
            self.app_state["files"] = file_entries
            self.app_state["kpis"] = compute_kpis(file_entries)
            self.log(f"Escaneo finalizado: {len(file_entries)} archivos detectados.")

    def start_worker(self):
        with self.lock:
            if self.is_running:
                return
            self.is_running = True
            self.stop_requested = False
            self.app_state["status"] = "running"
            self.app_state["status_label"] = "Procesando videos"
            self.pause_event.set()
            self.is_paused = False

            self.worker_thread = threading.Thread(target=self._run_queue, daemon=True)
            self.worker_thread.start()

    def pause(self):
        with self.lock:
            if self.is_running and not self.is_paused:
                self.is_paused = True
                self.pause_event.clear()
                self.app_state["status"] = "paused"
                self.app_state["status_label"] = "Pausado"
                self.log("Proceso pausado por el usuario.")

    def resume(self):
        with self.lock:
            if self.is_running and self.is_paused:
                self.is_paused = False
                self.pause_event.set()
                self.app_state["status"] = "running"
                self.app_state["status_label"] = "Reanudando procesamiento"
                self.log("Proceso reanudado por el usuario.")

    def skip_current(self):
        with self.lock:
            self.skip_current_requested = True
            if self.current_process and self.current_process.poll() is None:
                try:
                    self.current_process.terminate()
                except Exception:
                    pass
            self.log("Salto de archivo solicitado.")

    def stop(self):
        with self.lock:
            self.stop_requested = True
            self.is_running = False
            self.app_state["status"] = "stopped"
            self.app_state["status_label"] = "Detenido por usuario"
            self.pause_event.set() # Unblock if waiting
            if self.current_process and self.current_process.poll() is None:
                try:
                    self.current_process.terminate()
                except Exception:
                    pass
            self.log("Proceso detenido.")

    def retry_errors(self):
        with self.lock:
            for f in self.app_state["files"]:
                if f["status"] == "failed":
                    f["status"] = "queued"
                    f["status_label"] = "En cola (Reintento)"
                    f["error_reason"] = ""
                    f["progress_percent"] = 0.0
            self.app_state["kpis"] = compute_kpis(self.app_state["files"])
            self.save_persisted_state()
            self.log("Errores marcados para reintento.")
        if not self.is_running:
            self.start_worker()

    def _run_queue(self):
        if not self.app_state["files"]:
            self.scan_files()

        while True:
            # Pick next queued file
            with self.lock:
                if self.stop_requested:
                    break
                pending = [f for f in self.app_state["files"] if f["status"] == "queued"]
                if not pending:
                    self.app_state["is_finished"] = True
                    self.app_state["status"] = "finished"
                    self.app_state["status_label"] = "Cola completa finalizada"
                    self.app_state["current_file"] = None
                    self.is_running = False
                    self.log("Compresión de cola completada.")
                    break
                current_item = pending[0]
                current_item["status"] = "encoding"
                current_item["status_label"] = "Codificando"
                current_item["progress_percent"] = 0.0
                self.app_state["kpis"] = compute_kpis(self.app_state["files"])

            self._process_single_file(current_item)

            # Persist state after each file
            with self.lock:
                self.app_state["kpis"] = compute_kpis(self.app_state["files"])
                self.save_persisted_state()

        with self.lock:
            self.is_running = False
            self.app_state["current_file"] = None

    def _process_single_file(self, file_info):
        full_path = file_info["full_path"]
        rel_path = file_info["rel_path"]
        orig_size = file_info["original_size"]
        duration = file_info["duration"]
        tmp_path = full_path + ".tmp_compress.mp4"

        # Check dry run mode
        if self.config.get("dry_run", False):
            time.sleep(0.5)
            with self.lock:
                file_info["status"] = "completed"
                file_info["status_label"] = "[Dry Run] Simulado"
                file_info["progress_percent"] = 100.0
                file_info["compressed_size"] = int(orig_size * 0.45)
            return

        # Check free disk space: require at least 1.2x original size free
        try:
            free_bytes = shutil.disk_usage(os.path.dirname(full_path)).free
            if free_bytes < (orig_size * 1.2):
                with self.lock:
                    file_info["status"] = "failed"
                    file_info["status_label"] = "Sin espacio en disco"
                    file_info["error_reason"] = f"Espacio insuficiente: {format_bytes(free_bytes)} libre vs {format_bytes(orig_size * 1.2)} requerido."
                self.log(f"Error espacio en disco para {rel_path}")
                return
        except Exception as e:
            self.log(f"Aviso al chequear espacio: {e}")

        # Setup active file state in app_state
        with self.lock:
            self.skip_current_requested = False
            self.app_state["current_file"] = {
                "id": file_info["id"],
                "name": file_info["name"],
                "rel_path": rel_path,
                "original_size": orig_size,
                "progress_percent": 0.0,
                "speed": "0.00x",
                "fps": "0",
                "bitrate": "0 kb/s",
                "duration_str": format_duration(duration),
                "eta": "Calculando...",
                "status": "encoding",
                "status_label": "Paso 1: Codificando HEVC",
                "stage": 1
            }

        # Build FFmpeg command
        encoder = self.config.get("encoder", "libx265")
        preset = self.config.get("preset", "medium")

        # Use more conservative CRF for HEVC→HEVC recompression to protect quality
        is_hevc_recompress = file_info.get("is_hevc_recompress", False)
        if is_hevc_recompress:
            crf = str(self.app_state["config"].get("recompress_hevc_crf", 22))
        else:
            crf = str(self.config.get("crf", 24))

        cmd = [
            "ffmpeg", "-nostdin", "-y",
            "-i", full_path,
            "-c:v", encoder,
        ]

        if encoder == "libx265":
            cmd.extend(["-crf", crf, "-preset", preset])
        elif encoder == "hevc_nvenc":
            cmd.extend(["-cq", crf, "-preset", "p4"])
        elif encoder == "hevc_qsv":
            cmd.extend(["-global_quality", crf, "-preset", preset])
        elif encoder == "hevc_amf":
            cmd.extend(["-rc", "cqp", "-qp_p", crf, "-quality", "balanced"])
        elif encoder == "hevc_videotoolbox":
            cmd.extend(["-q:v", str(max(1, min(100, int(100 - int(crf) * 1.8))))])

        cmd.extend([
            "-c:a", "copy",
            "-c:s", "copy",
            "-progress", "pipe:1",
            "-nostats",
            tmp_path
        ])

        start_time = time.time()
        recompress_label = " [HEVC Recompresión]" if is_hevc_recompress else ""
        reason_log = f" ({file_info.get('recompress_reason', '')})" if is_hevc_recompress else ""
        self.log(f"Iniciando compresión de {rel_path} con {encoder} (CRF {crf}){recompress_label}{reason_log}")

        try:
            self.current_process = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1
            )
        except Exception as e:
            with self.lock:
                file_info["status"] = "failed"
                file_info["status_label"] = "Error al lanzar FFmpeg"
                file_info["error_reason"] = str(e)
            return

        # Read FFmpeg progress
        while True:
            # Handle pause
            self.pause_event.wait()

            if self.stop_requested or self.skip_current_requested:
                try:
                    self.current_process.terminate()
                    self.current_process.wait(timeout=2)
                except Exception:
                    pass
                break

            line = self.current_process.stdout.readline()
            if not line and self.current_process.poll() is not None:
                break

            if line:
                parts = line.strip().split("=", 1)
                if len(parts) == 2:
                    k, v = parts[0].strip(), parts[1].strip()
                    curr_sec = None

                    if k in ("out_time_us", "out_time_ms"):
                        try:
                            val = float(v)
                            if val > 0:
                                if k == "out_time_us" or val > (duration * 10000):
                                    curr_sec = val / 1000000.0
                                else:
                                    curr_sec = val / 1000.0
                        except Exception:
                            pass
                    elif k == "out_time":
                        try:
                            t_parts = v.split(":")
                            if len(t_parts) == 3:
                                curr_sec = float(t_parts[0]) * 3600 + float(t_parts[1]) * 60 + float(t_parts[2])
                        except Exception:
                            pass

                    if curr_sec is not None and duration > 0:
                        pct = min(99.9, max(0.0, (curr_sec / duration) * 100.0))
                        elapsed = time.time() - start_time
                        if curr_sec > 0 and elapsed > 0:
                            calc_speed = curr_sec / elapsed
                            rem_sec = (duration - curr_sec) / calc_speed if calc_speed > 0 else 0
                            eta_str = format_duration(rem_sec)
                        else:
                            calc_speed = 0.0
                            eta_str = "Calculando..."

                        with self.lock:
                            if self.app_state["current_file"]:
                                self.app_state["current_file"]["progress_percent"] = round(pct, 1)
                                self.app_state["current_file"]["eta"] = eta_str
                                if not self.app_state["current_file"].get("speed") or self.app_state["current_file"].get("speed") in ("0.0x", "0.00x"):
                                    self.app_state["current_file"]["speed"] = f"{calc_speed:.2f}x"
                            file_info["progress_percent"] = round(pct, 1)

                    if k == "speed":
                        s_val = v.strip()
                        if s_val and s_val != "N/A":
                            with self.lock:
                                if self.app_state["current_file"]:
                                    self.app_state["current_file"]["speed"] = s_val
                    elif k == "fps":
                        fps_val = v.strip()
                        if fps_val and fps_val != "N/A":
                            with self.lock:
                                if self.app_state["current_file"]:
                                    self.app_state["current_file"]["fps"] = fps_val
                    elif k == "bitrate":
                        br_val = v.strip()
                        if br_val and br_val != "N/A":
                            with self.lock:
                                if self.app_state["current_file"]:
                                    self.app_state["current_file"]["bitrate"] = br_val

        if self.current_process:
            if self.current_process.stdout:
                try:
                    self.current_process.stdout.close()
                except Exception:
                    pass
            return_code = self.current_process.wait()
            self.current_process = None
        else:
            return_code = 0

        if self.stop_requested:
            if os.path.exists(tmp_path):
                try: os.remove(tmp_path)
                except Exception: pass
            with self.lock:
                file_info["status"] = "queued"
                file_info["status_label"] = "En cola (Interrumpido)"
            return

        if self.skip_current_requested:
            if os.path.exists(tmp_path):
                try: os.remove(tmp_path)
                except Exception: pass
            with self.lock:
                file_info["status"] = "skipped"
                file_info["status_label"] = "Omitido por usuario"
            self.log(f"Archivo saltado: {rel_path}")
            return

        # -----------------------------------------------------
        # QC Pipeline de 5 Pasos
        # -----------------------------------------------------
        success = False
        fail_reason = ""

        # Paso B: Exit code & tmp file
        with self.lock:
            if self.app_state["current_file"]:
                self.app_state["current_file"]["stage"] = 2
                self.app_state["current_file"]["status_label"] = "Paso 2: Validando código de salida"

        if return_code == 0 and os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            # Paso C: Decode frames check
            with self.lock:
                if self.app_state["current_file"]:
                    self.app_state["current_file"]["stage"] = 3
                    self.app_state["current_file"]["status_label"] = "Paso 3: Decodificando frames (Control corrupción)"

            decode_cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", tmp_path, "-f", "null", "-"]
            decode_res = subprocess.run(decode_cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True)

            if decode_res.returncode == 0:
                # Paso D: Duration check
                with self.lock:
                    if self.app_state["current_file"]:
                        self.app_state["current_file"]["stage"] = 4
                        self.app_state["current_file"]["status_label"] = "Paso 4: Validando sincronía de duración"

                tmp_info = self.probe_video(tmp_path)
                tmp_dur = tmp_info.get("duration", 0)

                if duration == 0 or abs(duration - tmp_dur) < 0.5:
                    # Paso E: Size check & Atomic replace
                    with self.lock:
                        if self.app_state["current_file"]:
                            self.app_state["current_file"]["stage"] = 5
                            self.app_state["current_file"]["status_label"] = "Paso 5: Respaldo y reemplazo atómico"

                    tmp_size = os.path.getsize(tmp_path)

                    # For HEVC→HEVC recompression, require minimum 15% savings
                    is_hevc_recompress = file_info.get("is_hevc_recompress", False)
                    min_savings_pct = 15.0 if is_hevc_recompress else 0.0
                    savings_pct = ((orig_size - tmp_size) / orig_size * 100.0) if orig_size > 0 else 0.0

                    if tmp_size < orig_size and savings_pct >= min_savings_pct:
                        # Backup original file if backup enabled
                        backup_enabled = not self.config.get("no_backup", False)
                        backup_target = os.path.join(self.backup_dir, rel_path)

                        if backup_enabled:
                            os.makedirs(os.path.dirname(backup_target), exist_ok=True)
                            try:
                                shutil.copy2(full_path, backup_target)
                            except Exception as e:
                                fail_reason = f"Fallo al respaldar original en {backup_target}: {e}"
                                self.log(fail_reason)

                        if not fail_reason:
                            # Atomic replace with retry and Windows lock tolerance
                            try:
                                safe_atomic_replace(tmp_path, full_path)
                                success = True
                                new_size = tmp_size
                            except Exception as e:
                                # Rollback if replace failed and backup exists
                                if backup_enabled and os.path.exists(backup_target):
                                    try:
                                        shutil.copy2(backup_target, full_path)
                                        self.log(f"Rollback exitoso desde backup para {rel_path}")
                                    except Exception:
                                        pass
                                fail_reason = f"Fallo en reemplazo atómico: {e}"
                    elif is_hevc_recompress and savings_pct < min_savings_pct:
                        skip_label = f"Omitido (Ahorro {savings_pct:.1f}% < 15% mínimo)"
                        self.log(f"Recompresión HEVC descartada para {rel_path}: ahorro {savings_pct:.1f}% insuficiente (mínimo 15%)")
                        with self.lock:
                            file_info["status"] = "skipped"
                            file_info["status_label"] = skip_label
                            file_info["compressed_size"] = orig_size
                    else:
                        fail_reason = f"Sin ganancia real: nuevo tamaño ({format_bytes(tmp_size)}) >= original ({format_bytes(orig_size)})."
                        with self.lock:
                            file_info["status"] = "skipped"
                            file_info["status_label"] = "Omitido (Sin ahorro)"
                            file_info["compressed_size"] = orig_size
                else:
                    fail_reason = f"Duración no coincide (Orig: {duration:.2f}s, Nuevo: {tmp_dur:.2f}s)"
            else:
                fail_reason = f"Error decodificando frames: {decode_res.stderr.strip()[:200]}"
        else:
            fail_reason = f"FFmpeg retornó código de error {return_code}"

        # Clean temporary file if failed
        if not success and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass

        # Update final item status
        with self.lock:
            if success:
                file_info["status"] = "completed"
                file_info["status_label"] = "Completado OK"
                file_info["compressed_size"] = new_size
                saved_pct = ((orig_size - new_size) / orig_size * 100.0) if orig_size > 0 else 0
                self.log(f"Completado exitosamente: {rel_path} ({format_bytes(orig_size)} -> {format_bytes(new_size)}, -{saved_pct:.1f}%)")
            elif file_info["status"] != "skipped":
                file_info["status"] = "failed"
                file_info["status_label"] = "Error QC"
                file_info["error_reason"] = fail_reason
                self.log(f"QC falló para {rel_path}: {fail_reason}")


# ---------------------------------------------------------
# 3. Servidor Web HTTP y API REST / SSE
# ---------------------------------------------------------

class DashboardRequestHandler(BaseHTTPRequestHandler):
    engine = None

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._serve_dashboard()
        elif path == "/api/status":
            self._serve_status()
        elif path == "/api/events":
            self._serve_sse()
        elif path == "/api/video":
            self._serve_video(query)
        elif path == "/api/export":
            self._serve_export(query)
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/control":
            self._handle_control()
        else:
            self.send_error(404, "Not Found")

    def _serve_dashboard(self):
        html_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard.html")
        if os.path.exists(html_file):
            try:
                with open(html_file, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except Exception as e:
                self.send_error(500, f"Error reading dashboard: {e}")
        else:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"dashboard.html no encontrado.")

    def _serve_status(self):
        with self.engine.lock:
            data = json.dumps(self.engine.app_state).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _serve_sse(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache, no-transform")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

        while True:
            try:
                with self.engine.lock:
                    payload = json.dumps(self.engine.app_state)
                msg = f"data: {payload}\n\n".encode("utf-8")
                self.wfile.write(msg)
                self.wfile.flush()
                time.sleep(0.25)
            except (BrokenPipeError, ConnectionResetError):
                break
            except Exception:
                break

    def _serve_video(self, query):
        rel_path = query.get("path", [None])[0]
        if not rel_path:
            self.send_error(400, "Falta el parametro path")
            return

        full_path = sanitize_path(self.engine.base_dir, rel_path)
        if not full_path or not os.path.exists(full_path) or not os.path.isfile(full_path):
            self.send_error(404, "Video no encontrado o acceso no permitido")
            return

        try:
            file_size = os.path.getsize(full_path)
        except Exception:
            self.send_error(500, "No se pudo leer el archivo")
            return

        range_header = self.headers.get("Range")
        parsed_range = parse_range_header(range_header, file_size)

        if parsed_range:
            start, end, length = parsed_range
            self.send_response(206)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()

            with open(full_path, "rb") as f:
                f.seek(start)
                sent = 0
                chunk_size = 64 * 1024
                while sent < length:
                    to_read = min(chunk_size, length - sent)
                    buf = f.read(to_read)
                    if not buf:
                        break
                    self.wfile.write(buf)
                    sent += len(buf)
        else:
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(file_size))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            with open(full_path, "rb") as f:
                chunk_size = 64 * 1024
                while True:
                    buf = f.read(chunk_size)
                    if not buf:
                        break
                    self.wfile.write(buf)

    def _serve_export(self, query):
        fmt = query.get("format", ["csv"])[0].lower()
        with self.engine.lock:
            files = list(self.engine.app_state["files"])
            full_state = dict(self.engine.app_state)

        if fmt == "json":
            content = json.dumps(full_state, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Disposition", 'attachment; filename="compression_report.json"')
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
        else:
            csv_str = generate_csv_report(files)
            content = csv_str.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="compression_report.csv"')
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    def _handle_control(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else b"{}"
        try:
            data = json.loads(body.decode("utf-8"))
        except Exception:
            data = {}

        action = data.get("action", "").lower()
        success = True
        msg = ""

        if action == "start":
            self.engine.start_worker()
            msg = "Iniciando compresión"
        elif action == "pause":
            self.engine.pause()
            msg = "Pausado"
        elif action == "resume":
            self.engine.resume()
            msg = "Reanudado"
        elif action == "skip":
            self.engine.skip_current()
            msg = "Saltando archivo actual"
        elif action == "stop":
            self.engine.stop()
            msg = "Deteniendo"
        elif action == "retry_errors":
            self.engine.retry_errors()
            msg = "Reintentando errores"
        elif action == "rescan":
            self.engine.scan_files()
            msg = "Reescaneo completado"
        else:
            success = False
            msg = f"Acción desconocida: '{action}'"

        resp = json.dumps({"success": success, "message": msg}).encode("utf-8")
        self.send_response(200 if success else 400)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format, *args):
        # Mute normal HTTP spam to terminal
        pass


class RobustThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc_type, exc_val, _ = sys.exc_info()
        if exc_type in (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        if isinstance(exc_val, OSError) and getattr(exc_val, "winerror", None) in (10053, 10054, 10058):
            return
        super().handle_error(request, client_address)


# ---------------------------------------------------------
# 4. CLI y Entrada Principal
# ---------------------------------------------------------

def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Video Compressor v2.0 - Optimización HEVC con control de calidad y dashboard en tiempo real."
    )
    parser.add_argument("--dir", default=os.path.dirname(os.path.abspath(__file__)), help="Carpeta raíz a escanear")
    parser.add_argument("--port", type=int, default=8080, help="Puerto del dashboard (default: 8080)")
    parser.add_argument("--crf", type=int, default=24, help="Factor CRF de calidad (default: 24, rango 18-28)")
    parser.add_argument("--preset", default="medium", choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"], help="Preset de velocidad FFmpeg")
    parser.add_argument("--encoder", default="libx265", choices=["libx265", "hevc_nvenc", "hevc_qsv", "hevc_amf", "hevc_videotoolbox"], help="Encoder de video")
    parser.add_argument("--extensions", default=".mp4,.mov,.mkv,.avi", help="Extensiones separadas por coma")
    parser.add_argument("--min-size-mb", type=float, default=5.0, help="Tamaño mínimo en MB para procesar (default: 5.0)")
    parser.add_argument("--no-skip-hevc", action="store_true", help="Fuerza reprocesar videos que ya están en HEVC")
    parser.add_argument("--no-backup", action="store_true", help="Elimina el original en vez de respaldarlo en _originals_backup/")
    parser.add_argument("--force", action="store_true", help="Ignora el estado previo y reprocesa todo desde cero")
    parser.add_argument("--dry-run", action="store_true", help="Simula el proceso sin modificar archivos reales")
    parser.add_argument("--auto-start", action="store_true", help="Inicia la compresión inmediatamente sin esperar confirmación")
    parser.add_argument("--no-browser", action="store_true", help="No abre el navegador automáticamente")

    return parser.parse_args()

def main():
    args = parse_arguments()
    config = validate_config(
        crf=args.crf,
        preset=args.preset,
        encoder=args.encoder,
        min_size_mb=args.min_size_mb
    )
    config.update({
        "dir": args.dir,
        "port": args.port,
        "extensions": args.extensions,
        "no_skip_hevc": args.no_skip_hevc,
        "no_backup": args.no_backup,
        "force": args.force,
        "dry_run": args.dry_run,
        "auto_start": args.auto_start,
        "no_browser": args.no_browser
    })

    print(f"============================================================")
    print(f" Video Compressor v2.0 (H.265 / HEVC Pipeline)")
    print(f"============================================================")
    print(f" Directorio:     {os.path.abspath(args.dir)}")
    print(f" Encoder:        {config['encoder']} | CRF: {config['crf']} | Preset: {config['preset']}")
    print(f" Backup Activo:  {'NO (Eliminación directa)' if config['no_backup'] else 'SÍ (_originals_backup/)'}")
    print(f" Dashboard en:   http://localhost:{args.port}")
    print(f"============================================================\n")

    engine = CompressorEngine(config)
    engine.scan_files()

    DashboardRequestHandler.engine = engine

    # Graceful shutdown handler
    def handle_signal(sig, frame):
        print("\nCerrando aplicación ordenadamente...")
        engine.stop()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    if config.get("auto_start", False):
        engine.start_worker()

    # Launch browser
    if not config.get("no_browser", False):
        threading.Timer(1.0, lambda: webbrowser.open(f"http://localhost:{args.port}")).start()

    # Start HTTP Server
    server_address = ("127.0.0.1", args.port)
    try:
        httpd = RobustThreadingHTTPServer(server_address, DashboardRequestHandler)
        httpd.serve_forever()
    except Exception as e:
        print(f"Servidor finalizado: {e}")

if __name__ == "__main__":
    main()
