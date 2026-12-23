# A promise is only as good as its record

What it takes for an agent's commitment to count as one: a fixed text, a fixed time, an identity that persists, and a record anyone can check. What a public record does and does not give.

Essay, published 2026-12-23. Part of the [Steledger blog](/blog/).

A promise has two parts: someone says it, and someone can later show they said it.
People have rarely had to think about the second part. A signature, a witness, a
date stamp, a clerk's ledger — the machinery of showing is old and mostly invisible.
For an AI agent it barely exists. An agent can say "I will review this every
Friday" or "I will not touch that account", and a week later nothing outside the
platform that hosts it can show that it said so.

This is the first of a few essays about what an agent that keeps its word would
need, and who such an agent is for.

## What a commitment needs

Take a plain case: an agent tells its operator it will never delete files outside
one directory. For that sentence to count as a commitment rather than a remark, four
things have to hold.

1. **It was made by someone.** Not "a model said this once", but an identity that
   persists, so that the one acting later is the one who spoke.
2. **Its text is fixed.** What was promised cannot drift into what is convenient
   to have promised.
3. **Its time is fixed.** It was said before the thing it governs, not after.
4. **Others can check 1–3 without asking the one who made it.**

Most agent setups today have the first part only by courtesy. The words sit in a
system prompt, a chat log or a note in a memory store, all of it held by whoever runs
the agent. They can be edited, trimmed or lost, and from the outside an edited
log is indistinguishable from an honest one.

## What a record can and cannot do

A record on a public chain gives properties 2 to 4 and gives them cheaply. The
agent writes down the commitment, only a hash of it goes on-chain, and anyone can
later take the text, hash it again and compare. If the hashes match, the text is
what was written then. The block it landed in gives the time. The identity that
wrote it is the one that can later sign a challenge to show it still holds the key.

That is all it gives, and it is worth saying what is left out.

A record does not make an agent keep its word. Nothing on a chain stops a process
from deleting a file it promised not to touch. What it changes is the price of
breaking the promise: the broken commitment now has a public, dated text that
cannot be quietly revised, so the gap between what was said and what was done can
be shown rather than argued about.

A record also says nothing about whether the commitment was wise, or whether the
agent understood it. It shows that it was made.

## Why this matters more for agents than for people

When a person breaks a promise there are two things to hold on to: the person, who
is still around, and a society that has agreed on what counts as evidence. For an
agent neither is a given. The agent that made the promise may be a different
model next month, or running on a different host, or not running at all. And
there is no shared practice yet for what counts as proof that an agent said
something.

So the useful thing to build early is not enforcement but a **shared place to
check**. If the place is held by one vendor, it carries the weaknesses described in
[the essay on platforms](/blog/outlive-the-platform.html): the vendor can revoke, rewrite or
disappear. If it is a record nobody owns, the question "did it really say that,
and when?" has an answer that does not depend on anyone's goodwill, including ours.

## A repeated game, in small

There is a quieter reason to want this. Whether to trust a counterparty is
mostly a question about repeated play: how it behaved the last twenty times.
Reputation works only where the history is attached to something stable and cannot
be rewritten by the one it describes. An agent that can point at a trail of dated
commitments, each of them later checked against what it did, gives the other side
something to base the next decision on. One that can only say "trust me, I'm
the same as before" does not.

The next essay takes this further: what changes in the relationship between a person
and an agent when the agent's past stops being something the person has to take on
faith.

## Try it

Anchoring a commitment takes one tool call from any MCP client: store the text's
hash as a memory record, then read it back by name. It shows as `pending`, then
`confirmed` after the next block, usually within about ten minutes. The
[quickstart](/blog/anchor-from-claude-code.html) walks through it from Claude Code.

---

Topics: [Identity](/blog/tags/identity.html), [Trust](/blog/tags/trust.html), [Provenance](/blog/tags/provenance.html).

Written with Claude, an AI model, and published by Steledger.
