# Flat cinema benchmark

**[GPU fix and retest](../gpu_fix/README.md)** · A patched libgail 1.1.0 completed 4K Flat encoding on the RTX 2080 SUPER and enabled Vulkan on the i7’s RX 580. This page documents the unmodified release.

[Per-host grades](results/host_grades.csv)

At 230 Mbit/s **Kakadu won on CPU** on both hosts. It encoded 4K at 12.01 fps on the Ryzen and 7.39 fps on the i7. **libgail CUDA on the RTX 2080 SUPER** led 2K encoding at 98.78 fps and 4K decoding at 97.20 fps. Every 4K CUDA film encoding configuration failed. Kakadu was the fastest reliable 4K encoder in this baseline. The four completed 4K paths differed by less than 0.03 dB in mean PSNR. These measurements do not establish visibility in a cinema.

## What is fixed

The [Flat format](https://dcpomatic.com/faq/31) uses a 1.85 ratio at both sizes. Each input is a headerless interleaved X′Y′Z′ raster, with unsigned 12-bit codes in the low bits of little-endian 16-bit words, one sample per component per pixel. The worker rejects unexpected byte counts. The application preloads every image before starting its clock. Input files contain no audio, metadata, blank surround or row padding.

| Master | Dimensions | Pixels | File bytes |
|---|---:|---:|---:|
| 2K | 1998 × 1080 | 2,157,840 | 12,947,040 |
| 4K | 3996 × 2160 | 8,631,360 | 51,788,160 |

[Master manifest](results/masters.csv) lists the hashes. The master files are generated locally and ignored by Git. The 4K picture has exactly four times the sample count of 2K. Compare implementations within a resolution. At each target, the **compressed** byte count is still a measured result. Rate control can allocate different amounts to different pictures. [Matched encodes](results/matched_encodes.csv) check the quality effect by requesting Kakadu re-encodes at each other path’s achieved size.

## The sources

The six film frames come from [Netflix Open Content](https://opencontent.netflix.com/), *Chimera* and *Sparks*, © Netflix, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [The film manifest](films.json) lists the direct 16-bit TIFF links and SHA-256 hashes. Source frame numbers identify the shots within each title. We centre-cropped 50 pixels from each side of each 4096 × 2160 film frame. Each title contributes three individual frames. This is a picture test at 24 fps, with no temporal frame rate conversion.

We interpreted *Chimera* as P3-D65 PQ and *Sparks* as BT.2020 PQ. We applied the [ST 2084 inverse transfer](https://colour.readthedocs.io/en/latest/generated/colour.models.eotf_ST2084.html) and converted to linear P3-D65. This run uses a common SDR trim for the cinema benchmark. With peak channel p in units of 100 cd/m², p stays unchanged through 0.5 and maps to 1 − 0.25/p above that. The channels scale together. A colourist’s theatrical grade may differ.

The other six frames use the [same high-resolution RAW sources](../src/sources.json) from [raw.pixls.us](https://raw.pixls.us/) under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). These include a 6144 × 3456 Blackmagic Pocket Cinema Camera 6K Pro DNG, two Pocket 4K shots, an URSA 4K DNG, a Sony a7C ARW and a Panasonic S5 II RW2. LibRaw through rawpy uses AHD, camera white balance and automatic brightness for 16-bit linear sRGB. The camera block deliberately retains detail and noise that a finished grade might suppress.

Both sets use the largest exact 37:20 rectangle centred on the active area. Floating-point Lanczos resampling produces each size directly from the same crop. Every crop is at least 3996 × 2160. Conversion to D65 XYZ uses a 48/52.37 scale followed by gamma 2.6 and 12-bit rounding. Resizing, colour conversion and file I/O are outside the timed interval. [Input details](results/inputs.json) give crop bounds, changes and hashes. The viewer converts central crops to 8-bit sRGB and offers randomized A/B assignment, a reference view and amplified Y′ error.

## Reading the results

- [Timings](results/timings.csv) include the selected backend, command, warnings, frame count and nanoseconds. A worker normally warms one image, then times three batches. CPU batches contain six frames and GPU batches contain the same six repeated four times. The clock includes memory copies, layout changes, GPU transfers and draining the last frame. The host is a shared desktop. Clocks were unlocked.
- [Per-scene scores](results/quality.csv) use one saved stream per setting and scene. A separate SIZ parser checks the actual dimensions, component count, precision, sampling, tile bounds and cinema profile. OpenJPEG is the common decoder for scoring. scikit-image evaluates XYZ PSNR and Gaussian Y′ SSIM with a peak of 4095. jpylyzer and gail-check provide independent checks. [Decoder differences](results/decoder_deltas.csv) compare outputs on identical streams.
- [Summary](results/summary.csv) and [i7 summary](results/i7/summary.csv) give both sets equal weight, using the harmonic mean of the two batch median rates. [Film](results/film/summary.csv) and [camera](results/camera/summary.csv) results are available separately. The [host comparison](results/host_comparison.csv) aligns CPU settings. Camera and film timings are from fresh Flat runs.
- The main sweep covers 50, 100, 150, 200, 230 and 250 Mbit/s. CPU requests 24 threads and GPU requests three slots. At 230 Mbit/s we also check one and 12 threads, one and six slots, a libgail 24-thread two-frame pipeline and reduced decodes. CPU modes use the same thread requests on both hosts, so 24 oversubscribes the i7. Additional non-cinema testing covers the OpenJPEG generic masks 0–63 and a reversible 5/3 control. See the style and reduce columns in the raw tables.
- Failed 4K GPU jobs retry three batches of six. If needed three independent processes try one batch of six apiece. Only successful trials contribute speeds. An incomplete cell has no pooled score or speed. Errors remain in failures.jsonl under each affected source set. A logged fallback may include warm-up. Throughput grades use the slower of the best pooled directions. A+ starts at 48 fps, A at 24, B at 12, C at 4.8 and D below. Hold overrides the grade for a failed encode job or confirmed size or structural violation at the grading point.
- A separate [standalone CUDA check](results/single_frames.csv) uses one fresh gail-enc process per image, a single slot and a 230 Mbit/s 4K Flat target. This records fallback and scores separately from the batch measurements.
- The [i7 device probe](results/i7/vulkan.txt) records the RX 580 subgroup range. This libgail build requires 32 for Vulkan encode. The RX 580 exposes only 64 and both explicit Vulkan probes failed. [libgail hardware requirements](https://github.com/Josephur/libgail/blob/v1.1.0/docs/LIBRARY.md#supported-hardware) describe CUDA and Vulkan support. No GPU timings are attributed to the i7.

## Running again

For requirements and the private Kakadu SDK layout see the [repository instructions](../README.md). Start at the repository root. Allow around 40 GB locally and 25 GB on the CPU machine. Run `flat/run.sh` on the RTX host to replace its Flat measurements and publish reports against the supplied i7 results. The existing Scope files are independent. Use `CPU_ONLY=1 flat/run.sh` in a separate, clean checkout on the second machine. To refresh a two-host report, copy the second host’s `flat/results/{camera,film}` under the first host’s `flat/results/i7/` before publishing. Both input manifests must match, including the XYZ hashes. The published run copied the precomputed masters and verified them on each machine.

To regenerate the analysis after timing, use the following commands. They rely on the local worker, libraries, saved streams and decodes under the ignored cache directories. Run one process at a time. This report’s hardware labels and conclusions describe the measured hosts and should be reviewed after any hardware or software change.

```bash
source flat/env.sh
for group in camera film; do
    CORPUS=$group python3 check.py
    CORPUS=$group python3 ../src/score.py
done
python3 masters.py
python3 single.py
python3 ../src/matched.py
python3 viewer.py
python3 publish.py
python3 verify_flat.py
```
