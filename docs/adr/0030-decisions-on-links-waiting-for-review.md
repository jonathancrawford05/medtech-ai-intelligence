# 0030 — A person's decision settles a safety link, and always wins

**Status:** Accepted; Decisions 2 and 4 amended by [0031](0031-curated-outcome-evidence.md) · **Date:** 2026-12-31
**Relates to:** amends [ADR 0028](0028-recalls-and-adverse-events.md) Decisions 2 and 3; [ADR 0029](0029-a-product-code-alone-is-not-agreement.md); [ADR 0007](0007-two-stage-mortality-flag.md) (the same pattern, a curated file) · [finding 0035](../../findings/0035-recording-link-decisions.md)

## Context

The link rule sends what it cannot settle to `needs_review`. There was no way to record the answer,
so a genuine recall (`K170250`) stayed uncounted and another maker's reports (`K183268`) stayed in
the queue.

## Decision 1 — a curated file

- Decisions live in `config/safety_link_decisions.yaml`. Silver is rebuilt from bronze each week, so a
  decision written into a table would be lost.
- An entry names the device, one or more records (recall numbers or event report keys), `accept` or
  `reject`, the date, a reason and a source. An entry missing any of these stops the build.
- **Entries are the maintainer's decisions.** An agent may draft a reason and find a source. It adds
  an entry only when the maintainer has said accept or reject for that link.

## Decision 2 — a decision always wins

- It overrides the rule in both directions, including a rule or alias changed later. It can accept a
  `pma_base` link, which the rule never does, and reject one the rule accepts.
- The row keeps `link_method` and `link_agrees_on` as found, and gains `link_decided_on` and
  `link_decision_reason`. Both are empty when the rule decided.
- It covers the records it names, never a whole device. A new recall is a new question.

## Decision 3 — rejected is kept, and is not "none found"

- `link_status` gains `rejected`. Only a person's decision sets it.
- Rejected links are counted apart, in `recalls_rejected` and `events_rejected`.
- A device whose only links are rejected reads `rejected_only`, because the search did find records.

## Decision 4 — mistakes are visible

- The same link decided twice stops the build, and so does a missing file. Read as empty, a missing
  file would quietly undo every decision.
- For the same reason the `decisions` key is required, and an unknown or repeated key stops the build.
  A file with no decisions holds `decisions: []`.
- A decision matching no link is listed by `build-safety` as a warning. It does not stop the build,
  because openFDA can withdraw a record.

## Consequences

- `registry review-safety` lists what is waiting. It writes nothing.
- Changing a decision means editing the file. Git keeps the history.
- The existing silver tables gain the four columns at the next `build-safety`.

## Alternatives considered

- **A decision table in the lakehouse.** Rejected: it would need its own entry tool and backup, and
  gives no review. The file goes through a pull request.
- **An interactive command that writes the file.** Not built: it would lose the comments, and the
  queue is short apart from one device.
- **One decision for a whole device.** Rejected: 115 links wait on `P980016/S939`, but accepting or
  rejecting them together would also settle recalls that have not happened yet.
