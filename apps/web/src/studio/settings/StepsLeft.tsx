// What is left to set up (settings 3, L5), there while a needed step is left. The API says which
// are done; nothing is ticked here.
import { Link } from "react-router";
import type { Step } from "../../api/schema";
import { LINK, PANEL } from "./parts";

export function StepsLeft({ steps }: { steps: Step[] }) {
  if (!steps.some((step) => step.needed && !step.done)) return null;
  return (
    <section className={PANEL} aria-labelledby="settings-steps">
      <h2 id="settings-steps" className="m-0 text-[15px] font-semibold">
        Set up this site
      </h2>
      <ul className="m-0 flex list-none flex-col gap-2 p-0 text-[13.5px]">
        {steps.map((step) => (
          <li key={step.says} className="flex items-baseline gap-2.5">
            <span aria-hidden="true" className="w-4 flex-none text-center text-ink-3">
              {step.done ? "✓" : "○"}
            </span>
            {step.done ? (
              <span className="text-ink-3">
                {step.says}
                <span className="sr-only"> (done)</span>
              </span>
            ) : step.link == null ? (
              <span>{step.says}</span>
            ) : step.link.startsWith("/studio/settings#") ? (
              <a href={step.link.slice(step.link.indexOf("#"))} className={LINK}>
                {step.says}
              </a>
            ) : (
              <Link to={step.link} className={LINK}>
                {step.says}
              </Link>
            )}
            {!step.needed && !step.done && (
              <span className="text-[12px] text-ink-3">if you want</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
