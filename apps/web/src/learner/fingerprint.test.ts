import { describe, expect, it } from "vitest";
import cases from "../../../../tests/fixtures/evidence-fingerprints.json";
import { fingerprint } from "./fingerprint";

describe("fingerprint, as Postgres works it out", () => {
  for (const one of cases.cases) {
    it(one.name, () => expect(fingerprint(one.ids)).toBe(one.fingerprint));
  }
});
