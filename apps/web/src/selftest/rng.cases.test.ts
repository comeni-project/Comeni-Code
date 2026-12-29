// splitmix64's shared cases (N5): code_problems.Rng reads the same file, so a self-test put
// together from a seed is the one the server would draw.
import { describe, expect, it } from "vitest";
import cases from "../../../../tests/fixtures/rng-cases.json";
import { Rng } from "./rng";

describe("Rng, as code_problems.Rng draws", () => {
  for (const one of cases.cases) {
    it(`seed ${one.seed}, below ${one.n}`, () => {
      const drawn = new Rng(one.seed);
      expect(one.draws.map(() => drawn.below(one.n))).toEqual(one.draws);
    });
  }
});
