# RingTrace decision walk-throughs

These write-ups use a real shared-memory run against the seeded stream. 
Each one starts from the Decider action and works backwards through the 
agent signals and the Meko retrievals that justified it.

- Signals datapack (local UI): http://127.0.0.1:7777/datapacks/a90ead19-352c-4b2d-bf2d-da7e8c817994
- Patterns datapack (local UI): http://127.0.0.1:7777/datapacks/a15616d4-e620-490f-b250-7bf95b3dd4c7

1. [First time the pattern is seen — memory connects two steps](01-first_pattern.md) — event `evt-0127`
2. [The same pattern comes back — confirmed memory fires earlier](02-reused_pattern.md) — event `evt-1051`
3. [A second family, explained from shared signals](03-other_family.md) — event `evt-0327`
