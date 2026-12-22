# Working in ChannelCraft

For a requested install or first run use [START.md](START.md). Read [SKILL.md](SKILL.md) for channel work. Follow [CONTEXT.md](CONTEXT.md) to retrieve only the relevant stage. A channel workflow never starts merely by opening this repository.

For development, keep changes in the kit. Use only synthetic data in examples and disposable temporary workspaces in tests. Never add actual channel work, account or machine identifiers, credentials, personal notes, analytics or media. Run `python -B -m unittest discover -s tests` before handoff. Run the optional media checks when available. Keep the browser starter self-contained.

Edit `setup/onboarding.html` as the source of the guided flow, then regenerate its browser copy with `python -B scripts/present.py --build-browser`. The data-driven comparison lives in `setup/shortlist.html`. Keep the installed file allowlist in `scripts/install.py` current. In a source checkout, `node tests/guided.cjs` and `node tests/shortlist.cjs` run locally with an existing Playwright and Chrome. They simulate confirmations and never send a chat message.
