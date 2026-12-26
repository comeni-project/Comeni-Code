import { expect, it, test } from "vitest";
import type { Answered } from "../learner/sitting";
import { byTopic, resultOf } from "./results";

const split = (right: number, of: number) => Array.from({ length: of }, (_, at) => at < right);

test.each<[number, number, ReturnType<typeof resultOf>]>([
  [2, 2, "solid"],
  [1, 2, "shaky"],
  [0, 2, "not-yet"],
  [3, 3, "solid"],
  [2, 3, "shaky"],
  [1, 3, "not-yet"],
  [0, 3, "not-yet"],
  [4, 4, "solid"],
  [3, 4, "shaky"],
  [2, 4, "shaky"],
  [1, 4, "not-yet"],
  [0, 4, "not-yet"],
  [1, 1, null],
  [0, 1, null],
  [0, 0, null],
])("%i right of %i is %s", (right, of, result) => {
  expect(resultOf(split(right, of))).toBe(result);
});

it("gives each topic its result, worst first, in the order asked within one", () => {
  const answer = (node: string, right: boolean): Answered => ({
    node,
    check: "q",
    right,
    given: right ? 0 : null,
  });
  const all = [
    answer("a", true),
    answer("b", false),
    answer("c", true),
    answer("d", false),
    answer("a", true),
    answer("b", false),
    answer("c", false),
    answer("d", false),
    answer("e", true),
  ];
  expect(byTopic(all)).toEqual([
    { node: "b", result: "not-yet" },
    { node: "d", result: "not-yet" },
    { node: "c", result: "shaky" },
    { node: "a", result: "solid" },
  ]);
});
