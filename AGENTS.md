# Working in ChannelCraft

Read [SKILL.md](SKILL.md) for channel work. Follow [CONTEXT.md](CONTEXT.md) to retrieve only the relevant stage. A channel workflow never starts merely by opening this repository.

For development, keep changes in the kit. Use only synthetic data in examples and disposable temporary workspaces in tests. Never add actual channel work, account or machine identifiers, credentials, personal notes, analytics or media. Run `python -B -m unittest discover -s tests` before handoff. Run the optional media checks when available. Keep the browser starter self-contained.
