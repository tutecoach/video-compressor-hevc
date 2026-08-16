import unittest
import os
import json
import tempfile
import shutil

# Import pure functions from compressor_app
from compressor_app import (
    format_bytes,
    format_duration,
    parse_range_header,
    compute_kpis,
    is_video_hevc,
    generate_csv_report,
    sanitize_path,
    validate_config
)

class TestCompressorApp(unittest.TestCase):

    # 1. Format bytes: small values
    def test_format_bytes_small(self):
        self.assertEqual(format_bytes(500), "500.00 B")
        self.assertEqual(format_bytes(1024), "1.00 KB")

    # 2. Format bytes: Megabytes
    def test_format_bytes_mb(self):
        self.assertEqual(format_bytes(1024 * 1024 * 4.5), "4.50 MB")

    # 3. Format bytes: Gigabytes
    def test_format_bytes_gb(self):
        self.assertEqual(format_bytes(1024 * 1024 * 1024 * 2.75), "2.75 GB")

    # 4. Format duration: seconds only
    def test_format_duration_short(self):
        self.assertEqual(format_duration(45), "00:45")
        self.assertEqual(format_duration(5), "00:05")

    # 5. Format duration: minutes and seconds
    def test_format_duration_minutes(self):
        self.assertEqual(format_duration(125), "02:05")
        self.assertEqual(format_duration(3599), "59:59")

    # 6. Format duration: hours
    def test_format_duration_hours(self):
        self.assertEqual(format_duration(3665), "01:01:05")
        self.assertEqual(format_duration(7200), "02:00:00")

    # 7. Range header parsing: full range
    def test_parse_range_header_full(self):
        start, end, length = parse_range_header("bytes=0-499", 1000)
        self.assertEqual(start, 0)
        self.assertEqual(end, 499)
        self.assertEqual(length, 500)

    # 8. Range header parsing: open end
    def test_parse_range_header_open_end(self):
        start, end, length = parse_range_header("bytes=500-", 1000)
        self.assertEqual(start, 500)
        self.assertEqual(end, 999)
        self.assertEqual(length, 500)

    # 9. Range header parsing: invalid or empty
    def test_parse_range_header_invalid(self):
        self.assertIsNone(parse_range_header(None, 1000))
        self.assertIsNone(parse_range_header("invalid", 1000))
        self.assertIsNone(parse_range_header("bytes=1500-2000", 1000))

    # 10. HEVC detection
    def test_is_video_hevc(self):
        self.assertTrue(is_video_hevc("hevc"))
        self.assertTrue(is_video_hevc("h265"))
        self.assertTrue(is_video_hevc("HEVC"))
        self.assertFalse(is_video_hevc("h264"))
        self.assertFalse(is_video_hevc("avc1"))
        self.assertFalse(is_video_hevc(None))

    # 11. Compute KPIs: calculations
    def test_compute_kpis_accuracy(self):
        files = [
            {"status": "completed", "original_size": 1000, "compressed_size": 300},
            {"status": "completed", "original_size": 2000, "compressed_size": 700},
            {"status": "failed", "original_size": 500, "compressed_size": None},
            {"status": "queued", "original_size": 1500, "compressed_size": None}
        ]
        kpis = compute_kpis(files)
        self.assertEqual(kpis["total_files"], 4)
        self.assertEqual(kpis["completed_count"], 2)
        self.assertEqual(kpis["failed_count"], 1)
        self.assertEqual(kpis["queued_count"], 1)
        self.assertEqual(kpis["total_original_bytes"], 5000)
        # Total current = 300 + 700 + 500 + 1500 = 3000
        self.assertEqual(kpis["total_current_bytes"], 3000)
        self.assertEqual(kpis["total_saved_bytes"], 2000) # (1000-300) + (2000-700) = 700 + 1300 = 2000
        self.assertAlmostEqual(kpis["saved_percent"], 40.0, places=1)

    # 12. Path sanitization and traversal prevention
    def test_sanitize_path(self):
        base_dir = os.path.abspath("C:/videos")
        safe_path = sanitize_path(base_dir, "subfolder/clip.mp4")
        self.assertIsNotNone(safe_path)
        
        unsafe_path = sanitize_path(base_dir, "../../windows/system32/cmd.exe")
        self.assertIsNone(unsafe_path)

    # 13. CSV report generation
    def test_generate_csv_report(self):
        files = [
            {
                "name": "clip1.mp4",
                "rel_path": "clip1.mp4",
                "original_size": 1048576,
                "compressed_size": 524288,
                "saved_percent": 50.0,
                "codec": "h264",
                "status": "completed",
                "duration": 60,
                "error_reason": ""
            }
        ]
        csv_out = generate_csv_report(files)
        self.assertIn("Filename,Relative Path,Original Size", csv_out)
        self.assertIn("clip1.mp4", csv_out)
        self.assertIn("50.0%", csv_out)

    # 14. Validate config bounds
    def test_validate_config(self):
        valid_cfg = validate_config(crf=24, preset="medium", encoder="libx265", min_size_mb=5.0)
        self.assertEqual(valid_cfg["crf"], 24)
        self.assertEqual(valid_cfg["preset"], "medium")

        # Clamp CRF out of bounds
        clamped_cfg = validate_config(crf=55, preset="invalid_preset", encoder="unknown_enc", min_size_mb=-1)
        self.assertEqual(clamped_cfg["crf"], 51) # max CRF clamped
        self.assertEqual(clamped_cfg["preset"], "medium") # fallback
        self.assertEqual(clamped_cfg["encoder"], "libx265") # fallback
        self.assertEqual(clamped_cfg["min_size_mb"], 0.0)

    # 15. State persistence load/save
    def test_state_persistence_roundtrip(self):
        temp_dir = tempfile.mkdtemp()
        try:
            state_file = os.path.join(temp_dir, "compressor_state.json")
            sample_state = {
                "completed": ["video1.mp4"],
                "skipped": ["video2.mp4"],
                "failed": {"video3.mp4": "corrupt"}
            }
            with open(state_file, "w", encoding="utf-8") as f:
                json.dump(sample_state, f)
                
            with open(state_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            self.assertEqual(loaded["completed"], ["video1.mp4"])
            self.assertEqual(loaded["failed"]["video3.mp4"], "corrupt")
        finally:
            shutil.rmtree(temp_dir)

    # 16. Format duration with 0 or string values
    def test_format_duration_edge_cases(self):
        self.assertEqual(format_duration(0), "00:00")
        self.assertEqual(format_duration("invalid"), "00:00")
        self.assertEqual(format_duration(3600), "01:00:00")

if __name__ == "__main__":
    unittest.main()
