# Signal 707 Broadcast Console

**Complex in volume. Simple in architecture. Zero custom Python.**

A **707-node**, **100% `comfy-core`** Broadcast Anthology Studio workflow — arranged as a **neon rainbow `C O M F Y` mosaic** — plus two reusable optical post-processing Subgraph Blueprints for ComfyUI (`>=0.46.0`), engineered for single **16 GB VRAM** workstations (Windows / Linux / macOS) with **zero third-party custom node packs** and **zero runtime Python code**.

![Signal 707 Broadcast Console — 707 Rainbow comfy-core Nodes spelling COMFY](example_workflows/signal_707_broadcast_console.webp)

---

## Why Zero-Python & 100% `comfy-core`?

- **Zero custom Python logic:** `__init__.py` exports empty `NODE_CLASS_MAPPINGS = {}` so ComfyUI mounts `example_workflows/` and `subgraphs/` natively with zero startup hooks, zero `requirements.txt`, zero network calls, zero subprocesses, and zero dependency conflicts.
- **Zero third-party pack breakage:** Every single one of the **707 functional nodes** (`1,459` typed links, `0` filler `Note`/`MarkdownNote`/`Reroute` nodes, `100%` causal ancestors of the terminal `SaveVideo` node) uses built-in `comfy-core` nodes.
- **Left-to-right `C → O → M → F → Y` wave execution:** All 707 nodes are mapped in wave and topological order across the five rainbow letter groups (`C` Cyan/Blue → `O` Emerald/Teal → `M` Championship Gold → `F` Crimson/Coral → `Y` Royal Purple with Championship Gold ON-AIR output), with hard `BatchImagesNode` synchronization barriers (`B3->4` and `B4->5`) so each model family loads once per episode on a 16 GB GPU.
- **Per-Act H.264 memory ceiling:** Each 5-shot Act encodes directly to H.264 inside Wave 6 (`CreateVideo`) before `ConcatenateVideo` joins all 4 Acts with the Wave 2 mastered soundtrack, keeping host RAM bounded instead of holding 612 raw float32 HD frames simultaneously.

---

## Opening in ComfyUI

1. Install **Signal 707 Broadcast Console** from ComfyUI Manager / Comfy Registry.
2. Open **Workflow → Browse Templates → Extensions → Signal 707 Broadcast Console → `signal_707_broadcast_console`**.
3. Edit any of the top-left **Master Director Console** cards (*Episode Premise*, *Visual Cinematography Bible*, *Score Instrumentation Bible*, *Master Episode Seed*) and press **Run**.
4. You can also drop either bundled Global Subgraph Blueprint directly onto any canvas from the node search palette:
   - `Signal 707 - 3-Frame Optical Dissolve` (`subgraphs/signal_707_optical_dissolve.json`)
   - `Signal 707 - Broadcast Optical Grade` (`subgraphs/signal_707_broadcast_grade.json`)

---

## Exact 707-Node Architecture Ledger

| Console Zone / Wave | Functional Nodes | What It Does |
|---|---:|---|
| **0. Master Director Console & Seed Matrix** | **42** | 5 creative director controls, 1 Master Seed, 25 prime-stride `ComfyMathExpression` seed trim-pots, 11 shared `comfy-core` model loaders & schedulers |
| **1. Wave 1 — On-Canvas Qwen3-4B Showrunner** | **52** | `TextGenerateV2` authors a 4-Act, 20-shot screenplay JSON → `RegexReplace` normalizes any stray spaces in keys → `SaveText` archives it → 48 `JsonExtractString` parsers fan out global anchors, 4 Act score cues, 20 shot visuals, and 20 camera directions |
| **2. Wave 2 — 4-Act Stable Audio Score & Mastering** | **44** | Composes 4 Act musical movements (`6.375 s` each) + continuous `25.500 s` ambient orbital drone (`-14 dB`), shapes each Act with `AudioEqualizer3Band`, splices via `AudioConcat` + `AudioMerge`, and commits `SaveAudio` |
| **3. Wave 3 — Master Look Plate & 20 Keyframes** | **105** | Reuses Wave 1's `qwen_3_4b` CLIP handle with `Z-Image-Turbo` (`8` steps, CFG `1.0`) to render 1 Master Palette Plate + 20 unrolled `768×448` keyframes |
| **4. Wave 4 — Sync Barrier, LAB Lock & Detail Polish** | **84** | Barrier `B3->4` (`BatchImagesNode` 20-in → `ColorTransfer` `reinhard_lab` against Master Look Plate) → 20 low-denoise (`0.30`) 2nd-pass latent polish strips → Barrier `B4->5` (`BatchImagesNode` 20-in → batched `ImageSharpen`) |
| **5. Wave 5 — 20-Track LTX-Video Motion Deck** | **141** | `LTX-Video 2B 0.9.8 Distilled` (`8` steps, `33` frames @ `24 fps`) animates all 20 color-locked keyframes using per-shot camera directions and `VAEDecodeTiled` |
| **6. Wave 6 — Optical Dissolves, HD Grade & MP4 Mux** | **239** | 16 × 3-frame weighted optical cross-dissolves (`25% / 50% / 75%` ramps → four `153`-frame Acts = `612` frames = `25.500 s`), shared `1280×720` feathered anamorphic vignette, 4 Act HD mastering strips (`RealESRGAN_x2plus` → Lanczos `1280×720` → halation → Bayer-8 phosphor → vignette → sharpen → H.264 `CreateVideo`), `ConcatenateVideo` (+ Master Audio) → `SaveVideo` |
| **EXACT GRAND TOTAL** | **707** | **100% `comfy-core` • 1,459 typed links • 5 rainbow `C O M F Y` groups • 0 filler** |

---

## Models Referenced (Embedded with `properties.models` Download URLs)

All model loaders carry standard ComfyUI `properties.models` metadata for automatic download resolution:

| Folder | Model File | Used In |
|---|---|---|
| `text_encoders` | `qwen_3_4b.safetensors` | Wave 1 Showrunner LLM + Wave 3/4 Keyframes (shared handle) |
| `diffusion_models` | `z_image_turbo_bf16.safetensors` | Wave 3 Keyframes + Wave 4 Detail Polish |
| `vae` | `ae.safetensors` | Wave 3 & Wave 4 VAE |
| `checkpoints` | `stable-audio-open-1.0.safetensors` | Wave 2 4-Act Score + Ambient Drone |
| `text_encoders` | `t5-base.safetensors` | Wave 2 Audio Conditioning |
| `checkpoints` | `ltxv-2b-0.9.8-distilled.safetensors` | Wave 5 20-Shot Motion Synthesis |
| `text_encoders` | `t5xxl_fp16.safetensors` | Wave 5 Motion Conditioning |
| `upscale_models` | `RealESRGAN_x2plus.pth` | Wave 6 HD Broadcast Upscaling |

## License

MIT — see [LICENSE](LICENSE).
