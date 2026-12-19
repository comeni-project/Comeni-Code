/** How far along something is, a mark for each topic. Ink, since settled spends no colour. */
export function Bar({ done, total }: { done: number; total: number }) {
  return (
    <span aria-hidden="true" className="flex w-full gap-[3px]">
      {Array.from({ length: total }, (_, at) => at).map((at) => (
        <span
          key={at}
          className={`h-[5px] min-w-0 flex-1 rounded-[2px] ${at < done ? "bg-ink" : "bg-border-2"}`}
        />
      ))}
    </span>
  );
}
