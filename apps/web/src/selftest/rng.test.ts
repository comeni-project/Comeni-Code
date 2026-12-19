import { describe, expect, it } from "vitest";
import { Rng } from "./rng";

describe("Rng", () => {
  it("draws what code_problems.Rng draws", () => {
    const rng = new Rng("7");
    expect(Array.from({ length: 8 }, () => rng.below(10))).toEqual([7, 4, 6, 3, 4, 5, 8, 2]);
    expect(Array.from({ length: 4 }, () => rng.below(1000))).toEqual([985, 425, 83, 516]);
    const last = new Rng("18446744073709551615");
    expect(Array.from({ length: 3 }, () => last.below(1000000))).toEqual([443936, 888969, 417001]);
  });

  it("shuffles the same way from the same seed, and loses nothing", () => {
    const list = [1, 2, 3, 4, 5, 6, 7, 8];
    const once = new Rng("3").shuffled(list);
    expect(once).toEqual(new Rng("3").shuffled(list));
    expect(once).not.toEqual(new Rng("4").shuffled(list));
    expect([...once].sort()).toEqual(list);
    expect(list).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
  });
});
