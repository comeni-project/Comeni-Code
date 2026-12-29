// An uploaded image's name, shared (N5): the server's images.NAME accepts each name this gives
// (apps/api/tests/test_shared_cases.py).
import { describe, expect, it } from "vitest";
import cases from "../../../../../tests/fixtures/image-names.json";
import { nameFor } from "./ImageAdder";

describe("nameFor, as the server takes a name", () => {
  for (const one of cases.cases) {
    it(one.original, () => expect(nameFor(one.original, one.type)).toBe(one.name));
  }
});
