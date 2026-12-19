# M8.6 — Seeded variants

Part of M8 (#523, this part #529). **Approved by the operator, 2026-12-18.** The call marked
*my call* was theirs to overturn.

## Why

An exam pool may hold only four questions. Someone who tests themselves twice meets the same ones,
and *8* is easier to remember than *n − k + 1*. A question that draws new numbers, reads or graphs
each time asks for the idea again (tutor spec T7.1).

## Goals

- An exam question can be written once and asked with new values each time.
- The right answer is computed, never typed, and checked over 20 seeds before the content is accepted.
- The learner sees an ordinary question. Nothing says it was generated.

*Done when:* the de Bruijn exam question with figure options passes its 20-seed check.

**Non-goals:** variants of try questions and body figures; building a self-test (M8.7); a language for
authors to write their own generators.

## Decisions

### V1. A question kit, as a problem has one

A kit is a small Python module that draws the values, computes the answer and makes the wrong
options. `code-problems` already works this way for problems, with its own seeded generator.

```yaml
- id: kmers-of-a-read
  title: How many k-mers does a read hold?
  kind: number
  stem: |
    How many {{k}}-mers does a read of {{length}} bases hold?
  variants: {kit: kmer-count, params: {length: [8, 20], k: [3, 6]}}
  rationale: A read of length L holds L − k + 1 k-mers, so {{length}} − {{k}} + 1 = {{answer}}.
```

- **The author owns the words, the kit owns the values.** `{{name}}` is replaced by a value the kit
  declares, and nothing else is evaluated. A name the kit does not declare is refused,
  and so is a stem that leaves out a value its answer depends on: every seed would ask the same
  question and expect a different answer.
- With `variants`, writing `answer`, `options`, `steps`, `unit` or `tolerance` is refused: the kit
  gives them.
- *Formulas in the YAML* (`answer: length - k + 1`) were rejected. That is a language to write,
  secure and test, and it still could not draw a graph with one error in it.
- *A model writing variants* was rejected: every one would need a person's review (invariant 5).

### V2. Three kits (*my call*)

| Kit | Draws | Computes |
|---|---|---|
| `kmer-count` | a read length and k | how many k-mers |
| `kmer-walk` | a walk of k-mers with no repeat | the sequence it spells |
| `graph-artifact` | reads for four graphs: an error mid-read, an error near an end, no error, a repeat | which graph shows the one asked for, in a shuffled order |

They cover three of *de Bruijn graphs*' four questions. The fourth, picking a k-mer inside a graph,
stays fixed. Another topic's kit is a module and a test, added when its content needs it.

### V3. The 20-seed check

For seeds 0–19, at validation:

- the kit runs, and every figure it draws passes its component's own checks and has alt text;
- a choice has **exactly one right option, worked out again from the figure**: `graph-artifact` is
  checked by the code that finds bubbles in any graph, not by what the kit meant to draw;
- no two options are alike;
- at least 12 of the 20 variants differ. (A problem asks for 18; a small question draws from few
  values, and 20 draws from 50 repeat a few by chance.)

A failure names its seed and refuses the content, as a problem's does. New codes follow CS0825. One is
a warning, CS0831: a question that stopped varying still names a kit's value.

### V4. The server draws, the browser asks

- `GET /api/nodes/{id}/exam?seed=…` gives the pool with every variant drawn. A drawn question has the
  same shape as a written one, so **grading and the page do not change**.
- The same seed gives the same questions. Each question draws from the seed and its own id, so adding
  one to a pool does not change the others.
- With no seed, the pool is drawn at seed 0: the example that Studio and Review show first.
- *Drawing in the browser* was rejected: every kit would exist twice, in two languages.
- **Placement uses it at once**: one seed for each sitting, made in the browser.

### V5. Nothing new is recorded

An answer is stored under its question's id, as now. The values drawn are not kept: review and
results read which question was answered, not which numbers it had.

### V6. Studio

- **The exam builder** gains *Vary this question*: the kit, and its params as fields made from its
  schema, as the problem builder does. The answer fields give way to the kit's.
- **The preview has *Show another*,** which draws the next seed from the question as last saved. A
  reviewer answers the first drawing and has the same button; a verdict covers the question, not one
  drawing of it.
- An AI redraft may change the words and never the kit or its params.

## How it is checked

- Each kit: the same seed gives the same question, the answer is right by an independent count, and the
  20-seed check is watched failing on a kit that is wrong on purpose.
- The format: read and written back byte for byte; each refusal; TeX braces left alone.
- The endpoint: the same seed twice, two seeds, no seed, a seed that is not a number.
- In a browser: placement on *de Bruijn graphs* twice, with different graphs and the right answer
  accepted both times.

## Open, outside this part

- M8.7 decides where a self-test's seed is kept, so that it can be stopped and resumed.
