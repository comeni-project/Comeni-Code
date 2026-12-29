// S3 · Workbench (M4.8b spec, M4K.1): one draft, opened with one GET. The header, the draft's state,
// the tabs (kept in the address as ?tab=) and the preview; each tab's editor is its own file.

import { useIsMutating } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { useParams, useSearchParams } from "react-router";
import { useDraft } from "../../api/queries";
import type { DraftNodeOut, DraftOut } from "../../api/schema";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { usePageTitle } from "../../layout/title";
import { TabPanel, Tabs } from "../../ui/Tabs";
import { TabHoldProvider, useTabAsk } from "../editing/tabHold";
import { useAfterSaves } from "../editing/useDraftEdit";
import { useLeaveWarning } from "../editing/useLeaveWarning";
import { ProblemTab } from "../problem/ProblemTab";
import { ChecksPanel } from "./ChecksPanel";
import { ContentTab } from "./ContentTab";
import { ExamPoolTab } from "./ExamPoolTab";
import { Header } from "./Header";
import { LinksTab } from "./LinksTab";
import { PreviewPanel } from "./PreviewPanel";
import { RequestsBanner } from "./Requests";
import { ResourcesTab } from "./ResourcesTab";
import { SettingsTab } from "./SettingsTab";
import { StateLine } from "./StateLine";

/** A draft takes edits only while open and while its files read (M4K.1). */
export const editable = (draft: DraftOut): boolean => draft.state === "open" && draft.node !== null;

interface Tab {
  key: string;
  label: string;
  body: (draft: DraftOut, node: DraftNodeOut) => ReactNode;
  /** false: the tab brings its own side panel, so the page's is not drawn (M4P.5). */
  aside?: false;
}

// In the board's order.
const TABS: readonly Tab[] = [
  {
    key: "content",
    label: "Content",
    body: (draft, node) => (
      <ContentTab
        draftId={draft.public_id}
        nodeId={draft.node_id}
        node={node}
        editable={editable(draft)}
      />
    ),
  },
  {
    key: "resources",
    label: "Resources",
    body: (draft, node) => (
      <ResourcesTab draftId={draft.public_id} node={node} editable={editable(draft)} />
    ),
  },
  {
    key: "exam",
    label: "Exam pool",
    aside: false,
    body: (draft, node) => (
      <ExamPoolTab
        draftId={draft.public_id}
        nodeId={draft.node_id}
        node={node}
        editable={editable(draft)}
      />
    ),
  },
  {
    key: "links",
    label: "Links",
    body: (draft, node) => (
      <LinksTab
        draftId={draft.public_id}
        nodeId={draft.node_id}
        node={node}
        editable={editable(draft)}
      />
    ),
  },
  {
    key: "problem",
    label: "Problem",
    body: (draft, node) => (
      <ProblemTab draftId={draft.public_id} node={node} editable={editable(draft)} />
    ),
  },
  {
    key: "settings",
    label: "Settings",
    body: (draft, node) => <SettingsTab draft={draft} node={node} editable={editable(draft)} />,
  },
];

export function WorkbenchPage() {
  const id = useParams().id ?? "";
  const draft = useDraft(id);
  // Inside Studio's shell, which names Drafts: the draft names itself, by its node (part 6's review).
  const named = draft.data?.node?.title ?? draft.data?.node_id;
  usePageTitle(named === undefined ? undefined : `${named} · Drafts · Studio`, 1);
  if (draft.isPending) return <p className="text-[15px] text-ink-2">Loading the draft…</p>;
  if (draft.isError) return <ErrorNotice error={draft.error} />;
  const node = draft.data.node;
  if (node === null) return <Unreadable draft={draft.data} />;
  return (
    <TabHoldProvider>
      <Bench draft={draft.data} node={node} />
    </TabHoldProvider>
  );
}

function Bench({ draft, node }: { draft: DraftOut; node: DraftNodeOut }) {
  const [params, setParams] = useSearchParams();
  const after = useAfterSaves(draft.public_id);
  const { ask, confirm } = useTabAsk();
  useLeaveWarning(useIsMutating({ mutationKey: ["draft-edit", draft.public_id] }) > 0);
  const tab = TABS.find((t) => t.key === params.get("tab")) ?? (TABS[0] as Tab);
  return (
    <>
      <Header draft={draft} node={node} />
      <StateLine draft={draft} />
      <RequestsBanner draft={draft} />
      <Tabs
        id="workbench"
        label="Workbench"
        look="page"
        value={tab.key}
        // Another tab waits for a save in flight, and stays here if it is refused (#255).
        // A tab with unsaved work asks first (M6PB.5).
        onSelect={(key) =>
          ask(() =>
            after(() => setParams(key === "content" ? {} : { tab: key }, { replace: true })),
          )
        }
        tabs={TABS}
      />
      {confirm}
      {tab.aside === false ? (
        <TabPanel tabsId="workbench" tab={tab.key} className="flex min-w-0 flex-col gap-3">
          {tab.body(draft, node)}
        </TabPanel>
      ) : (
        <div className="grid gap-[18px] xl:grid-cols-[minmax(0,1fr)_520px]">
          <TabPanel tabsId="workbench" tab={tab.key} className="flex min-w-0 flex-col gap-3">
            {tab.body(draft, node)}
          </TabPanel>
          <SidePanel
            draftId={draft.public_id}
            node={node}
            reviewed={draft.state === "approved" || draft.state === "landed"}
          />
        </div>
      )}
    </>
  );
}

/** The right panel: the preview, or Checks — which asks the API only while it is shown. */
function SidePanel({
  draftId,
  node,
  reviewed,
}: {
  draftId: string;
  node: DraftNodeOut;
  reviewed: boolean;
}) {
  const [checks, setChecks] = useState(false);
  return (
    <aside className="flex flex-col rounded-panel border border-border bg-surface">
      <Tabs
        id="side"
        label="Side panel"
        look="panel"
        value={checks ? "Checks" : "Preview"}
        onSelect={(key) => setChecks(key === "Checks")}
        tabs={[
          { key: "Preview", label: "Preview" },
          { key: "Checks", label: "Checks" },
        ]}
      />
      <TabPanel tabsId="side" tab={checks ? "Checks" : "Preview"} className="p-3.5">
        {checks ? (
          <ChecksPanel draftId={draftId} />
        ) : (
          <PreviewPanel node={node} draftId={draftId} reviewed={reviewed} />
        )}
      </TabPanel>
    </aside>
  );
}

/** A draft whose latest revision no longer reads: its problems, and nothing to edit (#173). */
function Unreadable({ draft }: { draft: DraftOut }) {
  return (
    <section className="flex flex-col gap-3">
      <h1 className="text-[24px] font-semibold tracking-[-0.02em]">{draft.node_id}</h1>
      <p className="text-[13.5px] text-ink-2">This draft's files no longer read:</p>
      <ul className="flex list-disc flex-col gap-1 pl-5 text-[13.5px]">
        {draft.problems.map((problem) => (
          <li key={`${problem.code}:${problem.file}:${problem.line}`}>{problem.text}</li>
        ))}
      </ul>
    </section>
  );
}
