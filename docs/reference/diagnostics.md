# Diagnostic codes

Every problem Comeni Code reports carries a code: `CS` from code-schema, `CW` from
code-weaver, `CA` from the API, grouped in bands of one hundred by concern. A code is
never renumbered. `uv run code-schema explain <CODE>` prints one entry.

*Generated from `packages/code-schema/src/code_schema/diagnostics.yml` — do not edit. Regenerate with `uv run code-schema diagnostics --write docs/reference/diagnostics.md`.*

## CS — code-schema: the content format

### CS0001–CS0099 · fields

#### CS0001 — the file is not valid YAML

*Refuses.*

**Fix.** Correct the YAML at the line given; the message quotes what the parser expected.

**Why.** node.yaml, regions.yaml and providers.yaml are read as YAML before anything else, so nothing in the file can be checked until it parses (M1P1.3).

#### CS0002 — a YAML file is empty

*Refuses.*

**Fix.** Write the file's fields, or remove the folder if it is not meant to be a node.

**Why.** An empty node.yaml has none of the required fields, so it is reported once as empty rather than once per missing field (M1P1.3).

#### CS0003 — a YAML file is not a mapping of fields

*Refuses.*

**Fix.** Write the file as `field: value` lines at the top level, not a list or a single value.

**Why.** Every file the format reads is a mapping of named fields; a list or a bare value at the top has no names to check (M1P1.3).

#### CS0004 — a field this format does not have

*Refuses.*

**Fix.** Remove the field, or correct its name to the one suggested. `helps` and link groups are designed but not accepted until content needs them (W3.2).

**Why.** The field set is closed: an unknown field is almost always a typo, and a typo left silent is a field the app never reads (M1P1.3). The closest known name is offered when there is one.

#### CS0005 — a required field is missing

*Refuses.*

**Fix.** Add the field named in the problem to node.yaml.

**Why.** Every node carries schema, title, claim, region, level and minutes (M1P1.3): the route, the page and the index all read them.

#### CS0006 — the node's schema version is not this validator's

*Refuses.*

**Fix.** Write `schema: 1`, or validate with the version of code-schema the node was written for.

**Why.** A node says which version of the format it follows, so a validator never guesses at a file written for a later one (M1P1.3).

#### CS0007 — a value that must be text is not

*Refuses.*

**Fix.** Write the value as text; quote it if YAML reads it as a number, a date or true/false.

**Why.** Nothing is coerced: "12" and 12 are different values, and a coerced value means the file and the object disagree, so the writer would rewrite the file (M1P1.3).

#### CS0008 — a text value is empty

*Refuses.*

**Fix.** Write the value, or leave out the field if it is optional.

**Why.** An empty title, claim, reason or hint reaches a learner as a blank; a field that is present must say something (M1P1.3).

#### CS0009 — a one-line value has a line break

*Refuses.*

**Fix.** Join the value into one line.

**Why.** Titles, claims, reasons, hints and options are drawn as one line on the page; a line break would be lost or break the layout (M1P1.3).

#### CS0010 — a text value is over its length

*Refuses.*

**Fix.** Shorten the value to the length the message gives.

**Why.** Each field has a length that fits where it is drawn — a title in a map label, a claim in a card (M1P1.3). The limit lives in the validator, not in the database's columns (M1P5).

#### CS0011 — a sentence does not end as one

*Refuses.*

**Fix.** End the value with a full stop, a question mark or an exclamation mark.

**Why.** A claim, a reason, an ask or a hint is read as a sentence; ending it as one is the check the validator can keep, where counting sentences is not (M1P1.3).

#### CS0012 — a value is not one of the listed choices

*Refuses.*

**Fix.** Use one of the values the message lists.

**Why.** Levels, kinds, displays and the like are closed vocabularies: the page and the weaver know exactly these values and no others (M1P1.3, M3P1.2).

#### CS0013 — a value that must be a whole number is not

*Refuses.*

**Fix.** Write a whole number without quotes or decimals.

**Why.** Minutes and similar counts are whole numbers; a route's total time is their sum (M1P1.3).

#### CS0014 — a number is below its minimum

*Refuses.*

**Fix.** Write a number at least as large as the minimum the message gives.

**Why.** A node takes at least a minute; zero or less would make a route's time wrong (M1P1.3).

#### CS0015 — an id is not lower case, digits and single hyphens

*Refuses.*

**Fix.** Rename the id, or the node's folder, to lower case letters, digits and single hyphens.

**Why.** Ids appear in URLs, links and file names, so they take one safe form everywhere (M1P1.2). A node's id is its folder's name.

#### CS0016 — a value is not in the registry that lists them

*Refuses.*

**Fix.** Use a value the registry lists — the closest is suggested — or add it to the registry in a pull request of its own.

**Why.** A node's region comes from regions.yaml, so regions are decided once and every node agrees on them (M1P1.3).

#### CS0017 — a value is not a url

*Refuses.*

**Fix.** Write the full address, starting https://, with no spaces.

**Why.** Resources point outward, so their address must be one a learner's browser can open (M3P1.2).

#### CS0018 — a url is not https

*Refuses.*

**Fix.** Write the https:// address of the same page.

**Why.** Plain http is refused rather than upgraded: nothing in the format coerces a value (M3P1.2).

#### CS0019 — an optional list is written empty

*Refuses.*

**Fix.** Remove the field; an absent list means none.

**Why.** An optional list is written only when it has entries, so each file has one way to say "none" and the writer never adds or removes an empty list (M1P2).

#### CS0020 — a node folder holds another node

*Refuses.*

**Fix.** Move the inner node's folder out beside this one.

**Why.** A node folder holds exactly one node; nesting would make one node's files part of another's (M1P1.2).

#### CS0021 — a node folder lacks one of its files

*Refuses.*

**Fix.** Add the missing node.yaml or body.md; a node needs both.

**Why.** A node is its fields and its body together (M1P1.2); either alone is half a node.

#### CS0022 — a file is not UTF-8

*Refuses.*

**Fix.** Save the file as UTF-8.

**Why.** Every file is read as UTF-8, exactly, so it can be written back byte for byte (M1P1).

#### CS0023 — a number is above its maximum

*Refuses.*

**Fix.** Write a number no larger than the maximum the message gives. A node longer than ten hours is several nodes: split it.

**Why.** A node is a page read in one sitting, so its minutes stop at 600; a larger number is a typo, and one past the index's integer column would make the rebuild fail (#175).

### CS0100–CS0199 · links

#### CS0101 — a link field is not a list of links

*Refuses.*

**Fix.** Write the field as a list, each entry with node: and reason: on separate lines.

**Why.** needs, goes-deeper and related are lists of links, each naming a node and saying why (M1P2.2).

#### CS0102 — an entry is not a link

*Refuses.*

**Fix.** Write the entry as `- node: <id>` with `reason: <sentence>` on the next line.

**Why.** Every link has a node and a reason, so a bare id is refused: the reason is what the learner reads (M1P2.2).

#### CS0103 — a link has a key it cannot have

*Refuses.*

**Fix.** Remove the key; a link has node and reason only. `any-of` groups are designed but not accepted until content needs them (W3.2).

**Why.** A link's shape is closed, so a misspelled key is caught rather than ignored (M1P2.2).

#### CS0104 — a link names no node

*Refuses.*

**Fix.** Add node: with the id of the node linked to.

**Why.** A link without a node points nowhere (M1P2.2).

#### CS0106 — a link has no reason

*Refuses.*

**Fix.** Add reason: with one sentence saying why this node needs, goes deeper into or stands beside the other.

**Why.** Every link carries a reason: it is what the learner reads instead of a bare chip, and what a reviewer judges the link by (M1P2.2, operator 2026-09-18).

#### CS0108 — a node links to itself

*Refuses.*

**Fix.** Remove the link.

**Why.** A node cannot need, go deeper into or stand beside itself; a self-link is a cycle of one (M1P2.5).

#### CS0109 — a node is linked twice under one kind

*Refuses.*

**Fix.** Remove one of the two entries, keeping the better reason.

**Why.** Each neighbour appears once under a kind, with one reason (M1P2.5).

#### CS0110 — a node has more than four peers

*Refuses.*

**Fix.** Keep the four nodes a learner might most read instead of this one, or split the node.

**Why.** related means the peer test — what a learner might read instead of this node — capped at four; a node wanting more is probably two nodes (W3.2, M1P2.5).

#### CS0111 — a node is linked under two kinds

*Refuses.*

**Fix.** Keep the link under the one kind that answers the reader's question, and remove the other.

**Why.** A node is one kind of neighbour: needs X and related X would be before and instead of at once (M1P2.5).

### CS0200–CS0299 · resources

#### CS0201 — a resource cites a provider providers.yaml does not list

*Refuses.*

**Fix.** Correct the provider's id — the closest is suggested — or add the provider to providers.yaml in a pull request of its own.

**Why.** Every resource names its provider, and providers.yaml decides which licences a provider may carry and whether it may be embedded (M3P1.2, tutor spec T4.2).

#### CS0202 — a resource carries a licence its provider does not list

*Refuses.*

**Fix.** Correct the licence to one the provider lists, or change the provider's entry in its own pull request if its terms allow it.

**Why.** Licences are recorded per provider, from its terms, so a resource cannot claim one its provider does not grant (M3P1.2, invariant 13).

#### CS0203 — a resource asks to embed from a provider that does not allow it

*Refuses.*

**Fix.** Write display: link on the resource, or, if the provider's terms now allow embedding, change its entry in providers.yaml in a pull request of its own.

**Why.** Whether a provider may be embedded is decided once, in providers.yaml, from its terms (tutor spec T4.2), not per resource. Khan Academy is linked, never embedded (issue 76).

#### CS0204 — a video names a player its provider does not use

*Refuses.*

**Fix.** Use a player the provider lists, or add the player to the provider's entry.

**Why.** A provider lists the players its videos play through, so the page only frames players it knows the provider uses (M3P5.3).

#### CS0205 — `resources:` is not a list

*Refuses.*

**Fix.** Write resources: as a list of entries.

**Why.** A node's outside resources are a list, in the order the author wants them shown (M3P1.2).

#### CS0206 — an entry is not a resource

*Refuses.*

**Fix.** Write the entry as a mapping with kind, provider, url, covers, licence, display and level.

**Why.** A resource is a small record, not a bare link (M3P1.2).

#### CS0207 — a resource has a key it cannot have

*Refuses.*

**Fix.** Remove the key or correct it to one the message lists.

**Why.** A resource's shape is closed, so a typo is caught rather than ignored (M3P1.2).

#### CS0208 — a resource lacks a required key

*Refuses.*

**Fix.** Add the key the message names.

**Why.** A resource needs its kind, provider, url, what it covers, licence, display and level to be shown and checked (M3P1.2).

#### CS0209 — a resource's provider is not an id

*Refuses.*

**Fix.** Write the provider as its id from providers.yaml.

**Why.** Providers are named by id, as providers.yaml lists them (M3P1.2).

#### CS0211 — a video's part is not a timestamp range

*Refuses.*

**Fix.** Write the part as start–end, such as 2:10–7:45.

**Why.** A video's part is where the player starts and stops, so it has to parse (M3P1.2, M3P5.3).

#### CS0212 — a video's part ends before it starts

*Refuses.*

**Fix.** Swap or correct the two timestamps.

**Why.** A player cannot stop before it starts (M3P1.2).

#### CS0213 — a video is not written player:id

*Refuses.*

**Fix.** Write video: as player:id, such as youtube:Jnk_4Maf5Fk.

**Why.** A video resource names the video it plays, because a provider's page URL does not contain the video's id (M3P5.3).

#### CS0214 — a player this page cannot play

*Refuses.*

**Fix.** Use a player the message lists.

**Why.** The page frames only players it knows how to build a no-cookie URL for (M3P5.3).

#### CS0215 — a video id is not in its player's form

*Refuses.*

**Fix.** Copy the id from the video's address; a YouTube id is eleven letters, digits, - or _.

**Why.** Each player's ids have a known form, checked so the page never builds a broken player (M3P5.3).

#### CS0216 — a resource that is not a video names a video

*Refuses.*

**Fix.** Remove video:, or set kind: video if the resource is one.

**Why.** Only a video plays in the page (M3P5.3).

#### CS0217 — an embedded video names no video

*Refuses.*

**Fix.** Add video: player:id, or write display: link.

**Why.** To embed, the page needs the video's own id, which the provider's page URL does not carry (M3P5.3).

#### CS0218 — a node cites one url twice

*Refuses.*

**Fix.** Keep one entry for the url.

**Why.** Each resource appears once in a node's Learn it (M3P1.2).

### CS0300–CS0399 · questions

#### CS0301 — `try:` is not a list

*Refuses.*

**Fix.** Write try: as a list of questions.

**Why.** A node's try questions are a list, each placed in the body by its id (M3P1.3).

#### CS0302 — an entry is not a question

*Refuses.*

**Fix.** Write the entry as a mapping with id, kind, ask, hints and rationale.

**Why.** A question is a small record (M3P1.3).

#### CS0303 — a question has a key it cannot have

*Refuses.*

**Fix.** Remove the key or correct it to one the message lists.

**Why.** A question's shape is closed, so a typo is caught rather than ignored (M3P1.3).

#### CS0304 — a question has no id

*Refuses.*

**Fix.** Add id: — the name the body places it by.

**Why.** The body places a question by its id (M3P1.3).

#### CS0305 — a question names no kind (choice, number, sequence, order)

*Refuses.*

**Fix.** Add kind: choice or kind: number.

**Why.** The kind decides how the answer is checked (M3P1.3).

#### CS0306 — a kind of question that is designed, not built

*Refuses.*

**Retired** 2026-11-06 — figure questions arrived (M6.6b spec, M6FA.3); kind: figure is a kind

**Fix.** Use kind: choice or kind: number until the phase the message names.

**Why.** Figure questions are designed (tutor spec T7.1) and arrive with figures in M6; until then they are refused by name rather than silently ignored.

#### CS0307 — a question asks nothing

*Refuses.*

**Fix.** Add ask: with the question, as one sentence.

**Why.** The ask is what the learner reads (M3P1.3).

#### CS0308 — a choice question has an answer

*Refuses.*

**Fix.** Remove answer: and mark the right option with right: true.

**Why.** A choice question's answer is its right option, so a separate answer would be a second source of truth (M3P1.3).

#### CS0309 — a choice question has no options

*Refuses.*

**Fix.** Add options:, two to five, one marked right: true.

**Why.** A choice offers options (M3P1.3).

#### CS0310 — a number question has options

*Refuses.*

**Fix.** Remove options:, or make the question a choice.

**Why.** A number question is answered by typing a number (M3P1.3).

#### CS0311 — a number question has no answer

*Refuses.*

**Fix.** Add answer: with the number.

**Why.** The answer is what the typed number is checked against (M3P1.3).

#### CS0312 — a number question's answer is not a number

*Refuses.*

**Fix.** Write the answer as a number, without quotes or units.

**Why.** The answer is compared as a number; units go in unit: (M3P1.3).

#### CS0313 — a choice question has a unit

*Refuses.*

**Fix.** Remove unit:.

**Why.** Only a number question's answer has a unit (M3P1.3).

#### CS0314 — a choice question has a tolerance

*Refuses.*

**Fix.** Remove tolerance:.

**Why.** Only a number question is checked within a tolerance (M3P1.3).

#### CS0315 — a tolerance is not a number of 0 or more

*Refuses.*

**Fix.** Write the tolerance as 0 or a positive number.

**Why.** A tolerance is how far a typed answer may be from the right one (M3P1.3).

#### CS0316 — a question has no hints

*Refuses.*

**Fix.** Add hints:, at least one, given one at a time.

**Why.** A try question gives ordered hints while the learner answers (tutor spec T6.2).

#### CS0317 — hints are not a list

*Refuses.*

**Fix.** Write hints: as a list, one hint per entry.

**Why.** Hints are shown one at a time, in order (tutor spec T6.2).

#### CS0318 — a question has too many hints

*Refuses.*

**Fix.** Keep the hints the message allows, most useful first.

**Why.** A question with many hints stops being a question (tutor spec T6.2, M3P1.3).

#### CS0319 — a hint gives the answer away

*Refuses.*

**Fix.** Rewrite the hint so it leads toward the answer without stating it.

**Why.** A hint may not contain the answer — the right option's text, or the number standing alone (tutor spec T6.2, M3P1.3).

#### CS0320 — a question has no rationale

*Refuses.*

**Fix.** Add rationale: saying why the answer is right.

**Why.** The rationale is shown after the learner answers, right or wrong (tutor spec T6.2).

#### CS0321 — a question id is used twice

*Refuses.*

**Fix.** Give each question in the node its own id.

**Why.** The body places questions by id, so an id names one question (M3P1.3).

#### CS0322 — options are not a list

*Refuses.*

**Fix.** Write options: as a list, each with text: and, on the right one, right: true.

**Why.** A choice's options are shown in the author's order (M3P1.3).

#### CS0323 — an entry is not an option

*Refuses.*

**Fix.** Write the option as text: and, on the right one, right: true.

**Why.** An option is a small record, so the right one can be marked (M3P1.3).

#### CS0324 — an option has a key it cannot have

*Refuses.*

**Fix.** Remove the key; an option has text and right.

**Why.** An option's shape is closed, so a typo is caught rather than ignored (M3P1.3).

#### CS0325 — an option has no text

*Refuses.*

**Fix.** Add text: to the option.

**Why.** The text is what the learner chooses (M3P1.3).

#### CS0326 — `right` is not true or false

*Refuses.*

**Fix.** Write right: true on the right option, and leave it out on the others.

**Why.** Nothing is coerced: "yes" is not true (M3P1.3).

#### CS0327 — a choice has too few or too many options

*Refuses.*

**Fix.** Offer two to five options.

**Why.** One option is not a choice, and more than five is a list to read rather than a question (M3P1.3).

#### CS0328 — a choice has no right option

*Refuses.*

**Fix.** Mark the right option with right: true.

**Why.** A choice is checked against its right option (M3P1.3).

#### CS0329 — a choice has more than one right option

*Refuses.*

**Fix.** Mark exactly one option right.

**Why.** A choice has one right answer; several would need a different kind of question (M3P1.3).

#### CS0330 — a sequence question has no answer

*Refuses.*

**Fix.** Write the answer as text under `answer:`.

**Why.** A sequence question is answered by typing; without a right form nothing can be checked (M4.8c spec, M4Q.3).

#### CS0331 — a sequence question's accepted answers are not a list of text

*Refuses.*

**Fix.** Write `accept:` as a list, one other right form per line.

**Why.** Each accepted form is compared as the answer is, so an empty one would accept an empty answer (M4Q.3).

#### CS0332 — a sequence question's exact is not true or false

*Refuses.*

**Fix.** Write `exact: true`, or leave it out to ignore case and spaces.

**Why.** A sequence is matched forgivingly unless the author asks for exact (M4Q.3).

#### CS0333 — an order question has no steps

*Refuses.*

**Fix.** Write the steps under `steps:`, one line each, in the right order.

**Why.** The steps are written in the right order and shown shuffled (M4Q.3).

#### CS0334 — an order question has fewer than 3 or more than 8 steps

*Refuses.*

**Fix.** Keep between 3 and 8 steps; split a longer process into two questions.

**Why.** Two steps are a coin toss; past eight, ordering tests patience more than understanding (M4Q.3).

#### CS0335 — two options say the same thing

*Refuses.*

**Fix.** Make every option say something different.

**Why.** Distractors are distinct (tutor spec T7.1): two options that read the same make the question ambiguous, or one of them the right answer twice (M4Q.3).

#### CS0336 — two steps of an order say the same thing

*Refuses.*

**Fix.** Make every step say something different.

**Why.** Two steps that read the same leave more than one right order (M4Q.3).

#### CS0337 — a question has a field of another kind

*Refuses.*

**Fix.** Keep only the fields of the question's kind, or change its kind.

**Why.** Each kind is answered its own way, so a field of another kind is a question half rewritten (M4Q.3).

#### CS0338 — a figure question names no figure with a task

*Refuses.*

**Fix.** Name the figure it is answered by (`figure: <stem>`), and give that figure's file a task in the composer's Interaction step.

**Why.** A figure question is answered by working its figure, and the figure's component computes the right answer from its task (M6.6b spec, M6FA.1); without one there is nothing to answer.

#### CS0339 — an option has both text and a figure

*Refuses.*

**Fix.** Keep one: an option is its text or a figure (`figure: <stem>`).

**Why.** An option is drawn as what it holds; one that holds both would be read two ways (M6FA.3).

#### CS0340 — a node has no try questions

*Warns; never blocks.*

**Fix.** Add a try question; until then learners can mark the node known only on their own word.

**Why.** A node becomes known when its try questions and problem are answered right; with none, the page offers "I've got this" instead, and the learner's own word is all the evidence there is (M8.2 D2, D6). A warning: a node may land before its questions are written.

### CS0400–CS0499 · body

#### CS0401 — body.md is empty

*Refuses.*

**Fix.** Write the node's body.

**Why.** Every node explains its claim in its body (M1P1.2).

#### CS0402 — a marker line the body does not read

*Refuses.*

**Retired** 2026-09-29 — the body moved to MyST fences (M4.1.2); a Markdoc-style line is now CS0414

**Fix.** Remove the line, or use a marker the body reads.

**Why.** Markers that are not yet built are refused by name rather than drawn as braces (M3P1.3).

#### CS0403 — a question is placed that node.yaml does not have

*Refuses.*

**Fix.** Correct the id in the body, or add the question to try: in node.yaml.

**Why.** The body places questions that node.yaml declares; a placement with no question would draw nothing (M3P1.3).

#### CS0404 — a question is placed twice

*Refuses.*

**Fix.** Keep one placement of the question.

**Why.** Each question is asked in exactly one place (M3P1.3).

#### CS0405 — a question is never placed

*Refuses.*

**Fix.** Place the question in body.md where it should be asked, or remove it from node.yaml.

**Why.** A question in node.yaml that the body never places would never be asked (M3P1.3).

#### CS0406 — a directive inside a directive

*Refuses.*

**Fix.** Close the outer directive before opening the next; directives sit at the top level of body.md.

**Why.** Nesting is not read in M4: the first kind of block that needs it brings it (spec M4B.3).

#### CS0407 — a directive with options

*Refuses.*

**Fix.** Remove the `:key: value` line; no directive takes options yet.

**Why.** Options are part of MyST, but none of the wired blocks has one, so a line that looks like an option is refused rather than read as prose (spec M4B.3).

#### CS0408 — a directive is never closed

*Refuses.*

**Fix.** Close the directive with `:::` on a line of its own.

**Why.** An unclosed fence would silently swallow the rest of the body into one block (spec M4B.3).

#### CS0409 — a question placement with a body

*Refuses.*

**Fix.** Write `:::{try} <id>` and `:::` on the next line, with nothing between; the question lives in node.yaml.

**Why.** A `try` block only places a question; its text, hints and rationale are fields of node.yaml (spec M4B.2).

#### CS0410 — a question placement names no question

*Refuses.*

**Fix.** Write the question's id after `:::{try}`.

**Why.** A placement says which question is asked here (spec M4B.2).

#### CS0411 — a callout with no body

*Refuses.*

**Fix.** Write the callout's text between its opening line and `:::`, or remove it.

**Why.** A callout with nothing in it draws an empty box (spec M4B.3).

#### CS0412 — a directive this format does not have

*Refuses.*

**Fix.** Use `try`, `misconception`, `caveat` or `convention` — the closest is suggested.

**Why.** The body reads only its own directives; anything else would be drawn as text or lost (spec M4B.3, invariant 6).

#### CS0413 — a kind of block that is designed, not built

*Refuses.*

**Fix.** Leave the block out until the phase the message names.

**Why.** Figures, math, images, examples, problems and claims are designed (W5.1) and arrive with the phase that builds them; until then they are refused by name rather than silently ignored (spec M4B.1).

#### CS0414 — a Markdoc-style tag line

*Refuses.*

**Fix.** Write the directive as a MyST colon fence: `:::{try} <id>` then `:::` on the next line.

**Why.** The body moved from Markdoc-style `{% %}` markers to MyST fences in M4.1.2, as R1 chose; an old line is refused with a pointer rather than drawn as braces (spec M4B.2).

#### CS0415 — a body its blocks would not write back unchanged

*Refuses.*

**Fix.** Write directive lines exactly as `:::{name} argument` and `:::`, with no extra spaces, nothing between a try's two lines, one line ending throughout, and a line ending after the last `:::`.

**Why.** Studio writes a body back from its blocks, so a body is accepted only if that gives the same bytes (spec M4B.4). Anything the blocks cannot carry, such as trailing spaces on a directive line, is refused here rather than silently rewritten later.

#### CS0416 — a sequence block holds something other than letters

*Refuses.*

**Fix.** Keep only the letters of the sequence, with spaces or line breaks between groups.

**Why.** A sequence block draws bases or residues in groups of ten; anything else belongs in text (M4.8c spec, M4Q.2).

#### CS0417 — a sequence block is empty

*Refuses.*

**Fix.** Write the sequence between the fences, or remove the block.

**Why.** An empty sequence block draws nothing (M4Q.2).

#### CS0418 — a sequence block has a title

*Refuses.*

**Fix.** Put what the sequence is in the text before the block.

**Why.** A sequence block holds letters only; the prose around it says what they are (M4Q.2).

#### CS0419 — the math block is empty

*Refuses.*

**Fix.** Write the formula in TeX between the fences, or delete the block.

**Why.** A math block is a formula and nothing else; an empty one would draw nothing (M6.2 spec, M6MX.1).

#### CS0420 — an example has no title

*Refuses.*

**Fix.** Write what the example shows after the directive: `:::{example} Three reads into one sequence`.

**Why.** A worked example says what it shows, so a reader knows why to follow its steps (M6MX.2).

#### CS0421 — the example is empty

*Refuses.*

**Fix.** Write the example's steps between the fences, or delete the block.

**Why.** An example is its steps; a title alone teaches nothing (M6MX.2).

#### CS0422 — a formula's braces or environments do not balance

*Refuses.*

**Fix.** Close every `{` with `}` and every `\begin{name}` with `\end{name}`; write a literal brace as `\{` or `\}`.

**Why.** KaTeX cannot draw a formula whose groups are open; the check catches what a pure reading can before a learner sees broken source (M6.2 spec, M6MX.3).

#### CS0423 — a formula uses a command that is not allowed

*Refuses.*

**Fix.** Remove the command: a formula holds mathematics, not links, images or markup. Link from the text around it.

**Why.** `\href`, `\url`, `\includegraphics` and `\html…` would put links or markup on the page, and nothing an author or a model writes does (invariant 6; M6MX.3); `\color` and its kin would spend colour, which has one meaning across the product (invariant 11; #346).

#### CS0424 — a formula defines a macro

*Refuses.*

**Fix.** Write the expression out in full where it is used.

**Why.** A macro defined in one formula would change how later ones draw, and a block must read correctly alone (invariant 3; M6MX.3).

#### CS0425 — a math block takes no title

*Refuses.*

**Fix.** Put the formula between the fences and any words about it in the text around it.

**Why.** A math block holds TeX only; the prose around it says what the formula means (M6MX.1).

#### CS0426 — an image block names no file

*Refuses.*

**Fix.** Name the file from images/ after the directive: `:::{image} graph.png`.

**Why.** The block places one file of the node's images/ folder (M6.3 spec, M6IM.1).

#### CS0427 — an image has no caption

*Refuses.*

**Fix.** Write one paragraph between the fences saying what the image shows and why it is here.

**Why.** A figure on the page is read with its caption; the board draws every image with one (M6IM.1).

#### CS0428 — a figure block names no figure

*Refuses.*

**Fix.** Name the figure's file by its stem: `:::{figure} kmer-counts` for figures/kmer-counts.yaml.

**Why.** A figure block places one file of the node's figures/ folder; without its name there is nothing to draw (M6FG.1).

#### CS0429 — a figure has no caption

*Refuses.*

**Fix.** Write one paragraph between the fences saying what the figure shows and why it is here.

**Why.** A figure on the page is read with its caption, as an image is (M6FG.1, M6IM.1).

### CS0500–CS0599 · graph

#### CS0501 — a link names a node the content does not have

*Refuses.*

**Fix.** Correct the id — the closest is suggested — or add the node.

**Why.** Links are checked across the whole content folder, so no route or page points at a node that is not there (M1P3.4).

#### CS0502 — a peer link is written on one side only

*Refuses.*

**Fix.** Add the related link, with its reason, to the other node's node.yaml.

**Why.** related is written on both nodes, so any node.yaml shows all its neighbours (M1P2.4).

#### CS0503 — a goes-deeper link points to a lower level

*Refuses.*

**Fix.** Link to a node at the same level or higher, or change the link's kind.

**Why.** Going deeper never goes down in level (M1P3.4, tutor spec T10.1).

#### CS0504 — needs or goes-deeper links form a cycle

*Refuses.*

**Fix.** Remove the link that closes the ring; a node cannot come before itself.

**Why.** A route is ordered by needs, so a cycle would have no order (invariant 2, M1P3.4). One message is given per tangle, with one whole ring.

### CS0600–CS0699 · registries

#### CS0601 — regions.yaml is missing

*Refuses.*

**Fix.** Add regions.yaml at the content root.

**Why.** Every node names a region, and regions.yaml lists them (M1P1.3).

#### CS0602 — `regions:` is not a list

*Refuses.*

**Fix.** Write regions: as a list of entries, each with id and name.

**Why.** The regions' order is the route's tie-break, so they are a list (M2P1.4).

#### CS0603 — an entry is not a region

*Refuses.*

**Fix.** Write the entry with id: and name:.

**Why.** A region is a small record (M1P1.3).

#### CS0604 — a region id is listed twice

*Refuses.*

**Fix.** Keep one entry for the id.

**Why.** A region has one place in the order (M2P1.4).

#### CS0605 — a registry entry lacks a field

*Refuses.*

**Fix.** Add the field the message names.

**Why.** Registry entries are read by every node that cites them (M1P1.3, M3P1.2).

#### CS0606 — `providers:` is not a list

*Refuses.*

**Fix.** Write providers: as a list of entries.

**Why.** providers.yaml lists every provider a resource may cite (M3P1.2).

#### CS0607 — an entry is not a provider

*Refuses.*

**Fix.** Write the entry with id, name, licences and embed.

**Why.** A provider is a small record (M3P1.2).

#### CS0608 — a provider id is listed twice

*Refuses.*

**Fix.** Keep one entry for the id.

**Why.** Each provider's terms are recorded once (M3P1.2).

#### CS0609 — a provider lists no licences

*Refuses.*

**Fix.** Write licences: as a list with at least one licence.

**Why.** A resource carries one of its provider's licences, so a provider must list one (M3P1.2).

#### CS0610 — `players:` is not a list

*Refuses.*

**Fix.** Write players: as a list, such as [youtube], or leave it out.

**Why.** A provider lists the players its videos play through (M3P5.3).

#### CS0611 — `embed` is not true or false

*Refuses.*

**Fix.** Write embed: true or embed: false.

**Why.** Nothing is coerced: "yes" is not true (M3P1.2).

#### CS0612 — a resource is cited and providers.yaml is missing

*Refuses.*

**Fix.** Add providers.yaml at the content root.

**Why.** providers.yaml is needed once a resource cites a provider, and not before (M3P1.2).

#### CS0613 — names.yaml is not in the form it is read in

*Refuses.*

**Fix.** Write `renamed:` as each id with the list of its later names, and `removed:` as a list of ids.

**Why.** The file says which node a renamed folder is, so none of it is read until all of it can be (self-hosting part 3, I2).

#### CS0614 — one name is listed for two nodes

*Refuses.*

**Fix.** Pick another name for one of them.

**Why.** An address or a stored id would then mean either node (self-hosting part 3, I3).

#### CS0615 — a renamed node's folder is missing

*Refuses.*

**Fix.** Rename the folder to the last name listed, or correct the list.

**Why.** The last name listed is what the folder is called now (self-hosting part 3, I2).

#### CS0616 — a name was taken off names.yaml

*Refuses.*

**Fix.** Put the names back, in their order, and add new ones after them.

**Why.** An old name still opens its node, and no other node may take it, so the list only grows (self-hosting part 3, I4).

### CS0700–CS0799 · discovery

#### CS0701 — the content root is not a folder

*Refuses.*

**Fix.** Pass the folder that holds the node folders and regions.yaml.

**Why.** Validation reads a whole content folder (M1P3.2).

#### CS0702 — a folder has a body and no node.yaml

*Refuses.*

**Fix.** Add node.yaml beside body.md, or remove body.md.

**Why.** A folder with a body is probably a node missing its fields, so it is reported rather than skipped (M1P3.2).

#### CS0703 — a near miss of node.yaml

*Refuses.*

**Fix.** Rename the file to node.yaml.

**Why.** node.yml or Node.yaml would otherwise be skipped silently (M1P3.2).

#### CS0704 — the content root holds a node's files

*Refuses.*

**Fix.** Move the node's files into a folder of their own inside the root.

**Why.** Node folders go inside the content root; the root is not a node (M1P3.2).

#### CS0705 — two folders have the same name

*Refuses.*

**Fix.** Rename one folder; a node's id is its folder's first name.

**Why.** Ids are unique across the content, wherever the folders sit (M1P3.2).

#### CS0706 — a near miss of exam.yaml

*Refuses.*

**Fix.** Rename the file to exam.yaml.

**Why.** exam.yml or exams.yaml would otherwise be skipped silently, and a node would lose its pool without a word (M4E.3).

#### CS0707 — a file in a node's folder that nothing reads

*Refuses.*

**Fix.** Take the file out, or give it the name it should have.

**Why.** A file nothing reads would never reach a learner, and nobody would be told (self-hosting part 3, I3).

#### CS0708 — a folder has a name that belongs to another node

*Refuses.*

**Fix.** Pick a name no node has had. names.yaml lists the ones that were.

**Why.** What learners and tracks stored about the first node would pass to the second (self-hosting part 3, I3).

#### CS0709 — a node that was there is gone

*Refuses.*

**Fix.** Say in names.yaml what became of it: renamed, or removed.

**Why.** Learners' answers, tracks and links name a node by its id, so it never disappears without a word (self-hosting part 3, I4).

#### CS0710 — names.yaml could not be read before the change

*Warns; never blocks.*

**Fix.** Compare names.yaml by hand with its last version that could be read: no id and no name may be missing from it.

**Why.** Two changes that each pass can merge into a list that does not. Refusing the change that mends it would leave it broken for good, so it is let through and said (self-hosting part 3, I4).

#### CS0711 — the file is not a content package

*Refuses.*

**Fix.** Download it again. A package is made by `code-schema package`, and by nothing else.

**Why.** A site keeps a package only when all of it arrived, so what is damaged, too large or not a package never replaces what the site has (self-hosting part 4, P7).

### CS0800–CS0899 · exam

#### CS0801 — exam.yaml holds a key other than exam

*Refuses.*

**Fix.** Remove the key; exam.yaml holds only the exam: list.

**Why.** The file is one pool and nothing else, so a typo is a problem rather than ignored (M4E.1).

#### CS0802 — exam.yaml has no exam: list

*Refuses.*

**Fix.** Put the questions under exam:, or delete the file.

**Why.** A node's pool is the exam: list in exam.yaml (M4E.1).

#### CS0803 — exam: is not a list

*Refuses.*

**Fix.** Write exam: as a list of questions, each starting with - id:.

**Why.** A pool is a list of questions, asked in no fixed order (M4E.1).

#### CS0804 — the pool is empty

*Refuses.*

**Fix.** Delete exam.yaml; a node without a pool needs no file.

**Why.** An empty file says nothing a missing one does not, and a node without exam.yaml is valid (M4E.1).

#### CS0805 — an entry in exam: is not a question

*Refuses.*

**Fix.** Write each question as a mapping starting with - id:.

**Why.** Each entry of the pool is one question (M4E.1).

#### CS0806 — an unknown key in an exam question

*Refuses.*

**Fix.** Use only id, kind, ask, level, options, answer, unit, tolerance and rationale.

**Why.** The fields are closed, so a typo is reported rather than ignored (M4E.1).

#### CS0807 — an exam question has hints

*Refuses.*

**Fix.** Remove the hints; put what they say in the rationale, which the learner sees with the results.

**Why.** A self-test gives no hints and no feedback until the end (tutor spec T7.1). Hints belong to try questions, which teach as they ask.

#### CS0808 — an unknown key in an exam option

*Refuses.*

**Fix.** Use only text, right and misconception.

**Why.** The fields are closed, so a typo is reported rather than ignored (M4E.1).

#### CS0809 — a misconception names no callout

*Refuses.*

**Fix.** Write the exact title of a misconception callout in body.md, or add that callout.

**Why.** A wrong answer will step back to the misconception it reveals (tutor spec T6.1), so the name must lead somewhere the learner can read (M4E.1).

#### CS0810 — the right option names a misconception

*Refuses.*

**Fix.** Move the misconception to the wrong option that reflects it.

**Why.** A misconception explains a wrong answer; the right one has nothing to step back to (M4E.1).

#### CS0811 — an exam question reuses a try question's id

*Refuses.*

**Fix.** Give the exam question an id no question in node.yaml uses.

**Why.** Every answer is stored as evidence named by node and question id (tutor spec T7), so one id must name one question across both pools (M4E.3).

#### CS0812 — a pool holds more than 40 questions

*Refuses.*

**Fix.** Split the node, or keep the best 40 questions.

**Why.** 40 is a bound, not a target: it catches a draft or a generator that ran away. How many questions an exam asks is the exam builder's business (M4E.3, M4E.7).

#### CS0813 — a pool has fewer than 4 questions

*Warns; never blocks.*

**Fix.** Write more questions until the pool has at least 4; more is better.

**Why.** A node with fewer than 4 questions is left out of self-tests, since a result needs evidence from at least 2 questions and retakes should not repeat (tutor spec T7.1, M4E.7). A warning: a pool may be written a question at a time.

#### CS0814 — a question's level is two or more from the node's

*Warns; never blocks.*

**Fix.** Ask at or near the node's level, or move the question to the node it fits.

**Why.** A node holds exam questions at or near its own level, and review flags one two or more levels away (tutor spec T10.1). A warning: review decides.

#### CS0815 — an exam question has no title

*Refuses.*

**Fix.** Give the question a one-line title, as Studio's list and a learner's results name it.

**Why.** A stem may be long and hold blocks; the title names the question in one line (M4.8c spec, M4Q.2).

#### CS0816 — an exam question has no stem

*Refuses.*

**Fix.** Write what the learner reads under `stem: |`.

**Why.** The stem is the question as asked, built from the page's blocks (M4Q.2).

#### CS0817 — a stem holds a try or a callout

*Refuses.*

**Fix.** Keep text and sequences in a stem; a misconception belongs in the body, named by an option.

**Why.** A test asks one question at a time and gives no notes; callouts and try questions are the page's (M4Q.2).

#### CS0818 — an exam choice offers fewer than 3 options

*Refuses.*

**Fix.** Add a wrong option that someone who misunderstands would pick.

**Why.** With two options a learner who knows nothing scores half (M4Q.3).

#### CS0819 — an option names a misconception and says plain

*Refuses.*

**Fix.** Keep the misconception, or say plain: true, not both.

**Why.** `plain` says a wrong option names no misconception on purpose (M4Q.3).

#### CS0820 — the right option says plain

*Refuses.*

**Fix.** Remove plain: true from the right option.

**Why.** `plain` marks a wrong option; the right one is simply right (M4Q.3).

#### CS0821 — a wrong option names no misconception and is not plain

*Warns; never blocks.*

**Fix.** Name the misconception callout this answer reflects, or write plain: true.

**Why.** Every distractor names a misconception or is marked plain (tutor spec T7.1), so a forgotten one shows while a deliberate one is quiet. A warning: review decides (M4Q.3).

#### CS0822 — an option's plain is not true or false

*Refuses.*

**Fix.** Write `plain: true` on a wrong option that names no misconception, or leave it out.

**Why.** `plain` marks a distractor wrong on purpose (M4Q.3).

#### CS0823 — a stem line ends in spaces or holds a tab

*Refuses.*

**Fix.** Remove the spaces at the end of the line, and write spaces for a tab; for a line break, end the line with a backslash.

**Why.** exam.yaml writes a stem as a literal block (`stem: |`), which YAML cannot do for a line that ends in spaces or holds a tab; such a stem would land rewritten as an escaped string, so it is refused instead (#264, as CS0415 refuses what the blocks cannot carry).

#### CS0824 — a figure question has no single figure with a task in its stem

*Refuses.*

**Fix.** Place exactly one figure in the stem (`:::{figure} <stem>`), and give its file a task in the composer's Interaction step.

**Why.** An exam figure question is answered by the one figure its stem places (M6.6b spec, M6FA.3); with none, two, or one with no task, there is no one answer to compute.

#### CS0825 — an exam option has both text and a figure

*Refuses.*

**Fix.** Keep one: an option is its text or a figure (`figure: <stem>`).

**Why.** An option is drawn as what it holds; one that holds both would be read two ways (M6FA.3).

#### CS0826 — an exam question's variants cannot be read

*Refuses.*

**Fix.** Write `variants:` as a `kit` and its `params`, on a question of the kind the kit answers, and leave out the answer's own fields.

**Why.** A varied question's values and answer are drawn by a kit from a seed (M8.6 spec, V1), so an answer written beside it would be a second one.

#### CS0827 — a varied question names a value its kit does not draw, or leaves out one it needs

*Refuses.*

**Fix.** Use one of the values the message lists, as `{{name}}`. `{{answer}}` belongs in the rationale. Say in the stem every value the message says it never does.

**Why.** `{{name}}` is replaced by a value the kit draws and nothing is evaluated (M8.6 spec, V1). A name it does not draw would be shown to the learner as written.

#### CS0828 — a varied question's params do not fit its kit

*Refuses.*

**Fix.** Change the param the message names.

**Why.** Each kit declares what its params may be, so that every seed can be drawn (M8.6 spec, V3).

#### CS0829 — a varied question goes wrong at a seed

*Refuses.*

**Fix.** Change the params; if they look right, the kit has a bug, so open an issue naming the seed.

**Why.** For seeds 0 to 19 the question is drawn and its answer worked out again: exactly one right option, no two alike, every figure sound (M8.6 spec, V3).

#### CS0830 — a varied question draws too few different questions

*Refuses.*

**Fix.** Widen the ranges in the params.

**Why.** Of 20 seeds at least 12 must give different questions, or a second try repeats the first (M8.6 spec, V3).

#### CS0831 — a question that does not vary names a kit's value in double braces

*Warns; never blocks.*

**Fix.** Write the value out, or give the question `variants:` again.

**Why.** `{{name}}` is replaced only in a question a kit draws (M8.6 spec, V1); in any other a learner reads the braces. It is what is left when an author stops varying a question.

### CS0900–CS0999 · images

#### CS0901 — the images field is not a list

*Refuses.*

**Fix.** Write the images field as a list, one entry per file.

**Why.** node.yaml records each image as one entry of a list (M6IM.1).

#### CS0902 — an images entry is not an image

*Refuses.*

**Fix.** Give each entry file, alt, author, source and licence.

**Why.** Each entry is one image's record (M6IM.1).

#### CS0903 — an unknown key in an image

*Refuses.*

**Fix.** Use only file, alt, author, source and licence.

**Why.** A key nothing reads is a mistake waiting to be trusted (M6IM.1).

#### CS0904 — an image has no file, alt, author, source or licence

*Refuses.*

**Fix.** Add the missing field: every image carries all five.

**Why.** Invariant 6: an image carries its author and licence, or it is refused; alt text is how a reader who cannot see it reads it (M6IM.1).

#### CS0905 — an image's file name is not one the folder takes

*Refuses.*

**Fix.** Name it in lowercase words joined by hyphens, ending .png, .jpg, .jpeg or .webp.

**Why.** Names stay safe in every path and URL, and say the format (M6IM.1).

#### CS0906 — an image's licence is not one an image may carry

*Refuses.*

**Fix.** Use CC0 1.0, Public domain, CC BY or CC BY-SA in its written form; find another image if it is NC or ND.

**Why.** The content repository is public and CC BY; only images whose licence allows copying them as they are may sit in it (M6IM.2).

#### CS0907 — an image's source is not a link or own work

*Refuses.*

**Fix.** Give the https:// page the image came from, or `own work`; or leave the source out, since it is optional (#360).

**Why.** A reader can follow the credit to where the image came from (M6IM.1). Author and licence are the credit invariant 6 asks for; a source, when given, must be one a reader can follow.

#### CS0908 — an image is recorded twice

*Refuses.*

**Fix.** Keep one record per file.

**Why.** One file has one credit (M6IM.1).

#### CS0909 — an image is recorded but no block places it

*Refuses.*

**Fix.** Place it with :::{image} <file>, or remove its record and file.

**Why.** Nothing sits in a node folder that no page shows (M6IM.1).

#### CS0910 — an image is placed but has no record

*Refuses.*

**Fix.** Add its record to the images field in node.yaml.

**Why.** Invariant 6: no image is shown without its author and licence (M6IM.1).

#### CS0911 — an image is recorded but its file is missing

*Refuses.*

**Fix.** Add the file to the node's images/ folder.

**Why.** A record names a file that is there (M6IM.1).

#### CS0912 — a file in images/ has no record

*Refuses.*

**Fix.** Record it in the images field, or remove the file.

**Why.** Invariant 6: every image carries its author and licence (M6IM.1).

#### CS0913 — a file is not a PNG, JPEG or WebP image, or not the format its name says

*Refuses.*

**Fix.** Save the image as PNG, JPEG or WebP under the matching extension; SVG is not taken.

**Why.** Files are read by their first bytes; an SVG is a document that can carry script (invariant 6; M6IM.2).

#### CS0914 — an image is over 2 MB

*Refuses.*

**Fix.** Save it smaller: at most 2 MB.

**Why.** A page loads every image it shows, and the content repository checks sizes (M6IM.2).

### CS1000–CS1099 · figures

#### CS1001 — a figure names a component nobody built

*Refuses.*

**Fix.** Name one of the components: chart, flow, sequence-track or table. A diagram none of them draws can be an image for now.

**Why.** A figure is a library component filled with data (invariant 6); adding a component is engineering work under review, not something a file can do (W5.3, M6FG.2).

#### CS1002 — a key the component's schema does not allow

*Refuses.*

**Fix.** Remove the key the path names. For a chart, only the allowlisted part of Vega-Lite is read: no links, no loaded data, no expressions, no configuration.

**Why.** Each component's schema is closed: anything not in it is refused by its path, so nothing unread reaches the page and a chart can never load, link or run code (M6FG.4).

#### CS1003 — a figure's value is of the wrong type or form, or missing

*Refuses.*

**Fix.** Give the value the path names in the form the message says.

**Why.** The page draws only data its component's schema accepts; the same schema is checked again in the browser (M6FG.2).

#### CS1004 — a figure's value is past a bound

*Refuses.*

**Fix.** Shorten or trim what the path names to the bound the message gives.

**Why.** The bounds keep a figure legible at phone width and quick to draw (W5.3's legibility check, stated as caps; M6FG.3).

#### CS1005 — a chart names a field that is no column of its data

*Refuses.*

**Fix.** Name a column the rows hold, or add it to the rows.

**Why.** A channel draws a column; a field that no row has would draw nothing (M6FG.4).

#### CS1006 — a chart field's values are not of its type

*Refuses.*

**Fix.** Make the column's values match the type: numbers for quantitative, ISO dates for temporal; or change the type.

**Why.** A quantitative axis of words or a time axis of free text draws wrong without saying so (M6FG.4).

#### CS1007 — a flow's edge or group names nothing

*Refuses.*

**Fix.** Name a node, or a group, that the flow declares.

**Why.** An arrow to nowhere cannot be laid out; every end is a box the figure draws (M6FG.3).

#### CS1008 — a figure uses one id twice

*Refuses.*

**Fix.** Give each node, or each group, its own id.

**Why.** An edge names its ends by id; two boxes with one id make the arrow ambiguous (M6FG.3).

#### CS1009 — a track's feature is outside its sequence

*Refuses.*

**Fix.** Keep each feature within 1 and the sequence's length, and its start at or before its end.

**Why.** Positions are 1-based and inclusive, as biologists count; a feature past the end would be drawn off the ruler (M6FG.3).

#### CS1010 — a track's sequence has letters outside its alphabet

*Refuses.*

**Fix.** Use the alphabet's letters (DNA: ACGTN, RNA: ACGUN, protein: the twenty and X), or change the alphabet.

**Why.** A sequence drawn base by base must be one a reader can check (W5.3's biological validity).

#### CS1011 — a table's row or cell does not match its columns

*Refuses.*

**Fix.** Give each row one cell per column, each of its column's type (an empty cell is null).

**Why.** A table is a checked figure: its cells are what its columns say (M6FG.3).

#### CS1012 — a read is not in the genome, or is in it twice

*Refuses.*

**Fix.** Write each read as a stretch of the genome that occurs once; lengthen a read that matches in two places until it matches in one.

**Why.** read-tiling places each read where it matches (M6DC.1); a read with no place, or two, could only be drawn by guessing.

#### CS1013 — k is not shorter than every read

*Refuses.*

**Fix.** Lower k, or lengthen the read the message names: a read of length L has L - k + 1 k-mers, and a read no longer than k has none to draw.

**Why.** A domain component computes its k-mers from the reads (M6DC.1); a read with none would vanish from the drawing without a word.

#### CS1014 — the highlighted reads do not make one path

*Refuses.*

**Fix.** Highlight reads that a read carries from each k-mer to the next: each step of the path must be an edge, two k-mers that follow each other in some read. Add the read that bridges the gap the message names, or name reads that exist.

**Why.** A kmer-graph spells the sequence a path walks (M6DC.1), and every edge it draws is a step some read takes, so a path is too (#408): k-mers that only overlap, with no read between them, would spell a sequence the figure cannot draw as one path.

#### CS1015 — no k-mer is in two reads

*Refuses.*

**Fix.** Add reads that agree with each other: a path stands where reads share k-mers, and an error shows only against it.

**Why.** graph-artifacts tells a tip or a bubble from the path by how many reads hold each k-mer (M6DC.1); with no k-mer in two reads there is no path to tell them from.

#### CS1016 — more k-mers than a page can draw

*Refuses.*

**Fix.** Use fewer or shorter reads, or a larger k: a graph draws at most 12 k-mers (16 for compare-graphs's two halves together).

**Why.** A figure is read at 390 px on a phone; a larger graph is refused, not shrunk (M6DC.2, W5.3's legibility check).

#### CS1020 — a figure is placed but its file is missing

*Refuses.*

**Fix.** Add figures/<stem>.yaml, or name a figure the folder holds.

**Why.** Every placement draws one file of the node's folder (M6FG.1).

#### CS1021 — a figure file nothing places

*Refuses.*

**Fix.** Place it with `:::{figure} <stem>`, a try question's `figure:`, or an exam stem; or remove the file.

**Why.** A folder holds only what its pages use, so nothing lands unseen by a reviewer (M6FG.1).

#### CS1022 — a figure file or a figure's name is not a stem

*Refuses.*

**Fix.** Name it in lowercase words joined by hyphens: figures/kmer-counts.yaml, `figure: kmer-counts`. `new` is kept for a figure not yet written: choose another name.

**Why.** One spelling for every name keeps placements and files matched (M6FG.1). An AI proposal for a figure not yet written targets `figure/new`, so no figure may be named `new` (#579).

#### CS1023 — a figure file cannot be read, or reads two ways

*Refuses.*

**Fix.** Write the file as a mapping: component, alt, data and, optionally, source; each key once, with no alias and no explicit tag (`!!int`). Quote a value such as `on`, `012` or `1e3`: "on". Write a tab or a control character as an escape inside double quotes: "a\tb".

**Why.** A figure file holds one figure; anything else cannot be read (M6FG.1). The server reads it as YAML 1.1 and the browser as YAML 1.2, which read some plain values apart (`on` is true or the word, `1e3` the word or 1000), so such a value is refused on both sides and a file that passes has one reading (M6CO.3).

#### CS1024 — a figure has no alt text, or too long a one

*Refuses.*

**Fix.** Say the type of figure, what it shows and its takeaway, in at most 300 characters.

**Why.** A reader who cannot see the figure reads its alt text instead; it also stands in when the browser cannot draw it (W4.2, M6FG.4).

#### CS1025 — a figure file has a key it does not take

*Refuses.*

**Fix.** Keep component, alt, data and source; remove the rest.

**Why.** A figure file is closed, as its data is: nothing unread is kept (M6FG.1).

#### CS1026 — a figure's source is malformed

*Refuses.*

**Fix.** Write source as a mapping with a title, and a url that is an https:// link if there is one.

**Why.** A figure is ours by default; a source names where its data came from, and a reader can follow it (M6FG.1).

#### CS1027 — a figure file is over 64 KB

*Refuses.*

**Fix.** Trim the data; a figure is a drawing, not a dataset.

**Why.** A figure is data written by a person or a model, read on every page that shows it (M6FG.1).

#### CS1028 — a figure's task is not one its component has, or its fields do not fit

*Refuses.*

**Fix.** Name a task the component offers (kmer-graph: trace; graph-artifacts: pick) and give it the fields it takes: a trace its spells, a pick its artifact, tip or bubble. Most components have no task: remove interact from their files.

**Why.** A figure that asks a question names what the learner does with it (M6.6b spec, M6FA.1); the component computes the right answer from the task and the data, so a task it does not know has no answer to compute.

#### CS1029 — a figure with a task is placed where nothing answers it

*Refuses.*

**Fix.** Use it only as a figure question's figure (a try's `figure:` with `kind: figure`, or the one figure in a figure question's stem), or remove its task in the composer. To show the same drawing elsewhere, make a second figure without the task.

**Why.** A figure with a task asks the learner to work it (M6.6b spec, M6FA.1); on the page, above a question of another kind, or as an option, nothing would take the answer.

#### CS1030 — what a trace spells is not one walk of the graph

*Refuses.*

**Fix.** Spell a sequence whose k-mers are each in the graph, once, each step one a read takes, and at least k + 1 letters long; or add the read the message names.

**Why.** A trace's right answer is the walk of k-mers that spells it (M6FA.2), so it must be one the figure draws: every edge drawn is a step a read takes (#408), and a learner picks each k-mer once.

#### CS1031 — a trace on a figure that highlights its path

*Refuses.*

**Fix.** Set highlight to none or branches: a figure asked as a trace must not draw its answer.

**Why.** Asked, a figure gives nothing away (M6FA.4); a highlighted path is the answer to a trace.

#### CS1032 — a pick of a kind of run the figure does not have

*Refuses.*

**Fix.** Add a read that makes a tip or a bubble of that kind, or pick the other kind.

**Why.** A pick's right answers are the k-mers of every run of its kind (M6FA.2); with none, the question has no right answer.

### CS1100–CS1199 · problems

#### CS1101 — a problem's params do not fit its kit

*Refuses.*

**Fix.** Give the kit's params within its bounds: the message names the param and what it takes (the kit's schema in code-problems' schemas/).

**Why.** A problem's dataset is generated from its params (M6.7 spec, M6PR.1); params outside the kit's bounds could make no dataset, or a wrong one. The sample's params are held to the same schema.

#### CS1102 — a problem's dataset would be larger than its kit allows

*Refuses.*

**Fix.** Ask for fewer reads: a smaller genome, a lower coverage, or longer reads.

**Why.** The size is worked out from the params before anything is generated (M6PR.4), so a save, a build and CI agree, and nothing runs that could run away.

#### CS1103 — a problem's kit refuses its own answer

*Refuses.*

**Fix.** This is the kit's fault, not the file's: report it; the kit needs fixing before the problem can be used.

**Why.** Every learner's answer is checked against the one the kit computes (M6PR.4); a kit that refuses its own answer would refuse every right one.

#### CS1104 — a mistake a problem maps is not caught as itself

*Refuses.*

**Fix.** Map only mistakes the kit catches for these params, or change the params so the mistake can happen.

**Why.** A mapped mistake shows its misconception callout (M6PR.3); the self-test makes it on purpose for every seed, so a learner who makes it is answered.

#### CS1105 — a problem's answers are alike between learners

*Refuses.*

**Fix.** Widen the params: a larger k, or a genome length drawn from a wider range, so most seeds answer differently.

**Why.** A dataset of one's own makes an answer worth nothing to anyone else (the first spec's §5.1.1); at least 18 of 20 seeds must answer differently (M6PR.4).

#### CS1106 — a problem names no kit

*Refuses.*

**Fix.** Name a kit code-problems has: de-bruijn-edges or count-kmers.

**Why.** A problem's dataset, answer and checks come from its kit (M6.7 spec, M6PR.1); there is no per-problem code.

#### CS1107 — a problem file is not as written

*Refuses.*

**Fix.** Keep to the problem's keys (title, rung, statement, given, return, kit, params, sample, hints, mistakes, rationale), each of its kind; a rung is 1 to 4; one to three hints.

**Why.** A problem is read as data (M6PR.3); a key the format does not have, or one missing, would not reach a learner as the author meant.

#### CS1108 — a problem and its block are not together

*Refuses.*

**Fix.** Place the problem with one :::{problem} block, which holds nothing, beside problem.yaml; or remove both.

**Why.** The block says where the problem sits on the page and the file what it is (M6PR.3); either alone is half a problem.

#### CS1109 — the body places the problem twice

*Refuses.*

**Fix.** Keep one :::{problem} block.

**Why.** A node has one problem, its proof (M6PR.3).

#### CS1110 — a problem's mistake names no callout, or a mistake its kit does not catch

*Refuses.*

**Fix.** Map only mistakes the kit names, each to the title of a misconception callout in the body.

**Why.** A wrong answer with a mapped mistake shows that callout, where a step back starts (M6PR.3, T6.1).

#### CS1111 — a problem's hint holds the sample's answer

*Refuses.*

**Fix.** Rewrite the hint so the learner still works the answer out.

**Why.** A hint leaves work for the learner (T6.2); the sample's answer in a hint gives it away.

### CS1200–CS1299 · provenance

#### CS1200 — invalid provenance JSON

*Refuses.*

**Fix.** Use JSON without duplicate keys or non-finite numbers.

**Why.** Public provenance is validated and bound to its content; it must not invent authorship (M5D.5).

#### CS1201 — invalid public provenance format

*Refuses.*

**Fix.** Use version 1 and only the public receipt fields; keep private draft evidence in Studio.

**Why.** Public provenance is validated and bound to its content; it must not invent authorship (M5D.5).

#### CS1202 — provenance does not match its content

*Refuses.*

**Fix.** Update the receipt binding with the content edit, or remove the stale origin.

**Why.** Public provenance is validated and bound to its content; it must not invent authorship (M5D.5).

#### CS1203 — invalid receipt or source reference

*Refuses.*

**Fix.** Reference an existing receipt UUID and a valid source hash.

**Why.** Public provenance is validated and bound to its content; it must not invent authorship (M5D.5).

## CW — code-weaver: routes and search

### CW0001–CW0099 · routes

#### CW0001 — two topics have one id

*Refuses.*

**Fix.** Give each topic its own id; validated content never has two.

**Why.** The weaver checks its graph when it is built, so a weave never fails for the graph's own reasons (M2P1.3).

#### CW0002 — a topic's region is not in the order

*Refuses.*

**Fix.** Add the region to the order the graph is built with.

**Why.** Stops are ordered by region, so every region has a place in the order (M2P1.4).

#### CW0003 — a topic's level is not in the order

*Refuses.*

**Fix.** Add the level to the order the graph is built with.

**Why.** A route reports its level span from the level order (M2P2.4).

#### CW0004 — a topic needs one the graph does not have

*Refuses.*

**Fix.** Add the needed topic, or remove the need.

**Why.** A route walks needs back from its goals; a need to nothing has nowhere to go (M2P1.3).

#### CW0005 — the graph's needs form a cycle

*Refuses.*

**Fix.** Remove the need that closes the ring.

**Why.** A route orders each stop after what it needs; a cycle has no order (invariant 2, M2P1.3).

#### CW0006 — a goal is not in the graph

*Refuses.*

**Fix.** Use a node id the content has; code-weaver find suggests them.

**Why.** An unknown goal is a bad request, not a bad graph, so it is reported apart from the graph's own problems (M2P1.3).

#### CW0007 — the content has problems

*Refuses.*

**Fix.** Run code-schema validate on the folder and fix what it reports.

**Why.** The weaver weaves only content that validates (M2 part 3).

#### CW0008 — the content root is not a folder

*Refuses.*

**Fix.** Pass the folder that holds the node folders and regions.yaml.

**Why.** The route and find commands read a whole content folder (M2 part 3).

### CW0100–CW0199 · find

#### CW0101 — a search has no words

*Refuses.*

**Fix.** Give at least one word to search for.

**Why.** Search ranks topics by the words typed; with none there is nothing to rank (M3P2.3).

## CA — the API

### CA0001–CA0099 · index

#### CA0001 — nothing has been indexed

*Refuses.*

**Fix.** Run manage.py rebuild_index with a content folder, or wait for the worker to index one.

**Why.** The API answers from the index, and says so plainly with 503 before any build was applied, rather than answering as if the content were empty (M1P6.4).

#### CA0002 — a node is not in the index

*Refuses.*

**Fix.** Check the id; the node may have been removed or renamed since the link was made.

**Why.** An id not in the index is a normal case — links outlive renames — so it is a 404 with a sentence, not an error (M1P6.4).

#### CA0003 — a search has no words

*Refuses.*

**Fix.** Send q= with at least one word.

**Why.** Search ranks topics by the words given (M3P2.4).

#### CA0004 — no content root was given

*Refuses.*

**Fix.** Pass --root, or set CODE_CONTENT_ROOT.

**Why.** rebuild_index has no default folder, so it never quietly indexes the wrong one (M1P6.2).

#### CA0005 — the content root is not a folder

*Refuses.*

**Fix.** Pass the folder that holds the node folders and regions.yaml.

**Why.** rebuild_index reads a whole content folder (M1P6.2).

#### CA0006 — the content has problems, so nothing was applied

*Refuses.*

**Fix.** Fix the problems listed after this line — each has its own code — and rebuild.

**Why.** A rebuild is all or nothing: content with any problem changes nothing, so a route is never silently shortened by a skipped node (M1P5.2).

#### CA0007 — the content source could not be read

*Refuses.*

**Fix.** Check the GitHub App's settings and GitHub's status, then run the command again.

**Why.** rebuild_index follows the configured source; when it is main on GitHub and GitHub cannot be reached, nothing could start, which is exit 2, not a refused build (M4F.2).

#### CA0008 — a node has no image of that name

*Refuses.*

**Fix.** Use a file name from the node's images.

**Why.** A node's images are served by the names its record gives them (M6.3 spec, M6IM.3).

#### CA0009 — a node has no problem

*Refuses.*

**Fix.** Ask for the problem of a node whose page shows one.

**Why.** Only a node with a problem.yaml has a dataset and an answer (M6.8a spec, M6LP.3).

#### CA0010 — the problem changed since your dataset was made

*Refuses.*

**Fix.** Reload the page and download your dataset again, then solve that one.

**Why.** A dataset is made from the problem's version: its text and its kit (M6LP.2). An answer to an older version can't be checked against today's, so it is refused, never marked wrong.

#### CA0011 — a seed is not a whole number below 2**64

*Refuses.*

**Fix.** Send the seed as decimal digits, as the page does.

**Why.** A seed travels as a string of digits, since a JSON number past 2**53 loses digits in JavaScript (M6LP.1).

#### CA0012 — an answer is over 1 MB

*Refuses.*

**Fix.** Send only the answer the Return line asks for.

**Why.** The largest problem's answer is about 660 KB, so 1 MB holds any right answer (M6LP.4).

#### CA0013 — a request's body is not what the route takes

*Refuses.*

**Fix.** Send the fields the route's schema names, each of its type; the sentence names the first that is not.

**Why.** The content format's classes are the API's schema (one-representation spec, N4), so a body is read as one of them or refused whole, before any step runs.

### CA0100–CA0199 · accounts

#### CA0101 — a Studio route was asked by nobody signed in

*Refuses.*

**Fix.** Sign in, by email and password or GitHub; an operator adds people, or anyone signs up where that is open.

**Why.** Studio is for the team, and the team signs in (M4.3 spec, M4A.4). Learner routes need no account and never answer this.

#### CA0102 — a Studio route needs a higher role

*Refuses.*

**Fix.** Ask an operator for the role the route names.

**Why.** Roles rank author < reviewer < operator, and each Studio route names the lowest role that may use it (W7.1; M4.3 spec, M4A.1, M4A.4).

#### CA0103 — no invite has this link, or no pending invite has this id

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Check the link was copied whole, or ask an operator for a new invite.

**Why.** An invite is found by its token's hash; a link that matches none is not an invite (M4A.2).

#### CA0104 — the invite has expired

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Ask an operator for a new invite.

**Why.** An invite lasts seven days, so a link left in a mailbox does not open sign-up forever (M4A.2).

#### CA0105 — the invite was withdrawn

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Ask an operator for a new invite.

**Why.** An operator revoked it, or a newer invite to the same address replaced it (M4A.2).

#### CA0106 — the invite has been used

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Sign in with the account it made; an invite opens one sign-up.

**Why.** An invite is single-use, so a forwarded link cannot make a second account (M4A.2).

#### CA0107 — an address being added already has an account

*Refuses.*

**Fix.** Change that account on the People page: its role, a new password link, or Reactivate. To start afresh for a new holder of the address, remove it first.

**Why.** One address is one account, so whoever is given an address later must never fall into the account of the person before (self-hosting part 5, A1, A8).

#### CA0108 — the change would leave the site without an operator who can sign in

*Refuses.*

**Fix.** Make another person an operator, wait until they have set a password, then change this one.

**Why.** Only an operator adds people and changes roles. One who has never set a password is no help: their link stops working with the operator who made it. `manage.py changepassword` rescues a site (self-hosting part 5, A6, A8).

#### CA0109 — no account has this id, or it was removed

*Refuses.*

**Fix.** Use a public id from the People page.

**Why.** Accounts are named by their public id, never the database's key (M4A.1), and a removed one is found by no action (self-hosting part 5, A7).

#### CA0110 — accepting an invite needs the CSRF token

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Accept the invite from Code's own page, which sends the token from its csrftoken cookie.

**Why.** Accepting changes the session, so a third-party page must not be able to do it on a visitor's behalf (#163).

#### CA0111 — accepting an invite needs a signed-in account

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Sign in, or create an account, with the address the invite was sent to, then accept.

**Why.** An invite grants its role to an account (M8.1 D3); it no longer creates one.

#### CA0112 — the invite is for another address

*Refuses.*

**Retired** 2026-12-30 — invites went; an operator adds people (self-hosting part 5, A1)

**Fix.** Sign out, then sign in or create an account with the address the invite was sent to.

**Why.** Only the account that verified the invite's address may take its role (M8.1 D3), so a forwarded link grants nothing.

#### CA0113 — deleting an account needs a recent sign-in

*Refuses.*

**Fix.** Sign in again with your password, then delete the account within a few minutes.

**Why.** Deleting cannot be undone (M8.1 D4), so a session left open on a shared computer must not be enough to do it.

#### CA0114 — confirming 13 or older needs the CSRF token

*Refuses.*

**Fix.** Tick the box on Code's own sign-up page, which sends the token from its csrftoken cookie.

**Why.** The confirmation is kept in the session until GitHub's sign-up reads it (M8.1 D2), so a third-party page must not be able to set it on a visitor's behalf.

#### CA0115 — an evidence batch is too long or holds an entry that is not evidence

*Refuses.*

**Fix.** Send at most 100 entries, each an object with a UUID for its `id` and no longer than 16 KB; the detail names the first entry refused. Nothing in the batch was kept.

**Why.** The server keeps an answer whatever its kind or version, and hands it back as written: only the browser reads one (self-hosting part 2, A4). What is refused is no answer at all.

#### CA0116 — an account sent more than 60 evidence batches in a minute

*Refuses.*

**Fix.** Wait a minute and send again; the browser keeps what it has not sent.

**Why.** The browser sends a batch two seconds after the last answer, when the page is hidden and at sign-in (M8.2 D5), far fewer than 60 a minute; more is a loop or a script.

#### CA0117 — a browser sent or asked for the evidence of an account that is not the one signed in

*Refuses.*

**Fix.** Reload the page: someone else signed in from another tab. The entries stay in the browser, unsent, until their own account signs in there again.

**Why.** Tabs share one session cookie, so a tab left open still shows the person who was signed in before. Every send and fetch names its account, and one that differs from the session's is refused, or one person's answers would be stored under another's name.

#### CA0118 — a site that shows published lessons was asked to write one

*Refuses.*

**Fix.** Write it on the site where lessons are written. To write on this one, give it the GitHub App or a content folder instead of CODE_CONTENT_PACKAGES.

**Why.** What such a site shows comes whole, as a published version, so a lesson written there could never be landed. Its Studio keeps tracks, models and people (self-hosting part 4, P9).

#### CA0119 — an account whose address was never verified can only be removed or added over

*Refuses.*

**Fix.** Add the person on the People page, which replaces the account, or remove it.

**Why.** Someone signed up with the address and never proved it is theirs. A role or a password link would hand the account to whoever claimed it (self-hosting part 5, A7).

#### CA0120 — a deactivated account gets no password link

*Refuses.*

**Fix.** Reactivate the account, then make the link.

**Why.** Nobody can sign in to a deactivated account, so its link would open nothing (self-hosting part 5, A8).

#### CA0121 — an operator cannot deactivate or remove their own account on the People page

*Refuses.*

**Fix.** Delete your account from your Account page, or ask another operator.

**Why.** Stopping yourself by a slip would be hard to undo; deleting your own account asks you to sign in again first (self-hosting part 5, A8).

#### CA0122 — the site was restored from a backup and is not open yet

*Refuses.*

**Fix.** Whoever runs the site checks its people and opens it, on the server: `./site open`.

**Why.** A backup brings back an older list of people, so a restored site answers nobody and sends nothing until someone has looked at the list (self-hosting part 8, B8, B9).

#### CA0123 — no setting has this name

*Refuses.*

**Fix.** Reload the Settings page and change it there.

**Why.** Each setting is declared once, and the page draws only those (settings 1, S1).

#### CA0124 — a setting that .env sets

*Refuses.*

**Fix.** Change the variable the message names, or remove it to use the page.

**Why.** A variable wins over the page, so a site set up by files stays as its files say (settings 1, S3).

#### CA0125 — a value a setting cannot hold

*Refuses.*

**Fix.** Enter a value like the one the message describes.

**Why.** A setting is checked before it is kept, so nothing else has to (settings 1, S1).

#### CA0126 — the mail server did not take a test message

*Refuses.*

**Fix.** Read what it answered, correct the mail settings, and send the test again.

**Why.** A sign-up code or a password link that never arrives looks like the site's fault, so mail is tried where it is set (settings 2, P3).

### CA0200–CA0299 · drafts

#### CA0201 — no draft, or no open draft, has this id

*Refuses.*

**Fix.** Use a draft id from the list of open drafts.

**Why.** Drafts are named by their public id (M4.4 spec, M4W.1); a discarded draft cannot be changed.

#### CA0202 — the node already has a draft, open or under review

*Refuses.*

**Fix.** Edit that draft; if it is submitted, withdraw it first, and if approved, an operator sends it back. Or have a contributor or an operator discard it.

**Why.** One live draft per node — open, submitted or approved — held by the database, so versions of a node are worked on in one place (M4W.1; M4.5 spec, M4R.3).

#### CA0203 — the save was based on a revision that is no longer the latest

*Refuses.*

**Fix.** Reload the draft, then make the change again on its latest revision.

**Why.** Each save names the revision it was based on, so nobody's save silently overwrites another's (optimistic concurrency, M4W.0, M4W.1).

#### CA0204 — the index has no node with this id

*Refuses.*

**Fix.** Open it as a new node, with its first fields.

**Why.** A draft of an existing node starts from the index (M4W.2).

#### CA0205 — the edit does not apply to this node

*Refuses.*

**Fix.** Read the draft again: the position or question the edit names is not there.

**Why.** Some edits cannot be said by a file — a block position out of range, a try block without its question, an exam question that is not in the pool — and are refused before the files are written (M4.4 spec, M4W.3).

#### CA0206 — only a contributor or an operator may discard a draft

*Refuses.*

**Fix.** Ask someone who saved the draft, or an operator.

**Why.** Discarding ends shared work, so it is for those who did it, or an operator (M4W.1).

#### CA0207 — a new node's id is already a node

*Refuses.*

**Fix.** Open a draft of that node instead, or choose another id.

**Why.** A new node's id must be new; ids are unique across the content (M1P3.2).

#### CA0208 — the save's files would not validate

*Refuses.*

**Fix.** Fix each listed problem; each is code-schema's own, with its file and line.

**Why.** Every save is checked by code-schema as CI checks the content repository, and a save with an error stores nothing (M4W.3).

#### CA0209 — no revision has this number

*Refuses.*

**Fix.** Use a number from the draft's history.

**Why.** Revisions are numbered from 1 within their draft (M4W.1).

#### CA0210 — the save's files would read back as something else than was sent

*Refuses.*

**Fix.** Keep a title on one line, and keep ::: lines out of a block's text.

**Why.** A save is stored only if its files read back as exactly the node the edit made, so a draft never holds other than what its author sent (M4.4 spec, M4W.3; #174).

#### CA0211 — the draft is not in the state this step needs

*Refuses.*

**Fix.** Read the draft's state: submit an open draft, approve or send back a submitted one, send back an approved one. An edit or a discard needs the draft open: withdraw it first.

**Why.** A submitted draft is frozen, so what is reviewed is exactly one revision, and an approved one is what lands (M4.5 spec, M4R.3).

#### CA0212 — the checklist does not pass

*Refuses.*

**Fix.** Make each failed item the answer lists pass, then submit or approve again.

**Why.** M4's bar — it verifies clean, a level, a resource, four exam questions — is checked at submit and again at approve, since a rebuild between the two can change it (M4R.3).

#### CA0213 — a contributor decides their own draft

*Refuses.*

**Fix.** Ask a reviewer who did not save the draft, or an operator, to decide it.

**Why.** Nobody approves what they drafted (invariant 5); an operator alone may, with a reason, so a team of one can still land content (M4R.2).

#### CA0214 — a reason is missing where one is required

*Refuses.*

**Fix.** Say why in a sentence.

**Why.** A send back from approval and a self-approval are read later, by the author and in the landing pull request, so each carries its reason (M4R.3).

#### CA0215 — questions are unanswered at approval

*Refuses.*

**Retired** 2026-10-14 — approving needs every key approved, and a question is approved only once answered; CA0222 says it (M4.9a spec, M4V.2)

**Fix.** Answer each question the message names, then approve.

**Why.** Answering the node's own questions before approving is S6's defence against rubber-stamping (first spec, §5.5; M4R.1).

#### CA0216 — the named revision is not the one submitted

*Refuses.*

**Fix.** Reload the draft and review the revision now submitted.

**Why.** Nobody approves or rejects a revision they did not see; the call names the one it acts on (M4R.3).

#### CA0217 — the submitted revision asks no question with this id

*Refuses.*

**Fix.** Use a question id from the review.

**Why.** A reviewer answers the questions of the revision under review, by id (M4R.4).

#### CA0218 — an answer is of the wrong kind

*Refuses.*

**Fix.** Give an option's index for a choice, a finite number for a number question.

**Why.** Answers are graded by the web app's rule, in code_schema.grading, which takes nothing else (M4R.4).

#### CA0219 — a review key the submitted revision does not have

*Refuses.*

**Fix.** Reload the review and use the keys it lists.

**Why.** A verdict is on one key of the submitted revision — node, block/<n>, try/<id>, resource/<n>, exam/<id> — and a list is all or nothing (M4.9a spec, M4V.1–M4V.2).

#### CA0220 — a question is approved before it is answered

*Refuses.*

**Fix.** Answer the question the message names, then approve it.

**Why.** The reviewer answers the node's own questions before approving them, S6's defence against rubber-stamping (M4R.1, M4V.2). A wrong answer counts, never blocks.

#### CA0221 — a changes verdict has no note

*Refuses.*

**Fix.** Say what to change; the author reads it beside the block.

**Why.** A request is only useful if it says what to change (M4.9a spec, M4V.2).

#### CA0222 — approving the draft with keys not approved

*Refuses.*

**Fix.** Approve each key the message names, or send the draft back with your requests.

**Why.** The draft is approved once every block, resource and question is, by the same reviewer (M4.9a spec, M4V.2).

#### CA0223 — a send back from review with nothing to say

*Refuses.*

**Fix.** Request a change on a block, or say why in a sentence.

**Why.** The author reads why their draft came back: the reviewer's requests, a note, or both (M4.9a spec, M4V.2).

#### CA0224 — a link to a draft that has not landed

*Warns; never blocks.*

**Fix.** Nothing to fix here: the node lands with that draft, in the same landing, or after it.

**Why.** A link may name a live draft, so linked new nodes are written side by side and each goes to review when it is done; the warning shows the node leans on work not yet landed (M6.1 spec, M6LD.1).

#### CA0225 — a draft has no image of that name

*Refuses.*

**Fix.** Use a file name from the draft's images.

**Why.** Studio's preview reads a draft's images by name (M6.3 spec, M6IM.3).

#### CA0226 — Wikimedia Commons gave no image to keep

*Refuses.*

**Fix.** Read the reason: pick a file whose licence is CC0, public domain, CC BY or CC BY-SA, check the link is a Commons file page, or try again if Commons did not answer.

**Why.** An image from Commons comes with the credit Commons itself gives it, and only licences that allow copying are kept (M6.3 spec, M6IM.4).

#### CA0227 — a scored block has no reviewer agreement answer

*Refuses.*

**Fix.** Say whether you agree or disagree with the judge's score before giving your verdict.

**Why.** Each reviewer records their own agreement with a score so later Quality reporting can compare judge and human decisions (M5.3 spec, T8.3).

#### CA0228 — an AI figure proposal came with an edit that does not place a figure

*Refuses.*

**Fix.** Keep a figure proposal with the edit that adds the figure or sets its file: use the composer's Save to the page.

**Why.** A figure proposal's receipt is attached to the figure it made, in the same save (M5); one endpoint takes every edit, so the proposal must come with a figure's (part 7 spec, E4).

#### CA0229 — an uploaded image came with an edit that does not place or record one

*Refuses.*

**Fix.** Send a new image with an add-image edit naming its record, place and caption; a new file for a recorded image with a set-image-record edit.

**Why.** An image's file and its record are saved together, so a file is never kept without the record that credits it (M6.3 spec, M6IM.4; part 7 spec, E4).

#### CA0230 — the draft has no exam question with this id

*Refuses.*

**Fix.** Use an exam question id from the draft's Exam pool.

**Why.** An exam question is named by its id within its draft's pool; its own code keeps it apart from a missing draft (the second audit).

### CA0300–CA0399 · landing

#### CA0301 — landing is not configured

*Refuses.*

**Fix.** Connect GitHub on the Settings page, or in .env with the three CODE_GITHUB_APP variables.

**Why.** Studio lands as a GitHub App; without its settings nothing can be written to the content repository, and the rest of Studio works as before (M4L.4).

#### CA0302 — a draft in the batch is not approved

*Refuses.*

**Fix.** Approve it first, or leave it out of the batch.

**Why.** Only approved drafts land, at the revision that was approved (M4L.3).

#### CA0303 — a draft is already in a landing

*Refuses.*

**Fix.** Wait for that landing, or close it if it failed.

**Why.** A draft is in at most one live landing, so two batches never write the same node and an approval cannot be sent back while it is going out (M4L.3).

#### CA0304 — the batch is empty

*Refuses.*

**Fix.** Pick at least one approved draft.

**Why.** A landing is one commit and one pull request for the drafts picked (M4L.1).

#### CA0305 — the batch does not validate in place

*Refuses.*

**Fix.** Fix the problems, or add the draft its links need to the batch.

**Why.** The batch is checked against the index with every draft standing in for its node before anything leaves Studio, so a related link lands with its partner (M4L.3).

#### CA0306 — the node changed on main since the draft was opened

*Warns; never blocks.*

**Fix.** Send the draft back and redo the edit on the node as it is on main; discard it if the node was removed.

**Why.** Landing the draft as it stands would undo the change on main; it is left out of the batch and the rest land (M4L.3).

#### CA0307 — a new node's name is taken on main

*Warns; never blocks.*

**Fix.** Pick another id, or discard the draft.

**Why.** A new node may not take the name a node on main has or had; it is left out of the batch (M4L.3).

#### CA0308 — the draft's starting index records no commit

*Warns; never blocks.*

**Retired** 2026-12-30 — a draft keeps its node's digest, so no commit is looked for (self-hosting part 3, I6)

**Fix.** Rebuild the index from a content commit (M4.7 records it), then land again.

**Why.** Without the commit a draft started from, a change on main since then cannot be found, so the draft is left out rather than guessed (M4L.3).

#### CA0309 — this landing cannot be closed

*Refuses.*

**Fix.** Leave an open landing: it merges or fails by itself.

**Why.** Closing gives up a landing's pull request and frees its drafts; a pending or open one is still on its way (M4L.3), unless its repository is not connected any more (settings 1, S9).

#### CA0310 — no landing has this id

*Refuses.*

**Fix.** Use a landing id from the list.

**Why.** Landings are named by their public id (M4L.5).

#### CA0311 — GitHub did not complete a step

*Refuses.*

**Fix.** Try again; the reason says what GitHub answered.

**Why.** Every GitHub call has a timeout, and a failure is reported in words, never as a server error (M4L.4).

#### CA0312 — a batch without a draft it links to

*Refuses.*

**Fix.** Tick the draft the message names, or land this one after it is approved or after its landing merges.

**Why.** A new node a batch links to must land with it, or the content repository's check refuses the pull request; Studio says which draft to add and never adds it for you (M6.1 spec, M6LD.3).

#### CA0313 — GitHub does not know this App, key or repository

*Refuses.*

**Fix.** Take the App ID and a private key from the same App's page on GitHub.

**Why.** A key GitHub refuses is not kept (settings 1, S7).

#### CA0314 — a new GitHub App this session did not ask for

*Refuses.*

**Fix.** Press Create on the Settings page again, and finish on GitHub within an hour.

**Why.** The answer from GitHub is taken only by who asked, or a link could plant another's App (settings 1, S8).

#### CA0315 — the GitHub App is set in .env

*Refuses.*

**Fix.** Change it there, or remove its three variables to use the page.

**Why.** A variable wins over the page (settings 1, S3).

#### CA0316 — the GitHub App cannot change under a landing

*Refuses.*

**Fix.** Wait until the landing has merged, or close it on the Land page.

**Why.** A landing's branch and pull request are in the repository it began in (settings 1, S9).

#### CA0317 — a new GitHub App while one works

*Refuses.*

**Fix.** Disconnect the App on the Settings page first.

**Why.** A new App is not installed yet, so landing would stop as soon as it was made (settings 1, S8).

### CA0400–CA0499 · ai

#### CA0400 — no model for this call site

*Refuses.*

**Fix.** Add a connection on the AI page, or choose a model for the site; with none, Code calls no model and every page still works.

**Why.** A call site resolves to a model through its setting or the default (M5.1 spec, M5G.3). With no connection, or one that was removed, there is none. A key that is not a call site is CA0413.

#### CA0401 — a model the ChatGPT plan does not answer

*Refuses.*

**Fix.** Choose a chatgpt/… model for a site on the ChatGPT plan's connection.

**Why.** Any other provider would be sent with no key, and LiteLLM fills one from the host (#453); a model not written as provider/model is CA0414 (the second audit).

#### CA0402 — a kept key that cannot be read

*Refuses.*

**Fix.** Enter the connection's key again on the AI page.

**Why.** Keys are kept encrypted with a key of the site's own (M5G.3; settings 1, S4). When that one changes, as after a restore on another server, what it sealed is lost.

#### CA0403 — no ChatGPT sign-in

*Refuses.*

**Fix.** Sign in with ChatGPT on the AI page, and approve the code within 15 minutes.

**Why.** A ChatGPT plan answers only with a token: none was made, the code was not approved in time, or its refresh failed (M5G.4). Code refuses rather than let LiteLLM sign in inside a call.

#### CA0404 — a call site reached its cap

*Refuses.*

**Fix.** Wait for tomorrow (UTC), or raise the site's cap on the AI page.

**Why.** Each call site has a cap in calls a day, counted from the call record (M5G.5).

#### CA0405 — the provider refused the call

*Refuses.*

**Fix.** Read the provider's words; check the connection with Test.

**Why.** The provider answered with an error: a bad key, a model it does not serve, a limit, or it could not be reached (M5G.1).

#### CA0406 — a reply not in the shape asked for

*Refuses.*

**Fix.** Try again; if it repeats, the site's prompt or model needs a look.

**Why.** A caller can ask for a reply of a given shape; a reply that does not fit is refused, never repaired (M5G.1).

#### CA0407 — a setting locked by .env

*Refuses.*

**Fix.** Change it in .env and restart, or remove it there to set it on the AI page.

**Why.** .env's model, key and endpoint win over the page (M5G.3), as in Labs: a lock, not a seed.

#### CA0408 — a judge setting is outside its allowed range

*Refuses.*

**Fix.** Set the minimum score from 1 to 5 and the redraft limit from 0 to 3.

**Why.** The judge's threshold and redraft count are bounded operator settings, so one proposal can only trigger a small, predictable number of calls (M5.3 spec).

#### CA0409 — a goal query is too long

*Refuses.*

**Fix.** Shorten the goal to 240 characters or fewer.

**Why.** Goal suggestions send the learner's words to a model, so the request has a small fixed input bound (M5.4 spec).

#### CA0410 — an assistant turn is already running or the session is bounded

*Refuses.*

**Fix.** Wait for the current turn, use a new request id for a new message, or start a new conversation after 20 turns.

**Why.** Author conversations have idempotent turns, one in-flight response, and a 20-turn limit so the assistant cannot create an unbounded call chain (M5.5 spec).

#### CA0411 — the draft has no proposal with this id

*Refuses.*

**Fix.** Use a proposal id from the draft's proposals; a discarded or accepted one is still named.

**Why.** A proposal is named by its public id within its draft (M5.2); its own code keeps it apart from a missing draft (the second audit).

#### CA0412 — no assistant session of yours has this id

*Refuses.*

**Fix.** Open the session from your list of conversations, or start a new one.

**Why.** A session is found only by its owner (M5.5), so another author's reads as missing; its own code keeps it apart from a missing draft (the second audit).

#### CA0413 — no call site has this key

*Refuses.*

**Fix.** Choose one of the call sites the AI page lists.

**Why.** The call sites are declared (invariant 7); a site that is not one is refused with its own code, apart from a site with no model (CA0400) (the second audit).

#### CA0414 — a model not in provider/model form

*Refuses.*

**Fix.** Write the model as provider/model, as LiteLLM names it, such as openai/gpt-6.1 or ollama_chat/qwen2.5:7b.

**Why.** A hosted provider lists no models, so its model is typed; LiteLLM routes by the provider before the slash (M5G.3).

#### CA0415 — no connection has this id

*Refuses.*

**Fix.** Reload the AI page: the connection may have been removed.

**Why.** A connection is found by its id; one that is not there is refused with its own code and sentence, as every refusal is (the second audit).

### CA0500–CA0599 · drafting

#### CA0500 — unsupported drafting target or operation

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0501 — invalid drafting source or candidate reference

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0502 — invalid proposed content

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0503 — unresolved human-edit conflicts

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0504 — missing or ambiguous AI baseline

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0505 — drafting interrupted

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0506 — figure working copy changed

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0507 — invalid proposal transition

*Refuses.*

**Fix.** Read the drafting panel, resolve the indicated problem, and ask again or keep editing by hand.

**Why.** AI proposes an exact-revision validated edit; a failure never replaces human work (M5D.1–M5D.6).

#### CA0508 — prompt version unavailable

*Refuses.*

**Fix.** The prompt a call site sends is missing from the installation: reinstall Code, or report it. A drafting request can be asked again, or the work done by hand.

**Why.** Every call site's prompt is read by its id from ai/prompts (the second audit's part 3): drafting, the assistant, goal suggestions, grouping, skeletons and connecting text. The code kept its number from drafting, where it was first met; a failure never replaces human work.

### CA0600–CA0699 · requests

#### CA0600 — a request operation is invalid or conflicts with its current state

*Refuses.*

**Fix.** Reload the request, check its state and required decision fields, and try again.

**Why.** Human triage is version checked and each transition records its actor and reason (M7).

#### CA0601 — too many anonymous requests

*Refuses.*

**Fix.** Wait until the next intake window before submitting another request.

**Why.** Anonymous intake has a per-client and site-wide hourly bound to keep the queue usable.

#### CA0602 — connecting text is unavailable or no longer matches the current route

*Refuses.*

**Fix.** Continue with the deterministic route; refresh its text or ask a reviewer to inspect it.

**Why.** Optional model text is bound to the woven route and claims. It cannot change a route or reuse approvals after the underlying graph changes (M7.4).

#### CA0603 — a skeleton import or mapping cannot proceed

*Refuses.*

**Fix.** Check the allowed source, proposal references, current mapping version and human review note.

**Why.** Outlines propose bounded stubs and links; only a person maps them into Requests, and no imported proposal bypasses normal content review (M7.6).

#### CA0604 — a route goal is no longer in the index

*Refuses.*

**Fix.** Refresh the route from the goals the index still holds.

**Why.** A bundle is keyed by its goals; one that left the index cannot be woven again. Its own code keeps it apart from a missing bundle (the second audit).

#### CA0605 — request grouping is unavailable

*Warns; never blocks.*

**Fix.** Triage the request by hand, or ask for grouping again; grouping only suggests.

**Why.** Grouping asks a model for duplicate suggestions (M7); when it cannot run, the request is triaged as it is. It had borrowed a drafting code and a decision's code (the second audit).
