// splitmix64, as code_problems.Rng draws: a test put together from a seed is the same test later.
const MASK = (1n << 64n) - 1n;

export class Rng {
  private state: bigint;

  constructor(seed: string) {
    this.state = BigInt(seed) & MASK;
  }

  private next(): bigint {
    this.state = (this.state + 0x9e3779b97f4a7c15n) & MASK;
    let z = this.state;
    z = ((z ^ (z >> 30n)) * 0xbf58476d1ce4e5b9n) & MASK;
    z = ((z ^ (z >> 27n)) * 0x94d049bb133111ebn) & MASK;
    return z ^ (z >> 31n);
  }

  /** A draw in [0, n), without modulo bias. */
  below(n: number): number {
    const size = BigInt(n);
    const limit = (1n << 64n) - ((1n << 64n) % size);
    for (;;) {
      const drawn = this.next();
      if (drawn < limit) return Number(drawn % size);
    }
  }

  shuffled<T>(list: readonly T[]): T[] {
    const out = [...list];
    for (let at = out.length - 1; at > 0; at -= 1) {
      const other = this.below(at + 1);
      [out[at], out[other]] = [out[other] as T, out[at] as T];
    }
    return out;
  }
}
