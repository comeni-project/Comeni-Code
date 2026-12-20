import { expect, test } from "vitest";
import { ApiUnreachable } from "./client";
import { refusalOf } from "./refusal";

test("a refusal is read whole, its empty lists left out by the API", () => {
  const error = new ApiUnreachable("Reload it.", 409, { detail: "Reload it.", code: "CA0203" });
  expect(refusalOf(error)).toEqual({
    sentence: "Reload it.",
    code: "CA0203",
    problems: [],
    items: [],
    entry: null,
    stale: true,
  });
});

test("no answer from the API has a sentence and no code", () => {
  expect(refusalOf(new ApiUnreachable("network error"))).toMatchObject({
    sentence: "Can't reach the API · network error",
    code: null,
    stale: false,
  });
  expect(refusalOf(null)).toBeNull();
});
