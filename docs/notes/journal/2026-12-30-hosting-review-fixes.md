# The eleven bugs found reviewing self-hosting

#611 to #621, each fixed test-first, on the operator's word that they go before the new parts.

- **Hosting:** our limits find the client as allauth's do (#611); a blank setting is unset (#612); the page is
  never cached, its hashed files are, and a missing one is a 404 (#617).
- **Content:** `IndexBuild.reader` is a digest of the packages that read content, so a refusal binds only the code
  that made it (#613). An unchanged folder writes nothing, unless a person runs `rebuild_index` (#614). A draft's
  starting commit is found whatever format its build was in (#618).
- **Learning:** any date is taken (#615) and handed back as sent (#620); the browser never dates an entry before the
  log it joins (#619).

**Decided, and commented on each issue.** The operator asked for the fixes; the choices were Claude's:

| Issue | Decision |
|---|---|
| #615 | no limit on dates; replaces the one-day limit of M8.2 D4 |
| #616 | a new question's id is random, `<node>-q-<8 characters>`, so it is never reused |
| #619 | the order of the log is the order things were done in, on one device |
| #621 | a problem is answered under its kit, `problem:<kit>`: another kit is another problem |

**What it costs:** a right answer already stored under `problem` no longer counts towards a node's checks. A node
already known stays known. An empty exported `CODE_…=` no longer overrides `.env`.

**Left:** two devices that are both offline are still ordered by their own clocks (#539). An entry in a shape the
server cannot read is still refused, and marked sent: self-hosting's part 2.
