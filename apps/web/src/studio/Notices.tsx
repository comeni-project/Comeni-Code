// What needs an operator, at the top of every Studio page (self-hosting part 7, I8). Nothing is
// dismissed: a notice goes when its reason goes. If they cannot be asked for, the page stands.
import { useNotices } from "../api/queries";

export function Notices() {
  const { data } = useNotices();
  if (data === undefined || data.length === 0) return null;
  return (
    <ul aria-label="What needs you" className="flex flex-col gap-2">
      {data.map(({ says, link }) => (
        <li key={says} className="rounded-control bg-open-soft px-3.5 py-2.5 text-[14px] text-open">
          {says}{" "}
          {link !== null && (
            <a href={link} target="_blank" rel="noopener" className="underline">
              What changed
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}
