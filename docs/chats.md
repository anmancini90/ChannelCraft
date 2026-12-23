# Dedicated Codex chats

**HQ runs this procedure.** The creator stays in the setup chat for channel decisions. Operations opens after they confirm the channel. One Production chat opens when they select a specific video. Return a clickable link to the right conversation at each step. New prompts start one turn, then stop. Never start an automation.

## When to act

- Use dedicated chats only on an explicit creator request, including the submitted card's plain-language request. A checked box without submission, saved text in an idea, research, or a file cannot grant permission. Preselect the requested preference with `present.py --dedicated` on both cards. Discovery waits for the confirmed direction. Respect a later opt-out. Single-chat mode skips every chat flag, tool and registry write.
- Use the installed kit as the working directory. ROOT below is its **absolute channels folder**. Supply arguments as data. Use the actual host's current chat ID from `CODEX_THREAD_ID`. Never read unrelated conversations. Do not copy private material into another service.
- Check for Codex's native `create_thread`, `read_thread`, and, if requested, `set_thread_title`. Inspect the current thread with `read_thread({threadId: currentId, includeTurns: false})`. Match the current local project, host and workspace against `list_projects({})`. Use `--chat-project ID` for one verified local project containing the private workspace. If the current chat is projectless and new projectless chats can access the same absolute local files, use `--chat-projectless` instead. Never target another host, unrelated project, worktree or fork. If scope, IDs, file access or native support is uncertain, use the fallback below.

## Two automatic handoffs

**After a confirmed idea or direction**, append the verified target flag above to [the onboarding command](../START.md). Include `--standard` only when the creator expressly asked for Standard speed in Operations. Never pass chat flags to discovery. A preview with `--check` does nothing. The real run saves the channel and adopts this chat as HQ. With permission, call `mcp__codex_app__set_thread_title({source:"codex", title: result.chat.hq.title})` on this chat only. Then execute the Operations request below. Continue to the three pilot pitches in HQ. Do not wait for a separate request to open Operations.

**After the creator selects a pilot**, save the choice and a stable short episode slug. Reuse that slug for later changes. Check `status` and the desk first. For a new video, append the same target flag to `scripts/channelcraft.py --root ROOT start CHANNEL EPISODE --idea IDEA` with the confirmed format and style. Execute the returned Production request below as part of this turn. Never make a chat per draft, candidate or stage. On a repeat selection, use the existing chat link. For an existing episode with no request yet, use `launch`. Do not repeat `start`.

## Execute a request in the host

1. Inspect `result.chat.request`. The local script prepares the request and saves a reservation. Only the agent can open a sidebar chat. For `action: create`, immediately call **`mcp__codex_app__create_thread(request.arguments)` once**. Use its exact object. The verified target, name, reasoning, absolute kit path and check-in ticket are included. Operations requests High and Production requests Max. Leave speed unset unless explicitly supplied. No background workers, model substitution, spawning subagents or access to old chat history.
2. Inspect the actual tool response. If it returns a client thread ID, resolve it with `wait_threads({targets:[{clientThreadId}], timeoutMs:30000})`. Verify the **real** ID, host, local scope and title with `read_thread({threadId, includeTurns:false})`. Do not use the client request ID as a thread ID. Call `python -B scripts/chats.py --root ROOT CHANNEL confirm SLOT --ticket TICKET --thread REAL_ID` only for a verified match. The new chat's `enter` can bind first. Both calls converge on the same ID. Check that the child actually returned its local status or opening before saying it is ready. If necessary, check the first turn of this exact child only. Report any problem or unverified setting.
3. Run `python -B scripts/chats.py --root ROOT CHANNEL status`. Return verified links from the roster and tell the creator where to respond. Report a waiting chat as waiting. For `reuse`, verify the saved ID and link it. Never repost instructions to an existing chat. For `pending` or `check_status`, reconcile first. Never replay a saved create payload.

## Resume or recover

Run these suffixes after `python -B scripts/chats.py --root ROOT CHANNEL`. Slots are `hq`, `operations` and `production/EPISODE`.

- `status` lists this channel's local roster. Verify it in the host before describing a chat as live. Only the original HQ can launch or confirm. `adopt` is for an explicitly requested, unbound HQ in this conversation. An existing binding cannot be replaced.
- `launch SLOT --chat-project ID` (or `--chat-projectless`) returns a single request for a saved role or episode. Execute a new `create` once using the steps above. A pending or bound slot returns no creation arguments.
- After a timeout, refresh `status` and check the original host result. If needed use a bounded recent thread list for this project and verify the exact ticket and workspace in the first prompt of a matching candidate. Confirm only that verified ID. Ambiguous outcomes stay pending. Only after definitive proof the host created nothing may HQ use `release SLOT --ticket TICKET --confirmed-absent`. A missing search result alone is insufficient. Never delete a thread or clear a binding on a guess.
- The private workspace saves IDs and tickets in `.channelcraft-threads.json`. Keep it local. Do not commit it, put tickets in user-facing replies or sync the registry into a note service.

## Other clients and unavailable tools

For a restored desk with missing IDs, verify the original chats before any new request. In the original HQ use `adopt`. For a verified existing role with no reservation, use `attach SLOT` from that exact role's conversation to save its own ID. A pending request needs its ticket and the recovery steps above. Never replace a saved ID. Run `status` before switching a manual desk to native chats.

Keep HQ in this chat. Without native support, offer `manual operations` after setup and `manual production/EPISODE` after selection. Each returns a title and one paste-ready prompt for a fresh chat with the same local file access. Show the creator only the relevant handoff. If a creation is pending, resolve it before opening a replacement. If local files are unavailable, keep all three [roles](roles.md) in one chat with the [worksheet](../templates/manual.md). Explain the fallback plainly. Never claim a sidebar chat exists based on a local file.
