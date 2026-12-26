// S16–S17 · AI (M5.1 spec, M5G.7; the AISettings, AISignIn and AIUsageM5 boards): where models come
// from, which one each call site uses, and what they used. Operators only; the shell's gate and the
// API's studio(OPERATOR) both say so. Every write answers the page's whole state.
import { useSearchParams } from "react-router";
import { TabPanel, Tabs } from "../../ui/Tabs";
import { Models } from "./Models";
import { Usage } from "./Usage";

const TABS = [
  { key: "models", label: "Models" },
  { key: "usage", label: "Usage" },
] as const;

export function AIPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "usage" ? "usage" : "models";
  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">AI</h1>
        <p className="text-[13.5px] text-ink-2">
          Where models come from, and which one each call site uses. Each change applies to the next
          call, with no restart.
        </p>
      </header>
      <Tabs
        id="ai"
        label="AI"
        look="page"
        value={tab}
        onSelect={(key) => setParams(key === "models" ? {} : { tab: key }, { replace: true })}
        tabs={TABS}
      />
      <TabPanel tabsId="ai" tab={tab} className="contents">
        {tab === "models" ? <Models /> : <Usage />}
      </TabPanel>
    </>
  );
}
