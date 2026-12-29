// The evidence entry's shared cases (N5): the server's schema accepts each entry this writes
// (apps/api/tests/test_shared_cases.py).
import { describe, expect, it } from "vitest";
import cases from "../../../../tests/fixtures/evidence-entries.json";
import { type Event, entryOf } from "./log";

describe("entryOf, as the server takes an entry", () => {
  for (const one of cases.cases) {
    it(one.name, () => {
      expect(entryOf(one.node, one.event as Event, new Date(cases.at), cases.id)).toEqual(
        one.entry,
      );
    });
  }
});
