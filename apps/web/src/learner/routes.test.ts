import { describe, expect, it } from "vitest";
import { type Entry, entryOf } from "./log";
import { routesOf, toOpen } from "./routes";

const log = (...routes: [string[], boolean][]): Entry[] =>
  routes.map(([goals, open], n) =>
    entryOf(goals[0] ?? "", { kind: "route", goals, open }, new Date(n * 1000), `id-${n}`),
  );

describe("routesOf", () => {
  it("is each route once, the last opened first", () => {
    expect(routesOf(log([["salmon"], true], [["tpm"], true], [["salmon"], true]))).toEqual([
      ["salmon"],
      ["tpm"],
    ]);
  });

  it("takes two goals in either order for one route", () => {
    expect(routesOf(log([["salmon", "tpm"], true], [["tpm", "salmon"], true]))).toEqual([
      ["tpm", "salmon"],
    ]);
  });

  it("leaves out one removed, until it is opened again", () => {
    const removed = log([["salmon"], true], [["tpm"], true], [["tpm"], false]);
    expect(routesOf(removed)).toEqual([["salmon"]]);
    expect(
      routesOf([...removed, ...log([[], true], [[], true], [[], true], [["tpm"], true])]),
    ).toEqual([["tpm"], ["salmon"]]);
  });
});

describe("toOpen", () => {
  it("is nothing when the route is the latest already", () => {
    const entries = log([["tpm"], true], [["salmon", "tpm"], true]);
    expect(toOpen(["tpm", "salmon"], entries)).toBeNull();
    expect(toOpen(["tpm"], entries)).toEqual({ kind: "route", goals: ["tpm"], open: true });
    expect(toOpen(["salmon"], log([["salmon"], true], [["salmon"], false]))).not.toBeNull();
  });
});
