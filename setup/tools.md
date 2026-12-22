# Choosing tools without buying a stack

Start with what the person already has. Offer the **simplest path** first to a beginner. Offer the upgrade only if it solves the named problem. Ask before installing, opening an account, uploading work or using credits. Service availability, pricing and permissions can change. Confirm the current terms first.

| Need | Simplest path with no new purchase | When to recommend something else |
| --- | --- | --- |
| Agent and setup | Use the existing assistant and [one note](../templates/manual.md). The optional [browser planner](start.html) works as a local file. | Use a file-capable agent such as Codex or Claude Code for repeated local work. Check the user's access and plan. |
| Choose a channel | Use public YouTube Search and viewer questions for [Phase 0 discovery](../docs/discovery.md). Offline, compare three testable hypotheses. | See [optional research sources](#optional-research-sources) when a specific question remains open. |
| Find an episode | Compare ordinary uploads and promising examples with [the median test](../docs/research.md) by hand. | Inspect the actual opening, proof and payoff before borrowing a technique. |
| Verify a story | Original documents, first-hand recordings and a second check. Track what evidence cannot show. | Specialized archives or expert review for hard-to-verify claims. Check terms before reuse. |
| Plan work | A note or [the included local board](../docs/desk.md). Open it only when working. | [Plane Cloud](https://plane.so/pricing) for shared tickets without a self-hosted server. Check plan limits and access. Self-host only when someone wants to maintain it. |
| Remember decisions | Plain Markdown or the creator's existing notes app. Keep one file per episode. | [Obsidian](https://obsidian.md/download) for backlinks, search and a visual canvas. Local use only needs the app while working. Cross-device sync is a separate choice. |
| Compare thumbnails | Put two pictures beside the same videos at phone size. Try light and dark surroundings. | [FeedLab](https://antmancini.com/lab/feed-lab) for a fuller comparison when sharing the assets is appropriate. Never infer CTR from a mock feed. |
| Make covers and art | Crop a real frame in the built-in photo editor. | [PhotoCraft](https://www.getartcraft.com/apps/photocraft) for layered covers. For original illustrations, offer [OpenAI image generation](https://openai.com/index/introducing-chatgpt-images-2-0/) if the creator has access and approves usage. Clear image and font rights. |
| Write and time | Speak the lines aloud with a stopwatch. Keep a prompt card per beat. | A teleprompter or script editor if the presenter needs it. Preserve the actual performance. |
| Record a person | Phone, window light, stable support, quiet room and a test clip. | For interviews, use separate tracks when possible. Confirm consent and check all names and quoted statements. |
| Record the screen | Built-in screen recorder, demo account, notifications off. | [OBS Studio](https://obsproject.com/) for multiple inputs, picture-in-picture or live capture. |
| Narrate | Record the creator's own voice with the phone and listen back on a small speaker. | Offer [Google AI Studio](https://aistudio.google.com/) for permitted narration. Check voice consent, [speech options](https://ai.google.dev/gemini-api/docs/speech-generation), usage cost and disclosure first. Audition a line before committing to the whole piece. |
| Motion and editing | Existing phone editor, direct cuts, practical demonstrations and readable diagrams. | Start with [EffectCraft and FilmCraft](#animation-and-editing). Use the shot guide below to decide whether one, both or neither is needed. |
| Sound design | Record room tone and material sounds. Use intentional quiet. | [YouTube Audio Library](https://support.google.com/youtube/answer/3376882?hl=en) or [Mixkit](https://mixkit.co/free-sound-effects/) for missing cues. Check each track's license and credits. [Audacity](https://www.audacityteam.org/) for cleanup. |
| Captions and QA | Review a text transcript against playback and check the phone crop, then listen without looking. | [FFmpeg and ffprobe](https://ffmpeg.org/download.html) for [technical checks](../docs/desk.md). These cannot approve a story or mix. |
| Private review | Watch the local file together or transfer it directly between devices the owner controls. | A restricted folder on an existing drive service only with explicit permission. Check membership and playback. Keep public links off. |
| Metadata and handoff | Use the viewer's own terms, draft the description and credits, and let the owner publish manually in [YouTube Studio](https://studio.youtube.com/). | Use existing search reports if accessible. Avoid a paid keyword dependency or misleading labels. |
| Results and reminders | Screenshots or manual counts from Studio at comparable ages. Use the existing calendar or check when returning. | A spreadsheet as the catalog grows. An authorized hosted service is a separate project for unattended work. |

**If they decline everything**, paste the filled worksheet into chat. No Python, hosted account, paid service or new plugin is required to plan a pilot. Recording, editing and distribution still need the creator's own tools and participation. ChannelCraft includes no paid access or bundled third-party applications.

## Optional research sources

Public search is enough to start. Use a few links from the creator’s feed only if they supply and authorize them. Never browse their watch history or personalized feed. Use YouTube Studio Trends only through an already authorized view for this channel or a summary the creator elects to share. Treat personalized results as leads.

If available, Eden outliers or vidIQ Outliers, trending videos and keywords can suggest comparisons. Ask separately for the service, scope, query limit and any credit limit before use. Check actual access and limits first. Keep Phase 0 free of paid calls, credit use, sign-ins and new connections. Skip any source that requires them. Keep private inputs out of searches and verify leads against public videos. Tool scores alone cannot establish repeat performance.

## Animation and editing

Ask what needs to change on screen. Recommend only the tools needed to make that moment clear. Show the creator the simplest usable version alongside the recommendation. If they already have an editor that does the job, keep it.

| What the viewer should see | Recommended tool and what to save | No new installation |
| --- | --- | --- |
| The subject stays sharp as the background moves. A cover needs cleaner edges. | [PhotoCraft](https://www.getartcraft.com/apps/photocraft) for masks, foreground cutouts, background repairs and type. Save the `.pcraft` project and transparent layers. Inspect edges on dark and light backgrounds. | Use a real close-up and wide frame. Cut between them or use a crop. This gives up independent depth. |
| A route reaches its destination, a gauge changes or the eye follows a moving detail. | [EffectCraft](https://www.getartcraft.com/apps/effectcraft) for compositing, keyframes, tracked emphasis and prop-driven transitions. Keep the `.ecproj` and rendered layer. Check motion, transparency and the exact contact frame in the edit. | Record the action or cut between a clear starting frame and a completed state. |
| The picture changes on a particular word. A small sound lands on contact. Dialogue, effects and music need separate adjustments. | [FilmCraft](https://www.getartcraft.com/apps/filmcraft) for the editable sequence. Save the `.fcproj`, linked media and separate stems. Reopen, check sync, and mute duplicated embedded audio. | Trim and join takes in the existing editor. Keep a clean voice recording if the editor cannot separate tracks. [Shotcut](https://www.shotcut.org/) is another optional desktop editor. |

**Example · An animated explanation.** The viewer needs to see why the train missed its stop. Separate the pointer and dial in PhotoCraft. Keyframe the needle passing the limit in EffectCraft. In FilmCraft align the click to that frame and leave the explanation audible. Without downloads, film the pointer, cut to its final position and keep the real click.

**Example · A host or screen tutorial.** Record the actual person or screen. Start in FilmCraft or the creator's editor. Add EffectCraft only if the action is hard to follow. A clean full-screen demonstration can finish without an overlay.

### Agent setup

1. Check what is already available with [doctor](../docs/desk.md) or ask about the current editor. Confirm whether the creator wants a desktop app or their agent needs the command-line tool. A desktop app alone does not guarantee command access.
2. Offer the relevant official link above. For several apps, offer the [ArtCraft Launcher](https://www.getartcraft.com/) as an option. Check current OS support and request permission before installing anything. The kit bundles no editor.
3. For an approved local workflow, check the installed tool's help before using `photocraft-cli`, `effectcraft-cli` or `filmcraft-cli`. Test a small disposable asset, reopen the editable source and check the render. Record only verified tools and project locations in the private episode sheet. If a check fails, offer the simple version and say what changes.

### When animation needs code

Keep this section for the agent unless the creator asks. These are techniques used in earlier edits, separate from the starter kit. Reuse a working renderer when possible. Test one difficult movement before proposing a full build. Check licenses and get permission for any new dependencies.

| Need | Technical option | Simpler route |
| --- | --- | --- |
| Several characters move independently, limbs pivot naturally, or the ending must meet the first frame | [Node.js](https://nodejs.org/en/) with browser [Canvas](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API), or Python with [Skia](https://pypi.org/project/skia-python/). Pillow and NumPy can help make storyboard proofs. | Cut between two expressive poses. Check feet and hand contact before adding camera motion. |
| Moving light, fog, focus, or subtle depth in a painting | WebGL in Chromium or [ModernGL](https://moderngl.readthedocs.io/en/latest/) with GLSL for custom motion. Keep masks, shaders and render settings. | Use two prepared views or a single purposeful camera move. Consider [Blender](https://www.blender.org/) separately when actual 3D geometry is needed. |
| Repeatable animated diagrams or captions across many timings | React and [Remotion](https://www.remotion.dev/) for frame-based compositions. Check the licensing terms for the team. | Use the existing editor's titles and cues. |
| Original score, precisely timed foley and dialogue levels | Mixkit for cleared cues. For custom local work use NumPy, SciPy, SoundFile and pyloudnorm to build and measure stems. Run the [listening comparison](../docs/listening.md). | Record natural sounds and room tone. Keep speech clear and leave music out when it distracts. |
| Caption timing, encoding and a full technical check | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) for a first timing pass, [PyAV](https://pyav.org/docs/stable/) or FFmpeg for encoding and [FFprobe plus FFmpeg](../docs/desk.md#optional-media-tests) for checks. Model downloads may be required. | Time captions by hand and watch the whole export. Always verify names, sync, readability and the final frame. |
