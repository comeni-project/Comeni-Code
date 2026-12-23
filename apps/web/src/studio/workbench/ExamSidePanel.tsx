// The Exam pool's side panel (M4.8d spec, M4P.7): the question as a test asks it, drawn from what
// the editor holds — Desktop, Phone or Dark — and its checks as last saved, from the one checklist
// GET Checks already asks.
import { useState } from "react";
import { useDraft, useDraftChecks } from "../../api/queries";
import type { ExamQuestion } from "../../api/schema";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { TestQuestion } from "../../node/TestQuestion";
import { TabPanel, Tabs } from "../../ui/Tabs";
import { CheckItems } from "./CheckItems";
import { DrawnQuestion } from "./DrawnQuestion";
import { testAskOf } from "./exam";

type Look = "Desktop" | "Phone" | "Dark";
const LOOKS: readonly Look[] = ["Desktop", "Phone", "Dark"];

export function ExamSidePanel({
  draftId,
  question,
  changed,
  saved,
  number,
  of,
}: {
  draftId: string;
  question: ExamQuestion;
  changed: boolean;
  saved: boolean;
  number: number;
  of: number;
}) {
  const [checks, setChecks] = useState(false);
  const [look, setLook] = useState<Look>("Desktop");
  const asked = useDraftChecks(draftId, true);
  // The figures a stem places are the draft's own, from the GET the workbench already made.
  const draft = useDraft(draftId).data;
  const figures = draft?.node?.figures ?? [];
  const held = draft?.node?.exam.find((q) => q.id === question.id);
  const items = saved
    ? (asked.data?.questions?.find((q) => q.id === question.id)?.items ?? [])
    : [];
  const failed = items.filter((item) => !item.passed).length;
  const list = !saved ? (
    <p className="text-[13px] text-ink-2">Checked once saved.</p>
  ) : (
    <>
      {changed && (
        <p className="text-[12.5px] text-ink-3">
          As last saved; leave the question to check again.
        </p>
      )}
      {asked.isPending && <p className="text-[13px] text-ink-2">Checking…</p>}
      {asked.isError && <ErrorNotice error={asked.error} />}
      <CheckItems items={items} />
    </>
  );
  return (
    <aside className="flex min-w-0 flex-col rounded-panel border border-border bg-surface">
      <Tabs
        id="question-side"
        label="Question side panel"
        look="panel"
        value={checks ? "checks" : "preview"}
        onSelect={(key) => setChecks(key === "checks")}
        tabs={[
          { key: "preview", label: "Preview as in a test" },
          {
            key: "checks",
            label: (
              <>
                Checks
                {failed > 0 && " "}
                {failed > 0 && (
                  <span className="rounded-full bg-open-soft px-1.5 text-[11px] text-open">
                    {failed}
                  </span>
                )}
              </>
            ),
          },
        ]}
      />
      {checks ? (
        <TabPanel tabsId="question-side" tab="checks" className="flex flex-col gap-3 p-3.5">
          {list}
        </TabPanel>
      ) : (
        <TabPanel tabsId="question-side" tab="preview" className="flex flex-col gap-3 p-3.5">
          <div className="flex self-start rounded-control border border-border bg-bg p-[3px]">
            {LOOKS.map((name) => (
              <button
                key={name}
                type="button"
                aria-pressed={look === name}
                onClick={() => setLook(name)}
                className={`rounded-[7px] px-[13px] py-[5px] text-[12.5px] ${
                  look === name ? "bg-surface font-semibold text-ink shadow-sm" : "text-ink-2"
                }`}
              >
                {name}
              </button>
            ))}
          </div>
          <div
            data-theme={look === "Dark" ? "dark" : undefined}
            className={`mx-auto w-full rounded-[10px] border border-border bg-bg p-3.5 ${
              look === "Phone" ? "max-w-[390px]" : ""
            }`}
          >
            {question.answer.kind === "varied" ? (
              // Only the server draws one, from what is saved (M8.6 spec, V4).
              held?.answer.kind !== "varied" ? (
                <p className="text-[13px] text-ink-2">Drawn once saved.</p>
              ) : (
                <>
                  {changed && (
                    <p className="pb-2 text-[12.5px] text-ink-3">
                      As last saved; leave the question to draw it again.
                    </p>
                  )}
                  <DrawnQuestion
                    key={question.id}
                    draftId={draftId}
                    id={question.id}
                    revision={draft?.revision ?? 0}
                    number={number}
                    of={of}
                    phone={look === "Phone"}
                  />
                </>
              )
            ) : (
              <TestQuestion
                key={`${question.id}:${look}`}
                ask={testAskOf(question)}
                number={number}
                of={of}
                phone={look === "Phone"}
                figures={figures}
              />
            )}
          </div>
        </TabPanel>
      )}
      {!checks && (
        <div className="flex flex-col gap-2 px-3.5 pb-3.5">
          <h3 className="text-[13px] font-semibold">Checks</h3>
          {list}
        </div>
      )}
    </aside>
  );
}
