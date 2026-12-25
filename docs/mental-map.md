# A note on the mental map

I think the hard part of coding with AI isn't writing the code. It's keeping a mental map of
it. In a team, that map is the knowledge built over years, the kind you lose when people leave.
This project is a miniature case.

## What happened

Claude's first engine matched the spec. It passed every test, and the example notebook ran on
realistic data. I could follow the code, but it didn't sit right with me. So I debugged one
test, step by step.

It went row by row. For each row, it walked the whole rule tree. My map is the other way round.
Rules run one at a time on a set of rows, and each rule hands the rows it picked to its
children. That's how my original pandas version worked.

The code wasn't wrong. It was foreign. Going row by row was a design decision, taken while
writing the code, and I wasn't the one writing it. And code I can't map is code I can't debug
quickly.

## Why the tests didn't catch it

Tests and examples check what the code does, not how. The spec said child rules only see their
parent's rows, and a row-by-row walk does that too. If I had only checked that the outputs were
right, I would have stopped there.

If I had to say what a mental map is, I'd have said "what the code does". Here the what was
right and the how was foreign. Nothing was broken, but the day something broke, I'd have been
debugging code that doesn't work the way I think. Keeping it would have been a trade-off, less
work now for slower debugging later.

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

The rewrite took me longer than my original, which I wrote in one go. Most of that time went
into the extras, and into steering the code back to my map, because I hadn't written the how
down at the start.

## What I keep from it

- AI is an amplifier. I've seen it many times. With my map written down, it speeds me up.
  Without it, it amplifies its own choices, and I spend the time steering back.
- I delegate to AI the way I mentored juniors. I give the what in detail, let them choose the
  how, and keep track of the steps that matter. Here the engine's how mattered to me, but I
  hadn't put it in my instructions, so Claude chose its own.
- Debugging one well-chosen test is my quickest way to check AI code against my map.
- Should I have cared about the how at all? Here I think so, but it's an open question. Next
  time, I'd write the shape into the spec when it matters. The hard part is knowing beforehand
  when it does.
- Later view (December 2026): I now think changing the engine was probably the wrong choice,
  because the project is really small.
