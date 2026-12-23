# Run the private desk

For requested dedicated chats, use [the native chat procedure](chats.md) when confirming a channel and starting a selected video. Use [the role guide](roles.md) to resume. Plain desk commands work independently.

Use Python 3.10+ from the kit directory. Substitute `python3` if needed. There are no required packages. Run `python scripts/channelcraft.py --root "CHANNELS_PATH" doctor` with your workspace’s absolute channels path to see which optional binaries are on PATH. The [note route](../templates/manual.md) works without Python.

The `artcraft` results separate the desktop app from its command-line tool for PhotoCraft, EffectCraft and FilmCraft. The check looks on PATH, in per-user ArtCraft folders on Windows and in common Applications folders for macOS apps. A false result means the tool was not found in those locations. Custom installs may still work. Nothing is launched, installed or licensed by this check. Confirm the chosen app opens and exports a small test before relying on it. See [which tools to recommend](../setup/tools.md#animation-and-editing).

## Start a channel

For guided setup use [START.md](../START.md). [Phase 0 discovery](phase0.md) takes the workspace folder as `--workspace`. Only after a direction is chosen, run the desk script in `.agents/skills/channelcraft/scripts/` and supply `--root channels` from the workspace root, or use the absolute channels path. Use `list` and open the matching `HQ.md` and `pitches.md` before starting an episode. Never run `init` for a channel created by onboarding.

The standalone examples below use a different, manual setup. The standalone default is `~/ChannelCraft-work`. Override it with `--root "PATH"` **before** the command. Choose a private directory outside source repositories. Keep the same root across sessions.

```sh
python scripts/channelcraft.py list
python scripts/channelcraft.py init small-space --name "Small Space" --audience "Renters with one room" --promise "Test one reversible fix per episode" --format long --style host
python scripts/channelcraft.py start small-space lamp-test --idea "Can one desk lamp make a tiny room easier to film in?"
python scripts/channelcraft.py brief small-space lamp-test
python scripts/channelcraft.py board small-space
```

`init` creates a separate profile. The agent can edit preferences, tools and exclusions there while preserving identity. `start` requires a fresh episode slug. Optionally override `--format short|long` and `--style host|faceless|screen|hybrid` per episode. Do not use private identity details in slugs. The board and index are generated snapshots. Never hand-edit them. A private profile represents preferences only. Each episode has separate working sheets and versioned media under `reviews/`.

## Pick up work

1. Run `brief` for the specified channel and episode. Compare the latest real instruction, profile, holds, decisions and actual files. Read the indicated contract and fill only that working sheet. Never edit the kit templates during production.
2. Run `brief` **again after editing**. Check `changed`. Use the returned `token` for the next action. It detects intervening edits to the state, profile, notes and attached review. Replace TOKEN below. One writer per workspace. The token is a freshness check, not a lock or proof of identity.
3. Record a decision only after the person actually made it. `note` preserves the stage. `advance` records the evidenced decision and moves one step. `revise` reopens the indicated stage and clears that decision and all later ones. Reopening review or earlier also detaches the preview. Handoff-only and learning-only corrections keep the reviewed file. History and files remain available. Respond to a stop immediately.
4. If the preview changes, revisit review or the earlier affected stage and use a new filename. If approved evidence changes, reconcile it with `revise` before advancing. Save updated notes and run `brief` again. A successful command cannot determine whether an editorial decision is sound.

```sh
python scripts/channelcraft.py note small-space lamp-test --token TOKEN --record "Creator requested a window-light comparison" --next-action "Get a matched before and after"
python scripts/channelcraft.py advance small-space lamp-test --token TOKEN --record "Creator chose the lamp question after reviewing the evidence"
python scripts/channelcraft.py revise small-space lamp-test --stage 01-research --token TOKEN --record "New footage changes our result"
```

These are separate examples. Use real decisions. To show a preview, place a local file in `reviews/` and add `--review reviews/cut-01.mp4` to `note`. Keep names simple. Supported extensions are MP4, WebM, PNG, JPG, JPEG and WebP. Advancing review requires an attached local video. The desk checks presence, extension and hashes. It cannot watch a video, validate consent or authorize release. Record all other final file versions, hashes and human decisions on the sheets. Recheck them manually before handoff.

## Optional media tests

```sh
python scripts/media_check.py "cut.mp4" --captions "cut.srt" --format long --decode
```

Use trusted local files. FFprobe inspects streams and FFmpeg optionally decodes the file. Exit 0 means requested technical checks completed, 1 means an error and 2 means missing evidence or incorrect usage. Read warnings. Always play the actual export and evaluate speech, framing, captions, credits and the ending. If the tools are unavailable, use a local player, note the coverage gap and check manually.

## Return later

> Open ChannelCraft in the kit folder. Resume small-space / lamp-test in my private workspace. Read the latest decision and the named stage only. Tell me what needs my attention before doing more.

A working record and board are local. No timers, network or external publication are part of these commands.
