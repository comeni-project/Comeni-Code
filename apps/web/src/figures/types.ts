// What the composer and the problem tab say about a file, and the JSON Schema a form is drawn from
// (part 8 spec, K5). The server checks; these are the shapes its answers are read into.
import type { ProblemOut } from "../api/schema";

/** One problem with a file, at its path (`data.rows[3][1]`, `alt`), as the server names it. */
export interface Finding {
  code: string;
  path: string;
  message: string;
}

// biome-ignore lint/suspicious/noExplicitAny: a schema is JSON, walked by key
export type Schema = { readonly [key: string]: any };

/** The server's problems as findings: a problem's field is where it points. */
export const findingsOf = (problems: readonly ProblemOut[]): Finding[] =>
  problems.map((p) => ({ code: p.code, path: p.field ?? "", message: p.message }));
