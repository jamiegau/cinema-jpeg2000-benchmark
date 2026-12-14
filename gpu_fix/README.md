# libgail GPU fix and cinema retest

13 December 2026 · Flat 1.85 · 12-bit X′Y′Z′ · 24 fps · Ubuntu 26.04

**Keep the RX 580 for 2K encoding on the i7.** It averaged 33.48 fps at 230 Mbit/s. Kakadu on the i7 CPU remains the better choice for 2K playback at 30.85 fps. For full-resolution 4K at 24 fps, the RTX 2080 SUPER is the only tested GPU with sufficient throughput in both directions at the fastest settings. These are short throughput measurements on shared desktops. Individual frames can still miss deadlines.

The [patch](libgail-1.1.0.patch) applies to [libgail v1.1.0](https://github.com/Josephur/libgail/tree/v1.1.0), commit `60816563c87d9c2c6b91d73c1c12c67672726fcb`. These are experimental builds. The [upstream MIT notice](LICENSE.libgail) accompanies the patch. The [Flat baseline](../flat/README.md) covers the unmodified release.

## What changed

* On a Tier-1 symbol overflow, the GPU skipped entropy coding but continued to scan and copy blocks. A reused block could contain a plane count in the offset field and a byte length left over from the last frame. On CUDA that can produce an unaligned read. The patch clears those fields and the pass count on both GPU backends before the CPU retries the frame. The original capacity plus this guard alone finished the previously failing 4K film test at 250 Mbit/s with [nine CPU fallbacks](results/guard-only.log). This is strong evidence for the failure mechanism. We did not trace the exact failing GPU instruction.
* The per-block symbol budget doubles from 6,144 to 12,288 bytes, subject to the existing 64 MiB minimum per slot. The dependent output buffer grows too. Both changes feed the library's memory estimate. The RTX fitted five of six requested 4K slots, about 980 MiB per slot. Request three for lower memory use.
* The RX 580 exposes 64-lane Vulkan subgroups. The shader now uses the lower 32 lanes for each 32-column code-block. The host schedules two blocks per 128-thread workgroup on that card. Devices using 32 lanes still schedule four. This preserves the encoder's column indexing and allows the Vulkan decoder to initialise too.
* The command-line XYZ reader converted every sample in place in GPU upload memory. It now uses a reusable 128 KiB CPU buffer and writes each converted sample to the GPU buffer once. The 12-bit conversion formula is unchanged. This change only affects XYZ file input in the tools.

## Results at 230 Mbit/s

Each number is the harmonic mean of the film and camera batch medians. The main runs used three slots. The last column is a separate 4K encoding test with six slots requested. Decoding used common OpenJPEG streams. Rates include transfers and exclude file access.

| GPU | 2K encode | 2K decode | 4K encode | 4K decode | 4K encode, more slots |
|---|---:|---:|---:|---:|---:|
| RTX 2080 SUPER, CUDA | 68.33 | 119.94 | 23.10 | 74.45 | **37.46** |
| Radeon RX 580, Vulkan | 33.48 | 18.67 | 11.90 | 15.73 | **14.40** |

At three slots, mean 4K PSNR was 41.141 dB on CUDA and 41.135 dB on Vulkan. Both were within 0.01 dB of the original Kakadu result at this target. No projection viewing test was conducted. These checks cover codestreams only. A complete DCP still needs validation.

### Compression and byte limits at 250 Mbit/s

This supplies the missing 4K CUDA measurement from page 8 of the original Flat report. The picture cap at 24 fps is 1,302,083 bytes. Each row covers the same twelve scenes.

| Patched 4K encoder | Actual Mbit/s | Peak bytes | Bytes below cap | Over cap | QC flags |
|---|---:|---:|---:|---:|---:|
| RTX 2080 SUPER, CUDA | 247.750 | 1,302,062 | 21 | 0 | 0 |
| Radeon RX 580, Vulkan | 247.795 | 1,302,024 | 59 | 0 | 0 |

Leave headroom for delivery. Only a few bytes separated the largest frames from the ceiling. See [all six bitrate targets](results/summary.csv), [CUDA timings](results/rtx-jobs.csv) and [Radeon timings](results/amd-jobs.csv).

### Validation

Each GPU completed 28 jobs, each with a warm-up and three timed batches of 24 frames. There were no logged CPU fallbacks in these runs. Both hosts used [identical inputs](results/inputs.sha256) from the [Flat masters](../flat/results/masters.csv). The [CUDA](results/rtx-encodes.csv) and [Vulkan](results/amd-encodes.csv) sets each contained 120 saved codestreams. All passed the cinema header, component budget, frame budget, jpylyzer and gail-check tests. OpenJPEG decoded each for PSNR and SSIM. The [CUDA](results/rtx-decodes.csv) and [Vulkan](results/amd-decodes.csv) decoders differed from OpenJPEG by at most one code value in 96 comparisons combined.

A second test ran the actual command-line tools on ten shuffles of the same twelve 4K shots at 250 Mbit/s with three slots. The two timing columns isolate the XYZ reader change after the GPU fixes. All input files were local and could be cached. This five-second sequence evaluates scene changes and slot reuse. A full feature, different media storage and sustained clock speeds remain untested.

| GPU | Original reader, fps | Buffered reader, fps | Decode, fps | Frame checks |
|---|---:|---:|---:|---|
| RTX | [1.32](results/rtx-cli-before-reader.log) | [29.24](results/rtx-cli.log) | 73.7 | [120/120](results/rtx-sequence.csv) |
| RX 580 | [1.60](results/amd-cli-before-reader.log) | [13.53](results/amd-cli.log) | 15.4 | [120/120](results/amd-sequence.csv) |

Each final sequence also passed a separate OpenJPEG decode against the expected source order, size and byte-limit checks and gail-check. Both [upstream test suites](results/upstream.txt) passed on the RTX host. Two optional checks skipped an unavailable HDR video. On the i7 the upstream [2K encoder](results/gpu2k.log), [4K encoder](results/gpu4k.log), [2K decoder](results/gpudec2k.log) and [4K decoder](results/gpudec4k.log) tests passed on the Radeon.

## Use the tested builds

Run from the project root. The [launcher](gail) selects the private library at `.cache/gpu-fix/candidate` for that invocation. No system libraries, drivers or permanent user permissions were changed. Use a fresh output folder. The examples take one 4K Flat XYZ file per frame with low-aligned 12-bit samples as described in the [master specification](../flat/README.md).

On the RTX workstation, the CUDA 13.4.92 plugin targets compute capability 7.5. The tested driver was 595.112.07.

```bash
gpu_fix/gail enc cuda --profile 4k --container flat --fps 24 --mbps 230 --slots 6 --xyz-dir flat/masters/4K -o out-cuda -v
gpu_fix/gail dec cuda -i out-cuda --low-bits -o decoded-cuda -v
```

Run the Vulkan tests as a user with access to the GPU render node. The RX 580 used Mesa RADV 26.0.8. Replace the input folder with your own XYZ directory for new footage.

```bash
./gpu_fix/gail enc vulkan --profile 4k --container flat --fps 24 --mbps 230 --slots 6 --xyz-dir flat/masters/4K -o out-vulkan -v
./gpu_fix/gail dec vulkan -i out-vulkan --low-bits -o decoded-vulkan -v
```

For 2K, set the profile to `2k`, use `flat/masters/2K` and request three slots. Watch the log for device selection, fallback and compliance warnings. The [RTX](results/rtx-binaries.sha256) and [Radeon](results/amd-binaries.sha256) build manifests can be checked under `.cache/gpu-fix`.

## Reproduce

Use [build.sh](build.sh) with Git, CMake, a C++17 toolchain, Vulkan development headers, glslc and the appropriate CUDA toolkit for NVIDIA. It checks the upstream revision and applies the patch in a private clone. The build refuses to replace an existing installation. Set `GAIL_FIX_PREFIX` to a new absolute directory to keep more than one build. To build just Vulkan and CPU, pass `-DGAIL_ENABLE_CUDA=OFF`. To reproduce the Turing build, pass `-DGAIL_ENABLE_CUDA=ON -DGAIL_CUDA13_ARCHS=75` with CUDA 13.4 available.

On a host with the original Flat cache and dependencies, `gpu_fix/regression.sh cuda` or `gpu_fix/regression.sh vulkan` creates an isolated test folder. It uses the original Flat worker and checks hashes before timing. The measurement on the i7 used a worker built without the unused Kakadu bindings and copies of the identical inputs. The Radeon outputs were copied back, checked by SHA-256 and scored on the same workstation as the RTX outputs. Run `python3 gpu_fix/summarize.py` to regenerate the pooled table from the saved CSVs. The original release can be used independently via the existing benchmark scripts.
