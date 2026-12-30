// What a log holds, in 32 hex digits (self-hosting part 2, A1): its entries' ids as 128-bit numbers,
// combined with exclusive or, so their order does not matter. The server works out its own in
// Postgres (code_api/learning/evidence.py), and equal ones hold the same answers.

export function fingerprint(ids: Iterable<string>): string {
  let all = 0n;
  for (const id of ids) all ^= BigInt(`0x${id.replaceAll("-", "")}`);
  return all.toString(16).padStart(32, "0");
}
