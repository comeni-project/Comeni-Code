// What drawing and grading a de Bruijn figure need in the browser (part 8 spec, K6): a read's
// k-mers, to mark which read adds which, and what a path of k-mers spells, to grade a trace with no
// request (N5). What a figure computes from its reads comes from the server, in `derived`.
export function kmersOf(read: string, k: number): string[] {
  const out: string[] = [];
  for (let at = 0; at + k <= read.length; at++) out.push(read.slice(at, at + k));
  return out;
}

export function spells(path: string[]): string {
  if (path.length === 0) return "";
  return (
    (path[0] as string) +
    path
      .slice(1)
      .map((kmer) => kmer.at(-1))
      .join("")
  );
}
