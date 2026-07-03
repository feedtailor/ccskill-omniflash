---
name: ccskill-omniflash
description: |
  Skill for video generation needs.
  Generate and conversationally edit ~10-second videos with audio via
  Google Gemini Omni Flash (Interactions API).
  Supports text-to-video, image-to-video (animate a sketch/photo),
  reference-based generation, and multi-turn conversational editing.
  EXPENSIVE: about $1 per video — always confirm before generating.
---

# ccskill-omniflash — Gemini Omni Flash Video Generation Skill

## Overview

This skill generates ~10-second, 720p videos **with audio** using Google
Gemini Omni Flash (Interactions API). The user states their intent ("I want a
short clip of ..."); Claude crafts a structured prompt, chooses parameters,
and runs the command. Users are not expected to write prompts themselves.

Sister skills: `ccskill-nanobanana` / `ccskill-gptimage` (still images).
If the user wants a still image, use those instead.

## Cost — read this first

**Video generation is expensive: $0.10 per second ≒ $1 per 10-second video**
(roughly 30x the cost of a Nano Banana Lite image). Therefore:

- Confirm the prompt with the user before generating when the request is
  ambiguous. Never generate speculatively.
- Prefer one well-crafted generation over trial-and-error iteration.
  Read the prompting guide before every generation.
- For refinement, prefer conversational editing (`--continue-from`) with a
  short, targeted instruction — but remember each edit is also a full-price
  generation.

## Prerequisites

- The repository is installed via `./install.sh`, which registers the
  `ccskill-omniflash` command in `~/.local/bin`.
- If the command is not on PATH, fall back to the venv directly:
  `$CCSKILL_OMNIFLASH_DIR/venv/bin/python $CCSKILL_OMNIFLASH_DIR/generate_video.py "prompt"`
- A Gemini API key must be configured (`GEMINI_API_KEY` env var, or `.env` in
  the repository root). Get one at https://aistudio.google.com/apikey
- If anything fails, run `ccskill-omniflash doctor` to diagnose.

## Usage

```bash
ccskill-omniflash generate "prompt" [options...]
```

The command blocks until the video is ready (typically 1–3 minutes).

### Options

| Option | Description | Default | Choices |
|--------|-------------|---------|---------|
| `--aspect` | Aspect ratio | `16:9` | `16:9`, `9:16` |
| `--output` | Output directory | `./generated_videos` | any path |
| `--reference` | Reference image(s), repeatable | none | png / jpg / webp |
| `--task` | Generation task hint | auto-inferred | `text_to_video`, `image_to_video`, `reference_to_video`, `edit` |
| `--continue-from` | Interaction ID for conversational editing | none | ID printed by a previous run |
| `--delivery` | Video delivery mode | `inline` | `inline`, `uri` (for large videos) |
| `--timeout` | API timeout in seconds | `600` | any int |

Fixed by the model (not configurable): duration ~10s, 720p, audio included.
Negative prompts / fps / resolution parameters are not supported by the API —
control everything through prompt wording.

### Examples

Text to video (audio is generated too — always specify what you want to hear):
```bash
ccskill-omniflash generate "A red paper crane unfolding on a wooden desk, soft morning light, single continuous shot, no dialogue, gentle ambient sound"
```

Vertical video for social media:
```bash
ccskill-omniflash generate "..." --aspect 9:16
```

Animate a sketch or photo (image-to-video):
```bash
ccskill-omniflash generate "Turn this into realistic footage, using the drawing only as a guide for movement" --reference ./sketch.png --task image_to_video
```

Subject reference (put these subjects into a new scene):
```bash
ccskill-omniflash generate "A cat playfully batting at a ball of yarn" --reference ./cat.png --reference ./yarn.png --task reference_to_video
```

Conversational editing (each run prints its interaction ID; reuse it):
```bash
ccskill-omniflash generate "Make the lighting golden hour, keep everything else the same" --continue-from v1_Ch...
```

## Prompting Guide (read before crafting prompts)

Read [guides/prompting.md](guides/prompting.md) when crafting non-trivial
prompts. Key principles:

- Natural language, full sentences; specific subject/motion/camera/lighting.
- Single scene? Say "single continuous shot" / "no scene cuts" explicitly
  (the model cuts between shots by default).
- Always direct the audio ("no dialogue", "calm background music", …) —
  otherwise you get whatever the model imagines.
- Editing prompts must be SHORT and targeted ("Make this video anime",
  "keep everything else the same"). Over-describing causes unintended changes.
- Timecodes: `[0-3s] ... [3-6s] ...` for precise sequencing.
- On-screen text: quote the exact string in the prompt.

## Output

- Videos are saved to the output directory (default: `./generated_videos`),
  filename is a timestamp (e.g., `20260703_153045.mp4`).
- A JSON metadata sidecar `{video}.json` is written next to each video,
  recording prompt, aspect ratio, task, references, and the `interaction_id`
  (needed for later conversational editing).
- Every video is also stocked into the user-wide gallery store
  (`~/.ccskill-omniflash/gallery/`, override with `CCSKILL_OMNIFLASH_GALLERY_DIR`),
  regardless of which project it was generated from.
- After generating, tell the user the file path AND the
  `--continue-from <id>` hint so they can iterate later.

## Browsing Generated Videos

```bash
ccskill-omniflash browse            # serves the gallery at http://127.0.0.1:8766/
ccskill-omniflash browse --port 9000
ccskill-omniflash browse --bind 0.0.0.0   # for remote-dev: view from another machine
```

Opens a MidJourney-style local gallery (static HTML/CSS/JS, no DB): video
grid with hover preview, detail view with player, prompt/re-run/continue-from
copy buttons, keyboard navigation, download.

## Notes

- Public preview model (`gemini-omni-flash-preview`); behavior and limits may
  change.
- English prompts are the most reliable (other languages are not fully
  supported yet) — translate the user's intent into an English prompt, and
  report back in the user's language.
- Character consistency across scene changes has known limitations.
- Uploading images of recognizable real people may be restricted by region.
- Generated videos include a SynthID watermark.

## Troubleshooting

Run `ccskill-omniflash doctor` first. Common issues:

| Symptom | Fix |
|---|---|
| `command not found: ccskill-omniflash` | `cd <repo> && ./install.sh`, ensure `~/.local/bin` is in PATH |
| API error mentioning key | Configure `GEMINI_API_KEY` (env or repo `.env`) |
| google-genai too old / no `interactions` attr | `cd <repo> && ./install.sh` (needs google-genai >= 2.3.0) |
| Timeout during generation | Retry; or raise `--timeout` (generation can take minutes) |
| Native-wheel build failure on Apple Silicon | Use a native arm64 Python: `CCSKILL_OMNIFLASH_PYTHON=/path/to/arm64/python3 ./install.sh` |
