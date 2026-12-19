// What a self-test showed (M8.7 spec, S4): each topic's result, worst first, and behind it the
// questions, what was answered, what is right and why.
import { useId, useState } from "react";
import { Link } from "react-router";
import type { ExamQuestionOut, FigureOut, TopicPoolOut } from "../api/schema";
import { type Given, testAsk } from "../exam/grade";
import { Figure } from "../figures/Figure";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { useFocusHere } from "../layout/Failed";
import type { Result } from "../learner/log";
import { Body } from "../node/Body";
import { accepted } from "../node/grading";
import { imageUrl } from "../node/Picture";
import { componentsFor, Prose } from "../node/prose";
import { type Answered, byTopic } from "./results";

const NAMED: Record<Result, string> = { solid: "solid", shaky: "shaky", "not-yet": "not yet" };
const TAG: Record<Result, string> = {
  solid: "border border-border-2 text-ink-2",
  shaky: "bg-meas-soft text-meas",
  "not-yet": "bg-open-soft text-open",
};
const SAID_IN: Result[] = ["solid", "shaky", "not-yet"];

/** An option's figure, or words for any other answer. */
function Said({
  label,
  text,
  figure,
}: {
  label: string;
  text: string;
  figure?: FigureOut | undefined;
}) {
  if (figure === undefined) return <span>{`${label}: ${text}`}</span>;
  return (
    <span className="flex flex-col gap-1">
      {label}:
      <Figure record={figure} stem={figure.stem} caption="" number={null} />
    </span>
  );
}

function Answer({
  question,
  pool,
  one,
}: {
  question: ExamQuestionOut;
  pool: TopicPoolOut;
  one: Answered;
}) {
  const ask = testAsk(question);
  const drawn = (stem: string | null | undefined) =>
    stem ? pool.figures.find((figure) => figure.stem === stem) : undefined;
  const option = (at: number) => question.options?.[at];
  const unit = question.unit ? ` ${question.unit}` : "";
  const told = (given: Given) =>
    question.kind === "choice"
      ? (option(Number(given))?.text ?? "")
      : Array.isArray(given)
        ? given.join(" → ")
        : `${given}${unit}`;
  const rightAt = question.options?.findIndex((each) => each.right) ?? -1;
  const right =
    question.kind === "choice"
      ? (option(rightAt)?.text ?? "")
      : question.kind === "order"
        ? (question.steps ?? []).join(" → ")
        : question.kind === "figure"
          ? accepted(drawn(ask.figure))
              .map((selection) => selection.join(" → "))
              .join(" or ")
          : `${question.answer}${unit}`;
  return (
    <div className="flex flex-col gap-1 text-[14px] leading-normal">
      <div className="font-medium">
        <Body
          blocks={question.stem}
          questions={[]}
          figures={pool.figures}
          pictures={{ records: pool.images, url: (file) => imageUrl(pool.node, file) }}
        />
      </div>
      <span className={one.right ? "text-ink-2" : "text-open"}>
        <Said
          label="You"
          text={one.given === null ? "I don't know" : told(one.given)}
          figure={one.given === null ? undefined : drawn(option(Number(one.given))?.figure)}
        />
      </span>
      {!one.right && <Said label="Answer" text={right} figure={drawn(option(rightAt)?.figure)} />}
      <div className="text-ink-2">
        <Prose markdown={question.rationale} components={componentsFor(false)} />
      </div>
    </div>
  );
}

function Topic({
  title,
  result,
  answers,
  pool,
  href,
}: {
  title: string;
  result: Result;
  answers: readonly Answered[];
  pool: TopicPoolOut | undefined;
  href: string;
}) {
  const [open, setOpen] = useState(false);
  const body = useId();
  return (
    <li className="border-border border-t first:border-t-0">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? body : undefined}
        onClick={() => setOpen(!open)}
        className="flex w-full items-center gap-3.5 px-5 py-3.5 text-left hover:bg-bg"
      >
        <span className="min-w-0 flex-1 text-[15.5px] font-medium">{title}</span>{" "}
        <span className={`rounded-pill px-2.5 py-0.5 text-[12px] font-medium ${TAG[result]}`}>
          {NAMED[result]}
        </span>
        <svg
          width="12"
          height="12"
          viewBox="0 0 12 12"
          aria-hidden="true"
          className={open ? "rotate-180" : ""}
        >
          <path d="M3 4.5l3 3 3-3" className="fill-none stroke-ink-3" strokeWidth={1.6} />
        </svg>
      </button>
      {open && (
        <div id={body} className="flex flex-col gap-5 px-5 pt-1 pb-5">
          {answers.map((one) => {
            const question = pool?.questions.find((each) => each.id === one.check);
            return question && pool ? (
              <Answer key={one.check} question={question} pool={pool} one={one} />
            ) : null;
          })}
          <Link to={href} className={`${SECONDARY} self-start`}>
            Open {title}
          </Link>
        </div>
      )}
    </li>
  );
}

export function TestResults({
  answers,
  pools,
  titles,
  out,
  again,
  topicHref,
}: {
  answers: readonly Answered[];
  pools: readonly TopicPoolOut[];
  titles: ReadonlyMap<string, string>;
  out: string;
  again: string;
  topicHref: (node: string) => string;
}) {
  const here = useFocusHere<HTMLHeadingElement>();
  const results = byTopic(answers);
  const said = SAID_IN.flatMap((result) => {
    const count = results.filter((one) => one.result === result).length;
    return count > 0 ? [`${count} ${NAMED[result]}`] : [];
  });
  return (
    <div className="flex flex-col gap-7">
      <h1
        ref={here}
        tabIndex={-1}
        className="text-[32px] font-semibold tracking-[-0.02em] outline-none"
      >
        {said.join(", ") || "Test finished"}
      </h1>
      {results.length > 0 && (
        <ul
          aria-label="Topics"
          className="overflow-hidden rounded-panel border border-border bg-surface"
        >
          {results.map(({ node, result }) => (
            <Topic
              key={node}
              title={titles.get(node) ?? node}
              result={result}
              answers={answers.filter((one) => one.node === node)}
              pool={pools.find((pool) => pool.node === node)}
              href={topicHref(node)}
            />
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2.5">
        <Link to={out} className={PRIMARY}>
          Go to your route
        </Link>
        <Link to={again} className={SECONDARY}>
          Test again
        </Link>
      </div>
    </div>
  );
}
