// S4 · The figure composer (M6.5 spec): one figure's file edited in the browser as a working copy
// (Choose, Data, Describe), drawn and checked by the server as you pause (part 8 spec, K5), saved once:
// `/studio/drafts/:id/figures/:stem?block=<n>` to edit, `/figures/new?at=<n>` to add.
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { useDraft, useFigureKits } from "../../api/queries";
import { refusalOf } from "../../api/refusal";
import type { DraftOut } from "../../api/schema";
import type { Component } from "../../figures/schemas";
import type { Finding } from "../../figures/types";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { endLine } from "../../node/blockText";
import { lineOf, pathParts, writeFile } from "../../yaml/document";
import { DraftAI, type FigureUse } from "../drafting/DraftAI";
import {
  addFigureFile,
  addFigureFor,
  type Edit,
  setFigure,
  updateBlock,
  withProposal,
} from "../editing/edits";
import { RefusalNotice } from "../editing/RefusalNotice";
import { reloadDraft, useDraftEdit } from "../editing/useDraftEdit";
import { useLeaveGuard } from "../editing/useLeaveGuard";
import { figureRef, refText } from "../shared/refs";
import { ChecksList } from "./ChecksList";
import { Choose } from "./Choose";
import { ComposerPreview } from "./ComposerPreview";
import { DataPanel } from "./DataPanel";
import { Describe } from "./Describe";
import { focusPath, serverPath } from "./goTo";
import { Interaction } from "./Interaction";
import { KitsContext, useKits } from "./kits";
import { StateStrip } from "./StateStrip";
import { headline } from "./summary";
import { ThisFigure } from "./ThisFigure";
import { useWorkingCopy } from "./useWorkingCopy";

/** What a proposal for a figure not yet made is asked for: its stem is free only once made. */
const NEW_FIGURE = "new";

type Step = "data" | "interaction";

function Steps({
  choosing,
  described,
  tasks,
  step,
  onStep,
}: {
  choosing: boolean;
  described: boolean;
  /** Whether the kit has tasks: only then is Interaction a step (M6FA.6). */
  tasks: boolean;
  step: Step;
  onStep: (step: Step) => void;
}) {
  const interaction: [string, "done" | "on" | ""][] = tasks
    ? [["Interaction", step === "interaction" ? "on" : ""]]
    : [];
  const steps: [string, "done" | "on" | ""][] = choosing
    ? [
        ["Choose", "on"],
        ["Data", ""],
        ...(tasks ? [["Interaction", ""] as [string, ""]] : []),
        ["Describe", ""],
      ]
    : [
        ["Choose", "done"],
        ["Data", step === "data" ? "on" : "done"],
        ...interaction,
        ["Describe", described ? "done" : ""],
      ];
  const goes: Record<string, Step> = { Data: "data", Interaction: "interaction" };
  return (
    <ol aria-label="Steps" className="flex items-center gap-1.5">
      {steps.map(([name, state], n) => (
        <li key={name} className="flex items-center gap-1.5">
          {n > 0 && <span className="h-px w-7 bg-border-2" />}
          {/* With a task step, Data and Interaction are where you go; the rest say where you are. */}
          <StepBadge
            go={
              tasks && !choosing && goes[name] !== undefined
                ? () => onStep(goes[name] as Step)
                : undefined
            }
            aria-current={state === "on" ? "step" : undefined}
            className={`flex items-center gap-2 rounded-pill px-3 py-1.5 text-[13px] ${
              state === "on"
                ? "bg-ink font-semibold text-bg"
                : state === "done"
                  ? "bg-line-soft font-medium text-btn"
                  : "border border-border-2 text-ink-2"
            }`}
          >
            <span aria-hidden="true" className="text-[11.5px]">
              {state === "done" ? "✓" : n + 1}
            </span>
            {name}
          </StepBadge>
        </li>
      ))}
    </ol>
  );
}

function StepBadge({
  go,
  children,
  ...rest
}: {
  go: (() => void) | undefined;
  children: React.ReactNode;
  className: string;
  "aria-current": "step" | undefined;
}) {
  return go === undefined ? (
    <span {...rest}>{children}</span>
  ) : (
    <button type="button" onClick={go} {...rest}>
      {children}
    </button>
  );
}

/** What Checks says passes, beside what fails: the file, its data, and its description. */
function checkLines(
  problems: Finding[],
  component: string | null,
  captionMissing: boolean,
  computed: string | null,
  asked: { accept: number; wrong: string; drawn: number } | null,
): { ok: boolean; title: string; detail: string }[] {
  const has = (codes: string[]) => problems.some((p) => codes.includes(p.code));
  const FILE = ["CS1023", "CS1025", "CS1027"];
  const DESCRIBED = ["CS1024", "CS1026"];
  const data = problems.some((p) => ![...FILE, ...DESCRIBED].includes(p.code));
  return [
    {
      ok: !has(FILE),
      title: "The file reads one way",
      detail: "YAML a person and the server read alike",
    },
    {
      ok: !data,
      title: `The data fits ${component === null ? "its component" : `a ${component}`}`,
      detail: "every key allowed, every check passed",
    },
    ...(computed === null
      ? []
      : [{ ok: !data, title: "Computed from the reads", detail: computed }]),
    ...(asked === null
      ? []
      : [
          {
            ok: !problems.some((p) => p.path.startsWith("interact")),
            title: "The task fits the data",
            detail: "its fields, and every k-mer it names",
          },
          {
            ok: asked.accept > 0,
            title: "One right answer",
            detail:
              asked.accept === 1
                ? "one selection is right"
                : `any of ${asked.accept} k-mers is right`,
          },
          { ok: asked.wrong !== "", title: "A wrong answer exists", detail: asked.wrong },
          { ok: asked.drawn === 4, title: "Every state draws", detail: `${asked.drawn} of 4` },
        ]),
    {
      ok: !has(DESCRIBED) && !captionMissing,
      title: "Described",
      detail: captionMissing ? "it needs a caption" : "a caption and alt text",
    },
  ];
}

function Composer({
  draft,
  stem,
  block,
  at,
  question,
}: {
  draft: DraftOut;
  stem: string | null;
  block: number | null;
  at: number;
  /** A new figure made for this question, which it answers: no caption, no block (M6FA.7). */
  question: string | null;
}) {
  const node = draft.node;
  const navigate = useNavigate();
  const client = useQueryClient();
  const edit = useDraftEdit(draft.public_id);
  const record = stem === null ? undefined : node?.figures?.find((f) => f.stem === stem);
  const placed = block === null ? undefined : node?.blocks[block];
  const initialCaption =
    placed?.kind === "figure" && placed.file === stem ? placed.caption.replace(/\n$/, "") : null;
  const [caption, setCaption] = useState(stem === null && question === null ? "" : initialCaption);
  const kits = useKits();
  const [choosing, setChoosing] = useState(stem === null);
  const [chosen, setChosen] = useState<Component | null>(null);
  const [aiProposal, setAIProposal] = useState<FigureUse | null>(null);
  // The edit Save would send for a text: what the server checks as the author pauses.
  const editOf = useCallback(
    (text: string) => {
      const sent =
        stem === null
          ? question === null
            ? addFigureFile(at, text, endLine(caption ?? ""))
            : addFigureFor(question, text)
          : setFigure(stem, text);
      const kept = aiProposal ? withProposal(sent, aiProposal) : sent;
      return "edit" in kept && kept.upload === undefined ? kept : null;
    },
    [stem, question, at, caption, aiProposal],
  );
  const copy = useWorkingCopy(
    record?.text ?? null,
    { draftId: draft.public_id, editOf },
    record ?? null,
  );
  const [yamlOpen, setYamlOpen] = useState(false);
  const [step, setStep] = useState<Step>("data");
  const [drawn, setDrawn] = useState(0);
  const yamlRef = useRef<HTMLTextAreaElement>(null);

  const captionChanged = caption !== null && caption !== (initialCaption ?? "");
  const changed = copy.changed || (stem !== null && captionChanged) || aiProposal !== null;
  const allow = useLeaveGuard(changed || edit.isPending);
  const component = (copy.figure?.component ?? record?.component ?? chosen) as Component | null;
  const tasks = component !== null && (kits[component]?.tasks.length ?? 0) > 0;
  // A figure that asks a question, as it would be asked: drawn in every state (M6FA.6).
  const asking = copy.asking;
  const answer = asking?.derived.answer as { accept?: string[][]; wrong?: string[] } | undefined;

  const refusal = refusalOf(edit.error);
  // A check the server would not make: a stale draft offers Reload, as a stale save does.
  const checkRefused = refusalOf(copy.error as Error | null);
  const server: Finding[] = (refusal?.problems ?? []).map((p) => ({
    code: p.code,
    ...serverPath(p.message),
  }));
  const problems = [...copy.problems, ...server];
  const needsCaption = caption !== null && caption.trim() === "";
  const ready =
    !choosing && copy.saves && changed && !needsCaption && (asking === null || drawn === 4);
  const back = () => {
    allow();
    navigate(`/studio/drafts/${draft.public_id}`);
  };

  const save = () => {
    if (!ready || edit.isPending) return;
    edit.reset();
    if (stem === null) {
      const add =
        question === null
          ? addFigureFile(at, copy.text, endLine(caption ?? ""))
          : addFigureFor(question, copy.text);
      edit.mutate(aiProposal ? withProposal(add, aiProposal) : add, { onSuccess: back });
      return;
    }
    // One after another, each sent only once the one before it is saved: a refused file keeps
    // the composer open, its caption unsent (#390).
    const saves: Edit[] = [];
    if (copy.changed || aiProposal) {
      const file = setFigure(stem, copy.text);
      saves.push(aiProposal ? withProposal(file, aiProposal) : file);
    }
    if (block !== null && captionChanged) {
      saves.push(
        updateBlock(block, { kind: "figure", file: stem, caption: endLine(caption ?? "") }),
      );
    }
    const send = (n: number) => {
      const one = saves[n];
      if (one === undefined) return back();
      edit.mutate(one, { onSuccess: () => send(n + 1) });
    };
    send(0);
  };
  const go = (path: string) =>
    focusPath(path, () => {
      setYamlOpen(true);
      const line = path === "" ? 1 : (lineOf(copy.fd, pathParts(path)) ?? 1);
      requestAnimationFrame(() => {
        const area = yamlRef.current;
        if (area === null) return;
        const start =
          copy.text
            .split("\n")
            .slice(0, line - 1)
            .join("\n").length + (line > 1 ? 1 : 0);
        area.focus();
        area.setSelectionRange(start, start);
      });
    });

  if (node === null)
    return <p className="text-[15px] text-ink-2">This draft's files do not read.</p>;
  if (stem !== null && record === undefined) {
    return (
      <div className="flex flex-col gap-2">
        <p className="text-[15px] text-ink-2">{`This draft has no figure ${stem}.`}</p>
        <Link to={`/studio/drafts/${draft.public_id}`} className="text-sel">
          Back to the draft
        </Link>
      </div>
    );
  }
  const crumb = `${node.title} › ${stem === null ? "new figure" : `figure ${stem}`}`;
  return (
    <div className="flex flex-col gap-[18px]">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-[3px]">
          <span className="text-[12.5px] text-ink-3">{crumb}</span>
          <h1 className="text-[22px] font-semibold">Figure composer</h1>
        </div>
        <Steps
          choosing={choosing}
          described={copy.figure !== null && (caption === null || caption.trim() !== "")}
          tasks={tasks}
          step={step}
          onStep={setStep}
        />
        <div className="flex gap-2">
          <button type="button" className={SECONDARY} onClick={back}>
            Cancel
          </button>
          {choosing ? (
            <button
              type="button"
              className={PRIMARY}
              disabled={chosen === null}
              onClick={() => {
                setChoosing(false);
                if (question !== null) setStep("interaction");
              }}
            >
              Next
            </button>
          ) : (
            <button
              type="button"
              className={PRIMARY}
              disabled={!ready || edit.isPending}
              onClick={save}
            >
              Save to the page
            </button>
          )}
        </div>
      </header>
      {refusal !== null && server.length === 0 && <ErrorNotice error={edit.error as Error} />}
      {checkRefused !== null ? (
        <RefusalNotice
          refusal={checkRefused}
          onReload={() => reloadDraft(client, draft.public_id)}
        />
      ) : (
        copy.error !== null && <ErrorNotice error={copy.error as Error} />
      )}
      {choosing ? (
        <div className="grid gap-[18px] lg:grid-cols-[minmax(0,1fr)_320px]">
          <Choose
            {...(question === null
              ? {}
              : {
                  only: Object.values(kits)
                    .filter((kit) => kit.tasks.length > 0)
                    .map((kit) => kit.name as Component),
                })}
            chosen={chosen}
            onChoose={(picked) => {
              setChosen(picked);
              copy.setText(
                writeFile({ component: picked, alt: "", data: kits[picked]?.starter ?? {} }),
              );
            }}
          />
          <aside className="flex flex-col gap-3.5">
            <section className="flex flex-col gap-2 rounded-panel border border-border bg-surface p-3.5">
              <h2 className="text-[14px] font-semibold">Where it goes</h2>
              <p className="text-[12.5px] leading-[1.5] text-ink-2">
                {`After block ${at}. Saved in figures/ under its component's name and placed there, in one save.`}
              </p>
            </section>
            <section className="flex flex-col gap-2 rounded-panel border border-border bg-surface p-3.5">
              <h2 className="text-[14px] font-semibold">Computed, never typed</h2>
              <p className="text-[12.5px] leading-[1.5] text-ink-2">
                A domain component works out the k-mers, edges, paths, counts, tips and bubbles from
                the reads, so a drawing cannot disagree with its data.
              </p>
            </section>
            <section className="flex flex-col gap-2 rounded-panel border border-border bg-surface p-3.5">
              <h2 className="text-[14px] font-semibold">Answering by the figure</h2>
              <p className="text-[12.5px] leading-[1.5] text-ink-2">
                A kmer-graph can be answered by tracing a path, a graph-artifacts by picking a k-mer
                of a tip or bubble: set it in the Interaction step, after Data.
              </p>
            </section>
          </aside>
        </div>
      ) : (
        <div className="grid items-start gap-[18px] lg:grid-cols-[minmax(260px,420px)_minmax(0,1fr)_minmax(260px,320px)]">
          {step === "interaction" && component !== null && tasks ? (
            <Interaction copy={copy} component={component} />
          ) : (
            <DataPanel
              copy={copy}
              component={component}
              stem={stem}
              yamlOpen={yamlOpen}
              onYamlOpen={setYamlOpen}
              yamlRef={yamlRef}
            />
          )}
          <div className="flex min-w-0 flex-col gap-3">
            <ComposerPreview
              record={copy.lastGood}
              caption={caption ?? ""}
              waiting={copy.problems.length}
            />
            {asking !== null && (
              <section className="rounded-panel border border-border bg-surface px-4 py-3">
                <StateStrip record={asking} onDrawn={setDrawn} />
              </section>
            )}
            <Describe
              copy={copy}
              caption={caption}
              onCaption={(next) => {
                edit.reset();
                setCaption(next);
              }}
            />
          </div>
          <aside className="flex flex-col gap-3.5">
            {component !== null && (
              <DraftAI
                draftId={draft.public_id}
                kind="figure"
                target={refText(figureRef(stem ?? NEW_FIGURE))}
                copyText={copy.text}
                {...(stem === null && question === null ? { figureAt: at } : {})}
                {...(question === null ? {} : { figureQuestion: question })}
                disabled={aiProposal !== null}
                onUse={(value, receipt) => {
                  copy.setText(writeFile(value));
                  setAIProposal(receipt);
                }}
              />
            )}
            {aiProposal && (
              <p className="text-[12px] text-ink-2">
                AI data in working copy · not yet reviewed. Save to the page to keep its receipt.
              </p>
            )}
            <ChecksList
              problems={problems}
              lines={checkLines(
                problems,
                component,
                needsCaption,
                component === null ? null : headline(component, copy.lastGood),
                asking === null
                  ? null
                  : {
                      accept: answer?.accept?.length ?? 0,
                      wrong: (answer?.wrong ?? []).join(" → "),
                      drawn,
                    },
              )}
              onGo={go}
            />
            <ThisFigure node={node} stem={stem} />
          </aside>
        </div>
      )}
    </div>
  );
}

export function ComposerPage() {
  const { id = "", stem = "" } = useParams();
  const [params] = useSearchParams();
  const draft = useDraft(id);
  const kits = useFigureKits();
  if (draft.isError) return <ErrorNotice error={draft.error} />;
  if (kits.isError) return <ErrorNotice error={kits.error} />;
  if (draft.data === undefined || kits.data === undefined) return null;
  const block = params.get("block");
  return (
    <KitsContext value={Object.fromEntries(kits.data.map((kit) => [kit.name, kit]))}>
      <Composer
        key={stem}
        draft={draft.data}
        stem={stem === "new" ? null : stem}
        block={block === null ? null : Number(block)}
        at={Number(params.get("at") ?? draft.data.node?.blocks.length ?? 0)}
        question={params.get("for")}
      />
    </KitsContext>
  );
}
