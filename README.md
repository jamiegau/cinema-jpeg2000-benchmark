# Cinema JPEG 2000 benchmark

How much does the codec matter when making a DCP? This demo compares [OpenJPEG](https://www.openjpeg.org/), [Kakadu](https://kakadusoftware.com/) and [libgail](https://github.com/Josephur/libgail) on CPU, CUDA and Vulkan. It measures encoding and decoding separately, then compares reconstructed 12-bit XYZ pictures at the same resolution and target bitrate.

**[Read the five-page report](docs/cinema-jpeg2000.pdf)** · [Quality tables](rates/results/summary.csv) · [Per-frame measurements](rates/results/per-frame.csv) · [GPU patch and retest](gpu_fix/README.md)

> [!IMPORTANT]
> **You need your own licensed Kakadu 8.6.2 source distribution to build the worker and run the codec benchmark**, including the CPU-only run. Set `KAKADU_SRC` to the unpacked SDK directory containing `coresys/` and `apps/`. This repository includes the benchmark adapter only. Keep Kakadu source, libraries, licence files and linked binaries private.
>
> Anyone can read the results and run the offline data demo with Python 3 alone.

## Try the data demo

```bash
git clone https://github.com/jamiegau/cinema-jpeg2000-benchmark.git
cd cinema-jpeg2000-benchmark
python3 demo.py
```

The script recomputes 90 pairs of mean PSNR and SSIM scores from 1,080 saved measurements, cross-checks 18 saved FFmpeg results and prints the PSNR tables. It runs offline without a GPU or image downloads. Higher PSNR and SSIM indicate a closer match to the reference.

## What we measured

Twelve shots, including Blackmagic 6K Pro camera material and Netflix Open Content film frames, were prepared at **1998 × 1080** and **3996 × 2160** before timing. The quality sweep covers 80 to 240 Mbit/s in steps of 20 at 24 fps. Kakadu led mean PSNR and SSIM at every target. The largest gap between encoder means was only **0.036 dB**. A blind projection test would be needed to establish whether that difference is visible.

### Throughput at 230 Mbit/s

Figures are frames per second. Higher is better. These short runs include GPU transfers and exclude disk access, input preparation and DCP packaging.

| Machine | Implementation | 2K encode | 2K decode | 4K encode | 4K decode |
| --- | --- | ---: | ---: | ---: | ---: |
| Ryzen 9 3900XT | OpenJPEG | 8.47 | 19.86 | 1.67 | 5.60 |
| Ryzen 9 3900XT | libgail CPU | 10.80 | 44.66 | 3.53 | 17.82 |
| Ryzen 9 3900XT | Kakadu | 31.61 | 72.80 | 12.01 | 26.65 |
| RTX 2080 SUPER | libgail CUDA, patched | 68.33 | 119.94 | 37.46 | 74.45 |
| Core i7-4930K | OpenJPEG | 4.69 | 14.11 | 1.00 | 4.27 |
| Core i7-4930K | libgail CPU | 4.44 | 19.92 | 1.41 | 11.06 |
| Core i7-4930K | Kakadu | 14.80 | 30.85 | 7.39 | 14.94 |
| Radeon RX 580 | libgail Vulkan, patched | 33.48 | 18.67 | 14.40 | 15.73 |

The CPU figures use the fastest tested setting per direction. GPU tests used three frames in flight except for 4K encoding, which used five on the RTX and six on the Radeon. The [original Flat run](flat/README.md) used stock libgail 1.1.0. We [patched libgail](gpu_fix/libgail-1.1.0.patch) to address a 4K overflow and support 64-lane Vulkan subgroups. These changes explain why the GPU results here differ from the baseline.

On the i7, the Radeon was fastest for 2K encoding while Kakadu on the CPU was fastest for 2K decoding. Only the RTX averaged over 24 fps in both directions at full 4K. Check sustained performance and the finished DCP separately.

## Build and check the codecs

Tested on Ubuntu 26.04 x86-64 with Python 3.14. Install Git, Bash, curl, FFmpeg, Lato fonts and standard Ubuntu apt/dpkg tools. The build uses apt download and pip to install the compiler, OpenJPEG and [Python dependencies](requirements.txt) locally. It downloads a checksum-pinned libgail 1.1.0 release and builds a private copy of Kakadu in `.cache/kdu/`. Use a path without spaces for the checkout. Use a fresh checkout to switch SDK versions.

```bash
export KAKADU_SRC="/absolute/path/to/your/licensed/kakadu-8.6.2"
./scripts/build.sh
./scripts/build-flat.sh
(source scripts/env.sh && python3 scripts/smoke.py)
```

The smoke test generates a 2K Flat pattern, encodes and decodes it with all three CPU implementations, and checks dimensions, profile, byte budget and reconstruction error. It needs no external images.

## Run the full experiments

Use a separate clean checkout for each run. The benchmark downloads reference material and replaces results in the checkout. Allow about 40 GB of scratch space for Flat on the GPU host, 25 GB on a CPU host and additional space for the patched GPU and bitrate runs. The original reporting scripts use fixed hardware labels and observations from these workstations. Review those before sharing your own results.

| Experiment | How to run |
| --- | --- |
| [Flat baseline](flat/README.md) | `CPU_ONLY=1 ./flat/run.sh` for CPU tests, or `./flat/run.sh` for the full baseline on an NVIDIA host with CUDA and Vulkan. |
| [Patched GPU tests](gpu_fix/README.md) | Build the pinned libgail revision with `./gpu_fix/build.sh`. Use the documented CUDA or Vulkan settings and GPU drivers. |
| [Nine-bitrate sweep](rates/README.md) | Prepare the Flat masters, encode the five paths, score using OpenJPEG and cross-check with FFmpeg. |
| [Earlier Scope experiment](SCOPE.md) | `./run.sh` uses different dimensions and the original unpatched codecs. |

## Licence and credits

The original benchmark code and documentation are available under the [MIT licence](LICENSE). The libgail patch includes upstream code covered by the [libgail MIT notice](gpu_fix/LICENSE.libgail). Kakadu and other dependencies retain their own terms. The MIT licence does not grant rights to the Kakadu SDK or third-party footage.

The source images are downloaded separately. See the [film manifest](flat/films.json) for Netflix’s *Chimera* and *Sparks* (CC BY 4.0), the [RAW manifest](src/sources.json) for raw.pixls.us samples (CC0), and the [Scope credits](SCOPE.md#source-credits) for Blender Foundation’s *Tears of Steel* (CC BY 3.0). The [Flat preparation notes](flat/README.md) describe cropping, resizing and colour conversion.
