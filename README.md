# ChannelCraft

**Bring a YouTube idea. Leave with a plan for what to film, what to test and what needs your decision.**

ChannelCraft is a production kit for you and your AI assistant. Use it for a one-person tutorial, a documentary, a screen recording or a mix of all three. Make Shorts or longer videos. Each channel gets its own audience, style and decisions.

[Start in one note](templates/manual.md) · [Choose tools](setup/tools.md) · [See a worked example](examples/pilot.md) · [Agent instructions](SKILL.md)

![A sample ChannelCraft board showing a private comparison between two lighting setups, the decision and the episode notes](docs/board.png)

*The private review board puts the latest cut beside one question. This example uses fictional data and a test clip.*

## Try it with one sentence

Open this folder with a file-capable assistant, or give it access to this private repository. Paste this and add your idea.

> I have a YouTube channel idea. Read ChannelCraft’s SKILL.md. Help me pick a pilot, ask only what matters, and recommend tools with a no-purchase alternative for each. Start with one private note. Keep my existing channels untouched. Ask before installing, connecting or spending anything. My idea is …

Have only a chat window? Copy [this one-page worksheet](templates/manual.md) into your chat instead. Keep the filled version for next time. No always-on computer is needed.

## Prefer a visual start?

Download the folder with **Code → Download ZIP**, unzip it and open **[setup/start.html](setup/start.html)** in a browser. GitHub displays the source of the HTML file. Opening the downloaded file runs the planner locally. Enter your idea and choose **Copy agent brief** or **Save as a note**. It sends nothing online.

![The offline planner turns a desk-lamp video idea into a first decision, a shooting recommendation and an agent brief](docs/planner.png)

## Pick the setup that earns its keep

| Start with | What you get | What you need |
| --- | --- | --- |
| **One note** | A reusable brief and a decision history | A chat or an existing notes app |
| **Local board** | Clickable review previews, Markdown index, per-channel folders and checks for stale work | [Python 3.10+](https://www.python.org/downloads/) and a browser. Run [the desk](docs/desk.md) when you need it. |
| **Shared review** | A recipe for a shared ticket and linked knowledge base | [An optional board or notes service](docs/integrations.md) of your choosing. Connect it manually. |

No subscription to a research tool, game engine, self-hosted server or specific AI provider is required. An assistant, optional services and your chosen production tools can have their own costs.

## What should I use to animate it?

For a layered illustration, prepare the subject and background in **PhotoCraft**, animate the reveal in **EffectCraft**, then time the edit to the voice and sound in **FilmCraft**. For a simple interview, skip straight to editing. The [shot-by-shot tool guide](setup/tools.md#animation-and-editing) includes official links, code-based options and a no-install alternative for every step. The apps are optional and separate from this kit.

## One episode, seven decisions

| Stage | What you decide |
| --- | --- |
| [01 · Research](stages/01-research/CONTEXT.md) | Is the question interesting and supported? Try the [free comparison method](docs/research.md). |
| [02 · Package](stages/02-package/CONTEXT.md) | Which title and picture, or first frame and opening words, earn attention honestly? |
| [03 · Script](stages/03-script/CONTEXT.md) | Where does the first proof appear? What changes by the end? |
| [04 · Production](stages/04-production/CONTEXT.md) | Does the sample work? How should it sound? Try the [five-way listening test](docs/listening.md). |
| [05 · Review](stages/05-review/CONTEXT.md) | Have you seen and heard this exact version? What needs fixing? |
| [06 · Handoff](stages/06-handoff/CONTEXT.md) | Which files and words should the human publisher receive? |
| [07 · Learn](stages/07-learn/CONTEXT.md) | What actually happened? What is worth changing once? |

**Your work stays separate.** Keep your private work folder outside this repository. Update the kit without replacing channel profiles or media. Keep one episode conversation if you like. A new assistant can resume from the same notes without your old conversation.

## Agent setup

1. Read [SKILL.md](SKILL.md) in this folder. For agents that use project instructions, [AGENTS.md](AGENTS.md) and [CLAUDE.md](CLAUDE.md) point to it. Keep the full folder together. A fresh chat needs access to these files or a copy of the worksheet.
2. Follow [the short interview](setup/questionnaire.md). Give the simplest working choice first. Offer a fallback if the creator declines a tool. With permission, use [the private desk](docs/desk.md) to create a new channel and one episode. Otherwise stay with the note.
3. Return the brief, first decision and resume instructions. A new request never grants publishing authority.

**Phase 1 · Private starter.** Includes working local tools, seven stage guides and blank episode sheets. The kit guides an agent through production. It does not automatically edit footage, provision accounts, install dependencies, synchronize Plane or Obsidian, run in the background or publish. It contains no channel history, paid access or media library. See [the extraction boundary and next tests](docs/scope.md).
