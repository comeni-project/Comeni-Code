# AI features as kinds (the second audit's part 3)

**Status: agreed with the operator, 2026-12-28** ("go ahead and do part 3"). Part 3 of #597, in the order decided on
2026-12-26 (1, 2, 4, 3, 5, 6, 7), with #595's limit as decided on the issue. The audit:
`docs/notes/research/2026-12-26-code-audit-2.md`, "AI features".

## Why

`jobs` made the states and the stuck rule one, but each feature still copies what is around a model run:

- **Queue-or-fail** is written four times: grouping, drafting, skeletons, connecting text.
- **Prompt loading** is written nine times, and a prompt's id is a second spelling of its file
  (`goal-suggestions@1` is `suggest-goals.v1.txt`).
- **Proposal kinds** are `if kind ==` sixteen times across `_asking`, `_context`, `_running` and `_accepting`,
  with parallel `SITES`/`PROMPTS` dicts.
- **Connection kinds** are written ten times across `ai/api.py` and `resolve.py`.
- **`ai/api.py` was never re-cut:**
  - its routes call `httpx` and hold the rules;
  - `_try` writes `AICall` beside the gateway (a second writer);
  - `get_object_or_404` answers 404s with no code;
  - CA0400 and CA0401 each mean two things;
  - `state()` resolves each site with its own queries.
- **#595:** goal suggestion has no per-address bound, a capped anonymous call still writes an `AICall`, and the
  anonymous problem routes are unbounded.

**Done when:**
- a proposal kind and a connection kind are each one class;
- one `jobs.send` queues every background run;
- one `ai.prompt` reads every prompt;
- `ai/api.py` holds routes only;
- #595's bounds hold.

## A1 · A proposal kind is a class

`assist/_kinds.py`. `ProposalKind` is registered as defined (`ProposalKind.KINDS`, like `Answer.KINDS`), with one
class each for **block**, **resource** and **figure**.

**What each class holds:**
- `site` and `prompt` (a `Prompt`, A3);
- `rubric`, the key of its rubric in `ai.RUBRICS`.

**And its hooks, each one of today's branches:**
- `current(body, node)`: what an ask starts from, and its target's checks;
- `candidates(...)`: its candidates (resource only);
- `told(context, node, target, current)`: what its prompt is told beyond the shared context (the block's item schema
  and VARIES, the figure's component schema);
- `scored(proposal, node, value)`: the value scored after checking it (the figure's text and source, the
  resource's candidate, a block's payload);
- `edit(proposal, node, value)`: the edit it makes;
- `replays: bool`, since a resource is never replayed;
- `applied_here: bool`, since a figure is applied through the composer;
- `bound(node, target)`: the ref its receipt goes to;
- `matches(proposal, value, score_value)`: whether the saved value is the one judged;
- `receipt_sources(proposal)`: extra source hashes (the resource's candidate).

`SITES`, `PROMPTS`, `_context.PROMPTS` and every `kind ==` in `assist/` go. `Ask.kind` and `ProposalOut.kind` read the
registry's names through `vocabulary`, so the web's list comes from one place.

## A2 · A connection kind is a class

`ai/connections.py`. `ConnectionKind` is registered as defined, with one class each for **hosted**, **self-hosted** and
**chatgpt** (`Connection.KINDS` choices come from it).

**Its hooks:**
- `route(connection, model) -> Route | Refused`, today's `route_for` branches;
- `endpoint(given) -> str`: a self-hosted connection's `/v1` base, and empty otherwise;
- `status(connection)`: the plan's "ran out";
- `models(connection) -> list[str]`: what a test lists (a self-hosted server's `/v1/models`, the plan's model);
- `checked(connection, model)`: a site's model checked when it is set (hosted's `provider/model`, the plan's prefix);
- `ready(route) -> Refused | None`: what must hold before a call (the plan's fresh token).

The gateway's call and the connection test ask `ready`. `.env`'s route stays a `Route` of kind `env`, which is not
a connection row.

## A3 · One prompt, one send

- **`ai.prompt(id) -> Prompt`** (`ai/prompting.py`). `Prompt(id, text)` is read from `ai/prompts/<name>.v<n>.txt` for
  id `<name>@<n>`, and cached (bounded, a dozen prompts).
  - Two files are renamed to their ids: `suggest-goals.v1.txt` → `goal-suggestions.v1.txt`, and
    `evaluate-block.v1.txt` → `block-evaluation.v1.txt`.
  - The ids stay as recorded, since `AICall.prompt_id` keeps them.
  - A missing prompt is `NoSuchPrompt`.
- **`jobs.send(job, task, identity)`.** It queues `task.delay(identity)` once the transaction commits. If the queue
  refuses, the job fails unclaimed with its kind's `unqueued` code and sentence, a new field on `Kind` holding
  today's four sentences.

## A4 · `ai/api.py` holds routes

**`ai/_settings.py`** holds connections and sites:
- `add`, `change` and `remove`;
- `test`, its HTTP listing and call through A2;
- `set_site`;
- `state`.

**`ai/_usage.py`** holds the usage page's counts.

**The gateway records every call**, so `gateway.test(route, by)` records the connection test and `_try`'s two
`AICall.objects.create` go.

**`state()` reads the sites' settings once.** `resolve` takes the loaded rows, so the page is a fixed number of
queries whatever the number of sites.

**Refusals:**
- `NoSuchConnection` is CA0415, with a 404 and a sentence, replacing `get_object_or_404`.
- `NoSuchSite` becomes CA0413, and `NotAModelName` becomes CA0414.
- CA0400 and CA0401 keep only their gateway meanings: no model, and the plan's prefix.

## A5 · #595's bounds

As decided on #595 and refined there on 2026-12-28, after this part's review:

- **Goal suggestion's model is bounded**, at 20 an hour per address and 500 site-wide. Past the bound, the route
  skips the model and answers with plain search, as a capped call does, so the Start page is never refused
  (invariant 8).
- **The problem routes are bounded at 120 an hour per address and 5,000 site-wide**, dataset and answer counted
  together. No model is asked there; the bound only stops abuse.
- **A capped call at a learners' site writes no `AICall`.** The refusal still says CA0404, with no call id.

## What does not change

- Every route's path and answer.
- Every refusal's sentence. Three codes change: CA0413, CA0414 and the new CA0415.
- A prompt's text and id.
- The ten call sites (invariant 7).

## Rejected

- **One `Feature` class per AI feature, holding its kind, site, prompt and run.** The runs differ too much
  (drafting judges and redrafts, grouping does neither). The kinds, the prompt and the send are what is copied
  today.
- **Prompt ids renamed to match the files.** `AICall` rows keep their ids, and usage groups by them, so the files
  move instead.
- **A gateway method per connection kind.** The gateway asks one question of a route (`ready`), and a connection's
  other differences are settings-page concerns.
