// S14 · People (self-hosting part 5, A7): everyone with an account, for operators; the shell's gate
// and the API's studio(OPERATOR) both say so. The tab, the search and whose history is open are in
// the address, so the Back button works as on any page.
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { useMe, usePeople } from "../../api/queries";
import type { PasswordLinkOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { TabPanel, Tabs } from "../../ui/Tabs";
import { AddPerson } from "./AddPerson";
import { Changes } from "./Changes";
import { PasswordLink } from "./PasswordLink";
import { PeopleTable } from "./PeopleTable";

const ID = "people";
const PAUSE_MS = 300; // the list is asked once typing rests, not at each key
type Tab = "team" | "learners" | "changes";
const TABS: readonly Tab[] = ["team", "learners", "changes"];

export function PeoplePage() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((known) => known === params.get("tab")) ?? "team";
  const find = params.get("q") ?? "";
  const page = Math.max(1, Number.parseInt(params.get("page") ?? "1", 10) || 1);
  const account = params.get("account");
  const you = useMe().data?.user?.public_id;
  const [adding, setAdding] = useState(false);
  const [made, setMade] = useState<PasswordLinkOut | null>(null);
  const people = usePeople({ role: tab === "learners" ? "learner" : "team", find, page });

  const go = (to: { tab?: Tab; q?: string; page?: number; account?: string }) => {
    const next: Record<string, string> = {};
    const { tab: at = tab, q = find } = to;
    if (at !== "team") next.tab = at;
    if (q !== "") next.q = q;
    if (to.page !== undefined && to.page > 1) next.page = String(to.page);
    if (to.account !== undefined) next.account = to.account;
    setParams(next, { replace: to.q !== undefined });
  };
  const show = (link: PasswordLinkOut) => {
    setAdding(false);
    setMade(link);
  };
  const label = (name: string, count: number | undefined) => (
    <>
      {name}
      {count !== undefined && <span className="font-normal text-ink-3">{count}</span>}
    </>
  );

  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h1 className="text-[26px] font-semibold tracking-[-0.02em]">People</h1>
          <p className="text-[13.5px] text-ink-2">
            Everyone with an account here. Only operators see this page.
          </p>
        </div>
        {adding ? (
          <button type="button" className={SECONDARY} onClick={() => setAdding(false)}>
            Cancel
          </button>
        ) : (
          <button
            type="button"
            className={PRIMARY}
            onClick={() => {
              setMade(null);
              setAdding(true);
            }}
          >
            Add a person
          </button>
        )}
      </header>
      {adding && <AddPerson onAdded={show} />}
      {made !== null && <PasswordLink key={made.link} made={made} onDone={() => setMade(null)} />}
      <div className="flex flex-col gap-3.5">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-border">
          <Tabs<Tab>
            id={ID}
            label="People"
            look="page"
            className="border-b-0"
            tabs={[
              { key: "team", label: label("Team", people.data?.team) },
              { key: "learners", label: label("Learners", people.data?.learners) },
              { key: "changes", label: "All changes" },
            ]}
            value={tab}
            onSelect={(to) => go({ tab: to })}
          />
          {tab !== "changes" && <Find value={find} onFind={(q) => go({ q })} />}
        </div>
        <TabPanel tabsId={ID} tab={tab} className="flex flex-col gap-3">
          {tab === "changes" ? (
            <>
              {account !== null && (
                <button
                  type="button"
                  className={`${SECONDARY} self-start`}
                  onClick={() => go({ tab: "changes" })}
                >
                  Show everyone’s
                </button>
              )}
              <Changes account={account} />
            </>
          ) : (
            <>
              {people.isError && <ErrorNotice error={people.error} />}
              {people.data?.people.length === 0 && (
                <p className="text-ink-2">
                  {find === "" ? "Nobody here yet." : "Nobody here has that name or address."}
                </p>
              )}
              {people.data !== undefined && people.data.people.length > 0 && (
                <PeopleTable
                  people={people.data.people}
                  you={you}
                  onLink={show}
                  onChanged={(id) =>
                    setMade((held) => (held?.person.public_id === id ? null : held))
                  }
                  onHistory={(person) => go({ tab: "changes", account: person.public_id })}
                />
              )}
              {(page > 1 || people.data?.more) && (
                <div className="flex items-center gap-3 text-[13px] text-ink-2">
                  <button
                    type="button"
                    className={SECONDARY}
                    disabled={page === 1}
                    onClick={() => go({ page: page - 1 })}
                  >
                    Previous
                  </button>
                  Page {page}
                  <button
                    type="button"
                    className={SECONDARY}
                    disabled={!people.data?.more}
                    onClick={() => go({ page: page + 1 })}
                  >
                    Next
                  </button>
                </div>
              )}
            </>
          )}
        </TabPanel>
      </div>
    </>
  );
}

function Find({ value, onFind }: { value: string; onFind: (words: string) => void }) {
  const [words, setWords] = useState(value);
  const asked = useRef(value);
  useEffect(() => {
    // The address changed by something else (Back): the box follows it.
    if (value !== asked.current) {
      asked.current = value;
      setWords(value);
      return;
    }
    if (words.trim() === value) return;
    const rested = setTimeout(() => {
      asked.current = words.trim();
      onFind(words.trim());
    }, PAUSE_MS);
    return () => clearTimeout(rested);
  }, [words, value, onFind]);
  return (
    <input
      type="search"
      aria-label="Find by name or address"
      placeholder="Find by name or address"
      value={words}
      onChange={(event) => setWords(event.target.value)}
      className="mb-1.5 h-9 w-72 rounded-control border border-border-2 bg-surface px-3 text-[13.5px] outline-none focus:border-sel"
    />
  );
}
