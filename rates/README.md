# Cinema quality from 80 to 240 Mbit/s

The [five-page report](../docs/cinema-jpeg2000.pdf) adds one page per Flat format. The [summary](results/summary.csv) contains one row for each target, format and encoder. The [frame results](results/per-frame.csv) include measured bytes, checksums, image scores and codestream checks. The [FFmpeg sample](results/ffmpeg.csv) checks PSNR independently on one image at each format and target.

Kakadu led mean PSNR at all 18 combinations of resolution and bitrate. The largest spread across the five encoders was 0.036 dB at 4K and 240 Mbit/s. The 18 FFmpeg spot checks agreed with the primary PSNR calculation to six decimal places. All 1,080 streams met the overall cinema frame byte limit. At 240 Mbit/s, gail-check flagged full-resolution component sizes on three 4K Kakadu frames and one 4K OpenJPEG frame. The averages include these four frames.

## Test design

The five encoders used the same twelve [Flat masters](../flat/results/masters.csv) per resolution. Each master has three full-resolution 12-bit XYZ channels. At 24 fps the picture bitrate targets are 80, 100, 120, 140, 160, 180, 200, 220 and 240 Mbit/s. Source preparation and the original timing method are described in the [Flat report](../flat/README.md).

| Mode | Encoder | Machine | Setting |
|---|---|---|---|
| kdu24 | Kakadu 8.6.2 | Ryzen 9 3900XT | 24 requested threads |
| opj24 | OpenJPEG 2.5.4 | Ryzen 9 3900XT | 24 requested threads |
| cpu24 | libgail 1.1.0 CPU | Ryzen 9 3900XT | 24 requested threads |
| cuda3 | Patched libgail CUDA | RTX 2080 SUPER | Three frames in flight |
| vk3 | Patched libgail Vulkan | RX 580 on Core i7-4930K | Three frames in flight |

The [GPU patch](../gpu_fix/README.md) addresses overflow and accommodates 64-lane Vulkan subgroups. The 100 and 200 Mbit/s CPU scores in both formats and patched GPU scores at 4K came from earlier runs. Every reused stream was verified by SHA-256. The 2K GPU scores at both targets are new. This accounts for 192 reused and 888 new codestreams. All other requested rates were encoded directly. The origin column identifies each source.

New CPU quality runs processed a warm-up plus one six-shot batch per source set. The GPU runs used a warm-up and three 24-frame batches, keeping one reconstruction per shot. Encoding and scoring could overlap, so the speed comparison is the separate 230 Mbit/s test. No throughput claims use the new quality runs.

OpenJPEG decoded the codestreams for scoring. Mean PSNR in dB averages twelve per-frame PSNR scores across XYZ with a peak of 4095. SSIM uses Gaussian weights on Y′. Each shot has equal weight. Compare the encoders within each resolution, since 4K allocates the same frame budget across four times as many pixels. Target bitrate is distinct from achieved bitrate. These measurements do not assess what is visible in projection.

## Repeat the analysis

Run `python3 demo.py` from the repository root to check the published data offline.

For fresh measurements, follow the [build instructions](../README.md#build-and-check-the-codecs) on each machine. The standard worker needs licensed Kakadu source. Install the [patched GPU build](../gpu_fix/README.md) in the default location on GPU hosts. In a fresh checkout, prepare the same references on each host and compare the SHA-256 values in `flat/results/masters.csv` before combining data.

```bash
(
    source flat/env.sh
    for group in camera film; do
        CORPUS=$group python3 prepare.py
        CORPUS=$group python3 check.py
    done
    python3 masters.py
)
source scripts/env.sh
python3 rates/encode.py kdu24 opj24 cpu24
python3 rates/encode.py cuda3
```

Run `source scripts/env.sh` and `python3 rates/encode.py vk3` on the Vulkan host. If using separate machines, copy the directories ending in `-vk3` from its `.cache/quality-rates/` into the same directory on the scoring host. Keep the local input symlinks. All five modes are required for the combined scoring step.

The default run encodes every target and resumes jobs with a `done.json` file. Start with an empty `.cache/quality-rates/` when changing builds or inputs. Only set `REUSE_BASELINE=1` across all commands if you have the complete original Flat and GPU retest caches for 100 and 200 Mbit/s. Those caches are excluded from Git.

```bash
source scripts/env.sh
export OPENBLAS_NUM_THREADS=1
python3 rates/measure.py
python3 rates/crosscheck.py
python3 demo.py
```

To rebuild the published PDF from the included CSVs, use `python3 rates/report.py` and `python3 rates/verify_report.py` in the configured Python environment. The report combines the original timing runs with the quality sweep. Its hardware descriptions, conclusions and checks are specific to the published dataset.
