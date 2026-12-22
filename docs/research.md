# A practical alternative to a paid outlier search

Choosing a channel direction? Start with [Phase 0 discovery](discovery.md). For a pilot or episode, use this comparison directly alongside [01 Research](../stages/01-research/CONTEXT.md). The method works by hand.

Find two or three creators serving a similar viewer. Choose an example that appears strong and one ordinary example. Check the full argument, visuals, audio and ending where available. Use each creator as their own baseline.

**Without software.** Write down the views of at least five other uploads by the same creator in the same format at comparable ages. Sort the values. Divide the candidate's views by the middle value (average the middle two for an even count). Leave out the candidate, missing values, duplicates and other formats. An unknown or zero baseline gives no usable ratio.

**With Python.** Run `python scripts/compare.py examples/observations.csv desk-test` from the kit. The synthetic example gives 8,400 ÷ 1,200 = **7×**. One unrelated channel and one Short are excluded. Copy [the example headers](../examples/observations.csv) to a private CSV and replace all rows. Use unique video keys and exact ISO timestamps including time zones, one real observation per video. No login, scraping, tokens or data transfer.

- Default matching uses actual observations within 24–48, 60–84, 168–192 or 672–696 hours of publication. Use the nearest 30 peers at most from the previous 90 days of observations. Never extrapolate a 24-hour count from today's total.
- `--exploratory` uses up to 20 peers aged between half and twice the candidate age for a first look after 48 hours. It is a weaker comparison. With only approximate ages, describe the listing qualitatively.
- A 5× flag is a suggestion to look closer. A tiny denominator, different event, distribution source, changed title or celebrity appearance can distort a multiple. These calculations are independent of any vendor's proprietary score.

Keep the video links, observation times, format, matching rule, eligible peer counts and median with the result. Pick an upload near that median as a typical example. Also look for the same promise falling flat or a different opening doing equally well. Log those findings separately from supporting examples. If a listing hides counts or you lack comparable observations, leave the multiple unknown. A search position, subscriber count or vendor badge cannot supply the denominator.

Try to find three to five useful scripts and a counterexample for a serious test. Mark the first question, first proof, escalation, payoff and exact observed limits. Write one new hypothesis that could fail. Investigate underlying facts separately. A title alone cannot tell you what the speaker said.
