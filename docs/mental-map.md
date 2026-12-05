# A note on the mental map

I think the hard part of coding with AI isn't writing the code. It's keeping a mental map of
it. Designing and debugging build that map, and writing code only reinforces it. This project
gave me a small, concrete case.

## What happened

Claude's first engine matched the spec and passed every test. I could follow it, but it didn't
sit right with me. So I debugged one test, step by step.

It went row by row. For each row, it walked the whole rule tree. My map is the other way round.
Rules run one at a time on a set of rows, and each rule hands the rows it picked to its
children. That's how my original pandas version worked.

The code wasn't wrong. It was foreign. And code I can't map is code I can't debug quickly.

## Why the tests didn't catch it

Tests check what the code does, not how. The spec said child rules only see their parent's
rows, and a row-by-row walk does that too. If I had only checked that the outputs were right, I
would have stopped there.

If I had to say what a mental map is, I'd have said "what the code does". Here the what was
right and the how was foreign. Nothing was broken, but the day something broke, I'd have been
debugging code that doesn't work the way I think. The how is what I use when something breaks,
so that's the part I can't hand over.

## What I changed

I wrote the shape into [CLAUDE.md](../CLAUDE.md), next to the other design decisions. Then each
cut brought the code closer to my map. The result objects went, then `explain()`, then the
plain Python rows. It's pandas only now, like my original. The
[engine](../src/rulecascade/engine.py) has the same shape as the rule file, so the YAML and the
debugger tell the same story.

The result is better than what I started from, not just closer to my habits. The code is much
simpler, with fewer concepts and fewer lines. It's less generic, since it does one thing on
DataFrames instead of plain rows with a pandas layer on top. And it's faster, mostly from habit,
staying in pandas instead of converting the table to Python rows.

## What I keep from it

- Debugging one well-chosen test is my quickest way to check AI code against my map.
- When the shape matters, it goes in the spec, not only the behaviour.
- A small engine fits in my head. A large system written by AI won't, and I think that's where
  the real challenge of AI coding is.
