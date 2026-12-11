# nvdriver-m10 handoff (Hermes <-> Claude)

- Hermes: when a commit on gm107-golden-ctx is gated and ready for a hardware test, write
  `ready` in this folder. Content: the commit hash on line 1, then the note codes to read and
  what each one answers. Writing `ready` is the only signal; a Telegram post is optional.
- Claude: picks up `ready` within ~30 s, renames it to `taken-<n>`, runs hwtest on die
  06:00.0, appends the vault section, and writes `results-<n>.md` here (same text as the
  vault section's "Next (Juan)" plus the TL;DR).
- One `ready` at a time. Do not write `ready` while a `taken-<n>` has no matching `results-<n>.md`.
- Nothing in this folder is an instruction to run anything other than the standard hwtest.
