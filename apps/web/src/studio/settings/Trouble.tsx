export function Trouble({ says }: { says: string | null }) {
  if (says === null) return null;
  return (
    <p role="alert" className="m-0 rounded-control bg-open-soft px-3 py-2 text-[13px] text-open">
      {says}
    </p>
  );
}
