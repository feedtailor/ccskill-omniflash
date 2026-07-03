# ccskill-omniflash

[日本語版 README](README.ja.md)

A Claude Code skill for video generation using Google Gemini Omni Flash
(Interactions API). Part of the **ccskill** series
([ccskill-nanobanana](https://github.com/feedtailor/ccskill-nanobanana) and
[ccskill-gptimage](https://github.com/feedtailor/ccskill-gptimage) are its
sister skills for still images).

## Features

- **~10-second, 720p videos with audio** via `gemini-omni-flash-preview`
- **Conversational editing**: refine a generated video multi-turn with
  `--continue-from <interaction_id>` ("make it anime", "add a hat", …)
- **Image-to-video / reference-to-video**: animate a sketch or photo, or
  compose reference subjects into a new scene
- **One-command install**: clone → `./install.sh` → done
- **Works everywhere**: registers a user-level Claude Code skill and a
  `ccskill-omniflash` CLI available from any project
- **Generation records**: every video gets a JSON metadata sidecar
  (prompt, options, interaction ID)
- **Built-in gallery**: all generated videos are stocked user-wide; browse
  them anytime with `ccskill-omniflash browse` (MidJourney-style local
  gallery, static HTML/CSS/JS only — no database, no server-side code)

## Cost warning

Gemini Omni Flash is a paid API: **$0.10 per second of video ≒ $1 per
10-second video**. Craft prompts carefully; avoid trial-and-error loops.

## Requirements

- **Python 3.10+** (on Apple Silicon, a native arm64 build is preferred —
  the installer detects this automatically)
- **Gemini API key** — get one at [Google AI Studio](https://aistudio.google.com/apikey)
  > Note: video generation requires billing setup.

## Setup

```bash
# 1. Clone
git clone https://github.com/feedtailor/ccskill-omniflash.git
cd ccskill-omniflash

# 2. Configure your API key
echo 'GEMINI_API_KEY=your-api-key-here' > .env

# 3. Install
./install.sh
```

`install.sh` is idempotent and does everything:

1. Finds Python 3.10+ (preferring a native-arch build on Apple Silicon) and
   builds the venv with dependencies (google-genai >= 2.3.0)
2. Installs the `ccskill-omniflash` command into `~/.local/bin`
3. Registers the user-level Claude Code skill (`~/.claude/skills/ccskill-omniflash`)
4. Checks your API key configuration (presence only; secrets are never read)

## Usage

In any Claude Code project, just ask:

> "Generate a short video of a paper crane unfolding on a desk"

Claude crafts the prompt (following the built-in prompting guide), runs the
command, and reports the file path plus the interaction ID for follow-up
edits.

### CLI

```bash
ccskill-omniflash generate "a red paper crane unfolding on a wooden desk, single continuous shot, no dialogue"
ccskill-omniflash generate "..." --aspect 9:16
ccskill-omniflash generate "animate this sketch into realistic footage" --reference ./sketch.png
ccskill-omniflash generate "make the lighting golden hour, keep everything else the same" --continue-from <interaction_id>
ccskill-omniflash browse     # browse everything you have generated
ccskill-omniflash doctor     # diagnose your setup
```

### Options

| Option | Description | Default | Choices |
|--------|-------------|---------|---------|
| `--aspect` | Aspect ratio | `16:9` | `16:9`, `9:16` |
| `--output` | Output directory | `./generated_videos` | any path |
| `--reference` | Reference image(s), repeatable | none | png / jpg / webp |
| `--task` | Generation task hint | auto-inferred | `text_to_video`, `image_to_video`, `reference_to_video`, `edit` |
| `--continue-from` | Interaction ID for conversational editing | none | ID printed by a previous run |
| `--delivery` | Video delivery mode | `inline` | `inline`, `uri` |
| `--timeout` | API timeout (seconds) | `600` | any int |

Duration (~10s), resolution (720p), and fps are fixed by the model and not
configurable; negative prompts are expressed inside the prompt text.

## Gallery

Every generated video (from any project) is stocked into
`~/.ccskill-omniflash/gallery/` (override with `CCSKILL_OMNIFLASH_GALLERY_DIR`).

```bash
ccskill-omniflash browse
```

Serves a local, MidJourney-style gallery at `http://127.0.0.1:8766/`:
video grid with hover preview, aspect-ratio filter, detail view with player
and prompt/options sidebar, keyboard navigation (←/→), video download, and
copy buttons for the prompt, a ready-to-run re-generation command, and a
conversational-edit command. Static HTML/CSS/JS only.

The server binds to `127.0.0.1` by default. When developing on a remote
machine, use `--bind` (e.g. `ccskill-omniflash browse --bind 0.0.0.0`) to
view the gallery from another machine.

## Output Files

```
generated_videos/
├── 20260703_214701.mp4        # the video (~10s, 720p, with audio)
└── 20260703_214701.mp4.json   # metadata sidecar
```

```json
{
  "model": "gemini-omni-flash-preview",
  "prompt": "a shiba inu puppy chasing autumn leaves ...",
  "aspect_ratio": "16:9",
  "task": null,
  "reference_images": [],
  "previous_interaction_id": null,
  "interaction_id": "v1_Ch...",
  "mime_type": "video/mp4",
  "delivery": "inline",
  "timestamp": "2026-07-03T21:47:01"
}
```

The `interaction_id` is what you pass to `--continue-from` to keep editing
the same video conversationally.

## Updating

```bash
cd /path/to/ccskill-omniflash && git pull
```

Symlinks pick up the update immediately; no re-install needed.

## Uninstalling

```bash
ccskill-omniflash uninstall
```

Removes the command and skill symlinks. The repository, venv, and your
gallery store are kept intact.

## Testing

```bash
venv/bin/python -m pytest tests/ -v
```

All tests run offline (API calls are mocked; no charges).

## Specifications

- **Model**: `gemini-omni-flash-preview` (public preview; via the Gemini
  Interactions API, `client.interactions.create`)
- **Output**: ~10-second MP4 (H.264 + AAC audio), 1280x720 or 720x1280
- **Filename**: timestamp format (e.g., `20260703_153045.mp4`)
- **Watermark**: generated videos include SynthID

## Troubleshooting

Run `ccskill-omniflash doctor` first.

| Symptom | Fix |
|---|---|
| `command not found` | re-run `./install.sh`; ensure `~/.local/bin` is in PATH |
| API key error | set `GEMINI_API_KEY` (env var or `.env` in the repo root) |
| `interactions` attribute missing | google-genai too old — re-run `./install.sh` |
| native-wheel build failure (Apple Silicon) | `CCSKILL_OMNIFLASH_PYTHON=/path/to/arm64/python3 ./install.sh` |
| generation timeout | retry, or raise `--timeout` |

## License

MIT
