# Gemini Omni Flash — Prompting Guide

Distilled from Google's official Omni Flash documentation
(https://ai.google.dev/gemini-api/docs/omni). Read this before every
generation — at ~$1 per video, the prompt must be right the first time.

## Prompt anatomy

Write natural-language full sentences covering, in rough order:

1. **Subject** — who/what, with concrete visual detail ("a fluffy tabby cat",
   not "a cat").
2. **Action / motion** — what happens over the ~10 seconds. Omni has strong
   physics intuition; describe motion naturally ("slowly unfolds", "rolls
   fast on a chain-reaction track").
3. **Camera** — shot type and movement: "continuous handheld shot",
   "slow dolly-in", "static wide shot", "aerial view".
4. **Setting & lighting** — place, time of day, mood: "sunny windowsill",
   "soft morning light", "neon-lit alley at night".
5. **Style** — "cinematic", "anime", "stop-motion", "documentary footage".
6. **Audio** — ALWAYS specify. The model generates an audio track no matter
   what; direct it or get something arbitrary.

Example assembling all parts:

> Continuous, unbroken handheld shot of a fluffy tabby cat sitting on a sunny
> windowsill, slowly stretching and yawning, soft afternoon light, cinematic
> shallow depth of field. No dialogue, gentle ambient room tone.

## Single scene vs multi-shot

By default the model may cut between multiple shots. For one uninterrupted
scene, say it explicitly:

- "In a single unbroken scene"
- "In a single continuous shot"
- "No scene cuts"

## Removing unwanted elements

The API has no negative-prompt parameter. Put short negative phrases in the
prompt itself:

- "No dialogue"
- "No embellishments"
- "No extra sound effects"
- "No on-screen text"

## Audio direction

- "Include calm background music"
- "The video has a high energy techno beat"
- "The audio is a low tinny radio broadcast"
- "No dialogue" (critical — otherwise characters may talk)

## Timecode control

Sequence events naturally ("After 3 seconds, a woman enters") or with strict
timecode syntax:

```
[0-3s] A person is walking down the street
[3-6s] They stop and look up at the sky
[6-10s] Rain begins to fall, they open an umbrella
```

## On-screen text

Quote the exact string; the model renders it legibly:

> One word on the screen at a time: "did, you, know, that, Omni, can, do,
> awesome, text?"

## Reference images (--reference)

- **image_to_video**: the image is the starting point / motion guide.
  Useful phrasing: "turn this into realistic footage, using the drawing only
  as a guide for movement, do not show the drawing in the final video".
- **reference_to_video**: images are subjects to compose into a new scene
  ("A cat playfully batting at a ball of yarn" + cat.png + yarn.png).
- Tags for precision: `<FIRST_FRAME>` pins an image as the first frame;
  `<IMAGE_REF_N>` (0-based) references a specific attached image.

## Conversational editing (--continue-from)

Editing prompts must be SHORT. Over-describing causes unintended changes to
the whole scene.

Good:
- "Make this video anime"
- "Put a fashionable hat on this person"
- "Change the lighting to be more dramatic, keep everything else the same"

Bad: re-describing the entire scene with the one change embedded.

Append "keep everything else the same" when only a targeted change is wanted.

## Language

Write prompts in English — it is the only fully supported language. Translate
the user's intent; report results back in the user's language.

## Known limitations (do not fight these with prompts)

- Duration is fixed (~10s); fps/resolution are not selectable.
- Character consistency degrades across scene changes and camera pans.
- Video references up to 3s are accepted but not correctly processed — avoid.
- Audio references and multi-video references are not supported.
