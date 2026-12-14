# Scope 2.39 baseline

[Current Flat benchmark](README.md) · [Side-by-side CPU results](results/host_comparison.csv)

**Use Kakadu for CPU-only work on both machines. With the RTX 2080 SUPER, use libgail CUDA for 2K encoding and playback, and for 4K playback. For mixed-source 4K mastering, use Kakadu.** The original graded-film run favoured CUDA. Adding camera RAW scenes exposed failures in repeated 4K encoding and stalls during CPU fallback. No tested GPU path earned a recommendation for unattended 4K encoding on these sources.

## Local results at 230 Mbit/s

The fastest measured setting per direction is shown in frames per second. The 4K CUDA encode number reflects successful trials only. See [the grade table](results/host_grades.csv) for settings and [the reliability tests](results/camera/diagnostics.csv) for errors and fallback.

| Implementation | 2K grade | Encode | Decode | 4K grade | Encode | Decode |
|---|---|---:|---:|---|---:|---:|
| OpenJPEG | C | 11.10 | 22.98 | D | 2.50 | 6.96 |
| Kakadu | A | 34.94 | 78.70 | B | 14.10 | 31.43 |
| libgail CPU | B | 13.22 | 47.42 | D | 4.36 | 20.00 |
| libgail CUDA | A+ | 109.96 | 151.40 | Hold | 36.90 | 105.64 |
| libgail Vulkan | A | 95.64 | 41.67 | D | 4.78 | 32.47 |

**Quality.** The five main 4K paths spanned 0.057 dB PSNR and 0.00063 SSIM at the 230 target. Their estimated PSNR range at equal per-scene size was 0.029 dB. The largest single-scene gap was 0.380 dB on film frame 3500. The 6K Pro shot spanned 0.015 dB. Across [96 direct re-encodes](results/matched_encodes.csv), Kakadu matched each comparison file within 64 bytes. At 4K it averaged 0.027 dB above OpenJPEG and 0.0015 dB below libgail CUDA. Matching the size of OpenJPEG on frame 3500 reduced the gap to 0.026 dB. The scores show little average separation. Projection visibility remains untested. The locally generated viewer (`results/review.html`) compares randomized central crops at 50 and 230 Mbit/s with an original toggle and amplified absolute Y′ errors. Download or open the HTML locally to use it.

**Coverage.** The Ryzen run covers 628 configurations across both sets. One-slot 4K CUDA encoding failed on every six-frame camera attempt at 230 Mbit/s. Its combined speed and quality cells are empty. [Single-frame CLI scores](results/camera/single_frame_quality.csv) stay separate. The other jobs produced 1,108 saved streams, including the non-cinema controls. All 1,224 decoder comparisons were within a single 12-bit code of OpenJPEG. At 250 Mbit/s seven OpenJPEG and six Kakadu outputs exceeded the frame limit. Leave headroom and run independent DCP checks.

## Second workstation at 230 Mbit/s

Kakadu won both directions at 12 threads on the Core i7-4930K. It reached 16.54 fps encoding and 32.68 fps decoding in 2K, and 8.33 and 17.74 fps respectively in 4K. No full-resolution 4K path reached 24 fps. For preview, Kakadu decoded the 4K stream at half dimensions at 41.32 fps with 24 threads requested. The [i7 results](results/i7/summary.csv) span 484 timing jobs including reduced decodes and OpenJPEG controls. Across hosts, all 192 common OpenJPEG cinema outputs, 3 of 192 Kakadu outputs and 214 of 216 libgail CPU outputs matched byte for byte. The largest absolute change in a setting’s average PSNR was 0.0152 dB. At 250 Mbit/s, 11 i7 outputs exceeded the frame limit.

## What was tested

Both workstations ran Ubuntu 26.04.1, the same C++ worker and matching builds of OpenJPEG 2.5.4, Kakadu 8.6.2 and libgail 1.1.0. The second machine verified the SHA-256 hashes of all 24 reference images before timing. Timings stay separate by host.

| Machine | CPU | GPU | Capability |
|---|---|---|---|
| Local | Ryzen 9 3900XT, 12 cores, 24 threads | GeForce RTX 2080 SUPER, 8 GB | [CUDA 13 and Vulkan](results/devices.txt) |
| Second | Core i7-4930K, 6 cores, 12 threads | Radeon RX 580, 8 GB | [libgail detected the card and rejected the Vulkan encoder and decoder](results/i7/devices.txt). The encoder requires 32-wide subgroups. |

* **Cinema profile.** 2D Scope at 24 fps, 2048 × 858 and 4096 × 1716. We used 50, 100, 150, 200, 230 and 250 Mbit/s. All encoders saw identical packed 12-bit X′Y′Z′. Rates are for picture essence. The tests exclude MXF wrapping and DCP creation.
* **Modes.** OpenJ2K means [OpenJPEG](https://github.com/uclouvain/openjpeg/tree/v2.5.4). Its [cinema profile](https://github.com/uclouvain/openjpeg/blob/v2.5.4/src/lib/openjp2/j2k.c) clears code-block switches. All 64 masks and one reversible 5/3 control were measured separately on the first 2K image in each set. Kakadu uses the stripe API with default SIMD dispatch. The [libgail](https://github.com/Josephur/libgail/releases/tag/v1.1.0) backends were explicitly selected. HTJ2K falls outside this profile.
* **Timing.** A C++ process preloads inputs, warms one frame, and normally measures three batches in RAM. CPU batches contain six frames. GPU batches repeat the six four times. The clock covers layout conversion, codec work, host transfers and draining the last output. It excludes file I/O, device initialization and scoring. OpenJPEG creates per-frame codecs, Kakadu retains a thread pool and libgail retains the pipeline. The two six-scene sets have equal weight. The pooled result uses the harmonic mean of their median fps. Desktops were shared and clocks were unlocked.
* **Thread settings.** The full sweep requests 24 CPU threads or three GPU slots. At 230 Mbit/s, we also request one or 12 CPU threads and one or six GPU slots. A second libgail CPU case allows two outstanding frames. The i7 has only 12 logical CPUs, so 24 requested threads oversubscribe it. GPU settings request one CPU thread in the main worker. A separate test requests 24.
* **Retries.** After a failed 4K GPU encode the worker retries with three batches of six, then, if needed, three separate processes with one batch of six apiece. Successful trials provide the saved codestreams and conditional throughput. They exclude time spent on failed attempts. Each error is retained in [the scheduled test log](results/camera/failures.jsonl). Initial exploratory probes are outside that count. Explicit libgail warning capture started partway through the camera tests. Absence of a warning does not prove all work ran on GPU.
* **Quality.** OpenJPEG decodes every saved output for [scikit-image](https://scikit-image.org/docs/stable/api/skimage.metrics.html) PSNR over XYZ and SSIM on Y′ (Gaussian, sigma 1.5, population covariance, peak 4095). Exact SHA-256 duplicates reuse scores within a set. We average per-frame scores. FFmpeg independently checks the first scene of both sets at each resolution. [jpylyzer](https://jpylyzer.openpreservation.org/) checks J2C structure. gail-check and an independent tile-part calculation assess cinema constraints. All timed decoders use the same OpenJPEG input streams. Reconstruction differences are checked against OpenJPEG at native, half and quarter dimensions.
* **Matched sizes.** For each image and resolution we take the smallest of the achieved 230 Mbit/s rates and interpolate the other encoders’ PSNR and SSIM linearly in log bitrate between adjacent actual measurements up to 230. These are estimates with no extrapolation. A separate direct test adjusts Kakadu’s byte limit for up to three attempts and chooses the closest size before scoring. Two targets were identical so 94 distinct requests cover 96 comparisons. The fixed-target columns are measured. The scene count and lack of a controlled projection test limit claims about visibility.
* **Grading.** At each resolution and 230 Mbit/s, take the fastest pooled setting per direction, then grade the slower of the two. A+ starts at 48 fps, A at 24, B at 12, C at 4.8 and D below that. A failed encoder job during that resolution’s sweep or confirmed byte or structural violation at the grading point overrides the grade with Hold. Inspect checker flags separately. The [DCI specification](https://dcss.dcimovies.com/latest/dcss.html) limits a 24 fps frame to 1,302,083 bytes. Its 1,041,666-byte component cap applies to the 2K portion in a 4K stream. gail-check also flags some whole 4K components. Validate every frame, the finished package and the intended server before release.

## Source credits

* [Tears of Steel](https://mango.blender.org/) (CC) Blender Foundation, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). We reused the original six [graded TIFF](https://media.xiph.org/tearsofsteel/tearsofsteel-4k-tiff/README.txt) measurements from the first run. The 16-bit sRGB frames were padded, linearized and converted to XYZ. The original film report describes that subset only.
* [raw.pixls.us](https://raw.pixls.us/) [CC0 samples](https://creativecommons.org/publicdomain/zero/1.0/). [Source URLs and checksums](src/sources.json) include a 6144 × 3456 Blackmagic Pocket 6K Pro DNG, two Pocket 4K DNGs, an URSA 4K DNG, a Sony a7C ARW and a Panasonic S5 II RW2. The direct manufacturer links were unavailable. These are individual RAW images. This test measures JPEG 2000 after development, with no BRAW decode in the clock.
* LibRaw via rawpy uses camera WB, AHD and automatic brightness for linear 16-bit sRGB. We crop to Scope, use floating-point Lanczos to reach 4096 × 1716 and convert to D65 XYZ. The URSA crop starts at 4000 pixels wide. Both sets use a 48/52.37 scale, gamma 2.6 and a 2 × 2 linear average before the 2K transfer. [Input manifest](results/inputs.json) includes hashes for the actual encoded references.

## Reproduction

From the repository root, run `./run.sh` to replace the local measurements and rebuild the reports. The supplied second-host results remain fixed until explicitly refreshed. Allow 35 GB of free scratch space locally. Avoid other heavy workloads. The build needs Ubuntu 26.04 amd64, Python 3.14, FFmpeg, Lato fonts, curl, apt download access, NVIDIA drivers and a licensed Kakadu 8.6.2 SDK. Set `KAKADU_SRC` as described in the [setup guide](README.md). Builds, downloaded dependencies and media live under `.cache/`. Keep the SDK and compiled worker private.

For a partial rerun use these commands after building. Set `CORPUS=film` for the TIFF set. Rebuild both reports after changes. Interpretations and host labels describe these machines and must be reviewed on new hardware.

```bash
source scripts/env.sh
export CORPUS=camera
python3 src/frames.py
python3 src/bench.py --resume
python3 src/recover.py
python3 src/score.py
python3 src/diagnose.py
python3 src/diagnostic_scores.py
python3 src/fallback.py
python3 src/matched.py
python3 src/examples.py
python3 src/report.py
python3 src/overview.py
python3 src/verify.py
```

The second-host run uses the same source tree, libraries and worker on a compatible machine with its own Kakadu installation. Prepare or copy the two sets of reference directories and manifests first. Run `scripts/probe-amd.sh` with access to the render node and `scripts/cpu-test.sh` as the regular user. The CPU script verifies the inputs and resumes existing jobs. For fresh timings use an empty benchmark cache with prepared references. Copy its result directories into `results/i7/` before building the overview. The project stores no login credentials.

## Data guide

[Summary](results/summary.csv) · [Timings](results/timings.csv) · [Quality](results/quality.csv) · [Decoder agreement](results/decoder_deltas.csv) · [Matched rates](results/equal_rate.csv) · [Paired gaps](results/vs_kakadu.csv) · [Host comparison](results/host_comparison.csv) · [Per-frame host differences](results/host_frames.csv) · [Host grades](results/host_grades.csv)

The root tables describe the Ryzen. The [i7 directory](results/i7/) mirrors them for CPU modes. Each machine has separate film and camera tables. Under [camera](results/camera/), diagnostics.csv records standalone gail-enc runs, diagnostic_quality.csv scores the last six scenes of the first clean batch for each qualifying setting and fallback.csv records the 24-thread GPU helper tests.

Mode prefixes are `opj`, `kdu`, `cpu`, `cuda` and `vk`. The number indicates requested CPU threads or GPU slots. `cpu24x2` allows two frames in flight. Style -1 denotes cinema, 0–63 are OpenJPEG masks and 64 is the lossless control. Reduction 0, 1 or 2 means full, half or quarter dimensions.
