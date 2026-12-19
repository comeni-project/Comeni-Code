// A page about a route, opened with no goal in its URL.
export function NoGoal() {
  return (
    <section className="flex flex-col gap-2">
      <h1 className="text-[30px] font-semibold tracking-[-0.02em]">No goal yet</h1>
      <p className="text-[15px] text-ink-2">
        A route needs somewhere to go.{" "}
        <a className="text-sel underline" href="/start">
          Start by naming what you want to learn
        </a>
        .
      </p>
    </section>
  );
}
