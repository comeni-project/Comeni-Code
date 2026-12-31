// L18 · Privacy (self-hosting part 7, I9): what this site keeps of a person, who sees it, what
// leaves it, and how to take or delete it. What a site does not do is not mentioned.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { useHealth, useProviders, useSite } from "../api/queries";
import { TopBar } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="text-[18px] font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function PrivacyPage() {
  usePageTitle("Privacy");
  const site = useSite();
  const providers = useProviders();
  const model = useHealth(false).data?.ai === "configured";
  const github = providers.data?.some((each) => each.id === "github") === true;
  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="mx-auto flex max-w-2xl flex-col gap-7 px-7 py-8 text-[15px] leading-[1.65] text-ink-2 [&_h1]:text-ink [&_h2]:text-ink">
        <div className="flex flex-col gap-2">
          <h1 className="text-[30px] font-semibold tracking-[-0.02em]">Privacy</h1>
          <p>
            {site?.run_by
              ? `This site is run by ${site.run_by}. Questions go to them.`
              : "Questions go to whoever gave you this address."}
          </p>
        </div>
        <Part title="Without an account">
          <p>
            Your answers, routes and what you know stay in this browser. Clear its data for this
            site and they are gone.
          </p>
        </Part>
        <Part title="With an account">
          <p>
            This site also keeps your email, your name if you give one, and your answers, so they
            follow you to any device. An operator sees your email, name and role, and whether you
            can sign in: never your answers, or what you know.
          </p>
          <p>
            One cookie keeps you signed in, for two weeks; another protects what you send. Neither
            follows you elsewhere.
          </p>
        </Part>
        {site?.authoring && (
          <Part title="Asking for a topic">
            <p>What you write is read by this site’s team. Your name is not kept with it.</p>
          </Part>
        )}
        <Part title="What else is seen">
          <ul className="flex list-disc flex-col gap-1.5 pl-5">
            <li>
              The server’s log holds your internet address, the time and the page, but not what you
              searched for or know. Old lines are written over as it fills.
            </li>
            <li>Where a lesson has a video, YouTube sees your internet address.</li>
            {model && <li>What you type to find a goal goes to an AI model, without your name.</li>}
            {github && (
              <li>
                If you sign in with GitHub, it knows you did, and gives us your email and name.
              </li>
            )}
          </ul>
          <p>There are no adverts and no trackers.</p>
        </Part>
        <Part title="Taking it, or deleting it">
          <p>
            <Link to="/account" className="text-sel underline">
              Account
            </Link>{" "}
            gives you a copy of all of it, and deletes it: your email, name and answers go at once.
            What someone wrote in Studio stays, by a “former member”.
          </p>
        </Part>
      </main>
    </div>
  );
}
