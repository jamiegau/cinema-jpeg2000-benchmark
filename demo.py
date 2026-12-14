"""Recompute the quality comparison from the checked-in CSVs using only Python."""
import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent / "rates" / "results"
MODES = {"kdu24": "Kakadu", "opj24": "OpenJPEG", "cpu24": "gail CPU",
         "cuda3": "CUDA", "vk3": "Vulkan"}


def read(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    rows = read("per-frame.csv")
    summary = read("summary.csv")
    key = lambda r: (int(r["k"]), int(r["mbps"]), r["mode"])
    averages = {key(r): r for r in summary}
    if len(rows) != 1080 or len(summary) != 90 or len(averages) != 90:
        raise ValueError("Expected 12 shots per mode at nine rates in both sizes")
    scenes = {r["scene"] for r in rows}
    if len(scenes) != 12:
        raise ValueError("Expected twelve unique scenes")
    for k in (2, 4):
        print(f"\n{k}K Flat | mean PSNR in dB (higher is better)")
        print("Mbit/s", *(f"{label:>9}" for label in MODES.values()), "   spread")
        gaps = []
        for rate in range(80, 241, 20):
            scores = []
            for mode in MODES:
                point = (k, rate, mode)
                group = [r for r in rows if key(r) == point]
                if len(group) != 12 or {r["scene"] for r in group} != scenes:
                    raise ValueError(f"Missing or duplicated scene at {point}")
                for metric in ("ssim_y", "psnr_db"):
                    value = mean(float(r[metric]) for r in group)
                    if not abs(value - float(averages[point][metric])) < 1e-7:
                        raise ValueError(f"{metric} mismatch at {point}")
                scores.append(value)
            gaps.append(max(scores) - min(scores))
            print(f"{rate:6}", *(f"{x:9.3f}" for x in scores), f"{gaps[-1]:9.3f}")
        print(f"Widest gap between the five means: {max(gaps):.3f} dB")
    by_hash = {r["sha256"]: float(r["psnr_db"]) for r in rows}
    checks = read("ffmpeg.csv")
    if len(checks) != 18 or any(abs(by_hash[r["sha256"]] - float(r["ffmpeg_psnr_db"])) > 2e-6 for r in checks):
        raise ValueError("FFmpeg spot check mismatch")
    print(f"\nVerified {len(rows)} scores, {len(summary)} PSNR and SSIM pairs and {len(checks)} saved FFmpeg checks.")


if __name__ == "__main__":
    main()
