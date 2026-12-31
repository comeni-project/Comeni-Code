// Every question the pages ask the API, and the one place their cache keys are made (spec M4R.5).
//
// A key holds each part of the question by name, so two different questions never share a cache
// entry: Start's goals salmon and kallisto are not the Route page's goal salmon with kallisto known
// (#137). The same question from two pages is one entry, on purpose: Start's preview is the route
// with nothing known, which the Route page reuses.
import {
  keepPreviousData,
  type QueryClient,
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { fetchAccount } from "./account";
import { fetchMe } from "./accounts";
import { fetchAISettings, fetchUsage, type UsageRange } from "./ai";
import { fetchAssistantSession, fetchAssistantSessions } from "./assistant";
import { fetchPasswordLink, fetchProviders } from "./auth";
import { getJson } from "./client";
import { fetchProposal, fetchProposals } from "./drafting";
import { type DraftState, fetchChecks, fetchDraft, fetchDrafts } from "./drafts";
import { suggestGoals } from "./goals";
import { fetchHealth, fetchNotices } from "./health";
import { fetchDrawn, fetchFigureKits, fetchKits, fetchQuestionKits } from "./kits";
import { fetchLanding, fetchLandings, fetchReady, moving } from "./landing";
import { fetchExam, fetchNode, fetchPools } from "./nodes";
import { fetchChanges, fetchPeople, type PeopleAsked } from "./people";
import { refusalOf } from "./refusal";
import { fetchReceipt, fetchRequestFacets, fetchRequests, fetchRequestTargets } from "./requests";
import { fetchQueue, fetchReview } from "./review";
import { fetchRoute } from "./routes";
import type {
  DraftOut,
  IndexOut,
  LandingOut,
  LinkTargetOut,
  QueuedDraftOut,
  ReviewOut,
  ReviewQuestionOut,
  SkeletonOut,
  WeaveReviewOut,
} from "./schema";
import { fetchSearch, fetchTopics } from "./search";
import { fetchGitHub, fetchSettings } from "./settings";
import { fetchSkeleton, fetchSkeletons } from "./skeletons";
import {
  askRouteText,
  fetchExplore,
  fetchRouteText,
  fetchWeaveQueue,
  fetchWeaveReview,
} from "./tracks";
import { fetchWork, fetchWorkers } from "./work";

// A tab coming back does not re-ask every question; a write's answer updates what it changed (M4K.4).
// The app and the tests share this.
export const QUERIES = { staleTime: 60_000 };

export const queryKeys = {
  /** A working copy's digest, for whether a proposal was asked from it (Draft AI). */
  copyDigest: (text: string) => ["copy-digest", text] as const,
  health: ["health"] as const,
  notices: ["notices"] as const,
  node: (id: string) => ["node", id] as const,
  exam: (id: string, seed: string) => ["exam", id, seed] as const,
  pools: (ids: readonly string[], seed: string) => ["pools", [...ids], seed] as const,
  route: (goals: readonly string[], known: readonly string[], forgotten: readonly string[] = []) =>
    ["route", { goals: [...goals], known: [...known], forgotten: [...forgotten] }] as const,
  search: (words: string) => ["search", words] as const,
  topics: (ids: readonly string[]) => ["topics", [...ids]] as const,
  goalSuggestions: (words: string) => ["goal-suggestions", words] as const,
  me: ["me"] as const,
  // The evidence log the browser holds for whoever is signed in (M8.2 D3): never fetched here.
  evidence: (owner: string | null) => ["evidence", owner] as const,
  everyEvidence: ["evidence"] as const,
  // Set once the log has been brought in step with the account (M8.8 H1): never fetched.
  evidenceSynced: (owner: string | null) => ["evidence-synced", owner] as const,
  providers: ["providers"] as const,
  passwordLink: (key: string) => ["password-link", key] as const,
  people: ["people"] as const,
  peoplePage: (asked: PeopleAsked) => ["people", "list", asked] as const,
  accessChanges: (account: string | null) => ["people", "changes", account] as const,
  drafts: (state: DraftState) => ["drafts", state] as const,
  draft: (id: string) => ["draft", id] as const,
  draftChecks: (id: string) => ["draft", id, "checks"] as const,
  studioIndex: ["studio-index"] as const,
  linkTargets: ["link-targets"] as const,
  reviewQueue: ["review-queue"] as const,
  review: (id: string) => ["review", id] as const,
  assistantSessions: ["assistant-sessions"] as const,
  assistantSession: (id: string) => ["assistant-session", id] as const,
  landReady: ["land", "ready"] as const,
  landings: ["land", "landings"] as const,
  landing: (id: string) => ["land", "landing", id] as const,
  problemKits: ["problem-kits"] as const,
  questionKits: ["question-kits"] as const,
  figureKits: ["figure-kits"] as const,
  drawnQuestion: (draftId: string, id: string, revision: number, seed: number) =>
    ["drawn-question", draftId, id, revision, seed] as const,
  proposals: (draft: string, target: string) => ["draft", draft, "proposals", target] as const,
  proposal: (draft: string, identity: string) => ["draft", draft, "proposal", identity] as const,
  ai: ["ai", "settings"] as const,
  settings: ["settings"] as const,
  github: ["settings", "github"] as const,
  aiUsage: (range: UsageRange) => ["ai", "usage", range] as const,
  account: ["account"] as const,
  requestReceipt: (receipt: string) => ["request-receipt", receipt] as const,
  requests: ["requests"] as const,
  requestsPage: (query: string) => ["requests", query] as const,
  requestFacets: ["request-facets"] as const,
  requestTargets: ["request-targets"] as const,
  work: ["implementing"] as const,
  workers: ["implementing-team"] as const,
  skeletons: ["skeletons"] as const,
  skeleton: (identity: string) => ["skeletons", identity] as const,
  explore: ["explore"] as const,
  routeText: (goals: readonly string[]) => ["route-text", [...goals].sort()] as const,
  routeTextBundle: (identity: string) => ["route-text-bundle", identity] as const,
  weaveQueue: ["weave-review"] as const,
  weaveReview: (identity: string) => ["weave-review", identity] as const,
};

export const useNode = (id: string) =>
  useQuery({
    queryKey: queryKeys.node(id),
    queryFn: ({ signal }) => fetchNode(id, signal),
    retry: false,
  });

/** A node's exam pool, drawn from `seed`; nothing is asked for null. */
export const useExam = (id: string | null, seed: string) =>
  useQuery({
    queryKey: queryKeys.exam(id ?? "", seed),
    queryFn: ({ signal }) => fetchExam(id ?? "", seed, signal),
    enabled: id !== null,
    retry: false,
  });

/** A self-test's pools, asked once: the test keeps the questions it was put together from. */
export const usePools = (ids: readonly string[], seed: string) =>
  useQuery({
    queryKey: queryKeys.pools(ids, seed),
    queryFn: ({ signal }) => fetchPools(ids, seed, signal),
    enabled: ids.length > 0,
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  });

/** The route to `goals`; nothing is asked until there is a goal. */
export const useRoute = (
  goals: readonly string[],
  known: readonly string[],
  forgotten: readonly string[] = [],
) =>
  useQuery({
    queryKey: queryKeys.route(goals, known, forgotten),
    queryFn: ({ signal }) => fetchRoute(goals, known, forgotten, signal),
    enabled: goals.length > 0,
    retry: false,
  });

/** Topics by id, named; nothing is asked for none. */
export const useTopics = (ids: readonly string[]) =>
  useQuery({
    queryKey: queryKeys.topics(ids),
    queryFn: ({ signal }) => fetchTopics(ids, signal),
    enabled: ids.length > 0,
    retry: false,
  });

/** The candidates for typed words; nothing is asked for blank ones. */
export const useGoalSuggestions = (words: string) =>
  useQuery({
    queryKey: queryKeys.goalSuggestions(words),
    queryFn: () => suggestGoals(words),
    enabled: words.trim() !== "",
    retry: false,
  });

/** Deterministic author-side node lookup; learners use `useGoalSuggestions` on Start. */
export const useSearch = (words: string) =>
  useQuery({
    queryKey: queryKeys.search(words),
    queryFn: ({ signal }) => fetchSearch(words, signal),
    enabled: words.trim() !== "",
    retry: false,
  });

/** The health report, asked again every `pollMs` (false: once). */
export const useHealth = (pollMs: number | false) =>
  useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: pollMs,
    retry: false,
  });

/** What needs an operator (self-hosting part 7, I8): asked once an hour, by operators alone. */
export const useNotices = () => {
  const role = useMe().data?.user?.role;
  return useQuery({
    enabled: role === "operator",
    queryKey: queryKeys.notices,
    queryFn: ({ signal }) => fetchNotices(signal),
    retry: false,
    staleTime: 3_600_000,
  });
};

/** Who is signed in: the one answer the bar, the menu, the gate and People read (M4S.3). */
export const useMe = () =>
  useQuery({
    queryKey: queryKeys.me,
    queryFn: ({ signal }) => fetchMe(signal),
    retry: false,
    refetchInterval: ({ state }) => (closedSays(state) ? 30_000 : false),
  });

/** A page loaded while the site is being restored; one already open keeps what is on it. */
const closedSays = ({ data, error }: { data: unknown; error: Error | null }) =>
  data === undefined && refusalOf(error)?.code === "CA0122";

export const useClosed = () => closedSays(useMe());

/** What this site is: lessons written here, sign-up open, mail sent (self-hosting part 5, A5);
 * undefined until the API says. */
export const useSite = () => useMe().data?.site;

/** Whether lessons are written on this site; false until the API says so (self-hosting part 4). */
export const useAuthoring = () => useSite()?.authoring === true;

export const useProviders = () =>
  useQuery({
    queryKey: queryKeys.providers,
    queryFn: ({ signal }) => fetchProviders(signal),
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
  });

/** Whose account a password link opens; null for one that no longer works. */
export const usePasswordLink = (key: string) =>
  useQuery({
    queryKey: queryKeys.passwordLink(key),
    queryFn: ({ signal }) => fetchPasswordLink(key, signal),
    enabled: key !== "",
    retry: false,
    gcTime: 0, // it holds the link's secret
  });

export const usePeople = (asked: PeopleAsked) =>
  useQuery({
    queryKey: queryKeys.peoplePage(asked),
    queryFn: ({ signal }) => fetchPeople(asked, signal),
    placeholderData: (before, query) =>
      (query?.queryKey[2] as PeopleAsked | undefined)?.role === asked.role ? before : undefined,
    retry: false,
  });

/** Who changed whose access, a page at a time. */
export const useAccessChanges = (account: string | null) =>
  useInfiniteQuery({
    queryKey: queryKeys.accessChanges(account),
    queryFn: ({ pageParam, signal }) => fetchChanges(account, pageParam, signal),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => (page.more ? (page.changes.at(-1)?.id ?? null) : null),
    retry: false,
  });

/** After signing in, up or out: ask again who is signed in. */
export function useAuthChange() {
  const client = useQueryClient();
  return () => client.invalidateQueries({ queryKey: queryKeys.me });
}

/** After any change to who has access: the lists, and who is asking, who may have changed their own
 * role. */
export function usePeopleChange() {
  const client = useQueryClient();
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: queryKeys.people }),
      client.invalidateQueries({ queryKey: queryKeys.me }),
    ]);
}

export const useDrafts = (state: DraftState, enabled = true) =>
  useQuery({
    queryKey: queryKeys.drafts(state),
    queryFn: ({ signal }) => fetchDrafts(state, signal),
    enabled,
    retry: false,
  });

export const useDraft = (id: string) =>
  useQuery({
    queryKey: queryKeys.draft(id),
    queryFn: ({ signal }) => fetchDraft(id, signal),
    retry: false,
  });

/** Checks, asked only while something shows them (M4K.4). */
export const useDraftChecks = (id: string, enabled: boolean) =>
  useQuery({
    queryKey: queryKeys.draftChecks(id),
    queryFn: ({ signal }) => fetchChecks(id, signal),
    enabled,
    retry: false,
  });

/** The nodes a link may name: landed ones and live drafts of new ones (M6.1, M6LD.4). */
export const useLinkTargets = () =>
  useQuery({
    queryKey: queryKeys.linkTargets,
    queryFn: ({ signal }) => getJson<LinkTargetOut[]>("/api/studio/index/nodes", signal),
    retry: false,
  });

/** The regions, once: they change only with a content change. */
export const useRegions = () =>
  useQuery({
    queryKey: queryKeys.studioIndex,
    queryFn: ({ signal }) => getJson<IndexOut>("/api/studio/index", signal),
    select: (index) => index.regions,
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  });

/** A draft made, or moved to another state: its answer in place, and the Drafts lists asked again
 * when next shown (#255). */
export function draftMoved(client: QueryClient, draft: DraftOut) {
  client.setQueryData(queryKeys.draft(draft.public_id), draft);
  return client.invalidateQueries({ queryKey: ["drafts"] });
}

/** The drafts to review and their keys: one GET opens the review page (M4.9b spec, M4RS.1). */
export const useReviewQueue = () =>
  useQuery({
    queryKey: queryKeys.reviewQueue,
    queryFn: ({ signal }) => fetchQueue(signal),
    retry: false,
  });

/** A draft's review, asked once, when one of its blocks is first opened (M4RS.4). */
export const useReview = (id: string | null) =>
  useQuery({
    queryKey: queryKeys.review(id ?? ""),
    queryFn: ({ signal }) => fetchReview(id ?? "", signal),
    enabled: id !== null,
    retry: false,
  });

export const useAssistantSessions = () =>
  useQuery({
    queryKey: queryKeys.assistantSessions,
    queryFn: ({ signal }) => fetchAssistantSessions(signal),
    retry: false,
  });

export const useAssistantSession = (id: string) =>
  useQuery({
    queryKey: queryKeys.assistantSession(id),
    queryFn: ({ signal }) => fetchAssistantSession(id, signal),
    enabled: id !== "",
    retry: false,
    refetchInterval: (query) => {
      const turns = query.state.data?.turns ?? [];
      return turns.some(
        (turn) =>
          turn.state === "running" ||
          turn.actions.some((action) =>
            ["queued", "running"].includes(action.proposal_state ?? ""),
          ),
      )
        ? 1500
        : false;
    },
  });

/** A review a write answered with: in its own cache, and its verdicts and answers in the queue. */
export function reviewed(client: QueryClient, draftId: string, review: ReviewOut) {
  client.setQueryData(queryKeys.review(draftId), review);
  const by = new Map(review.items.map((item) => [item.key, item]));
  client.setQueryData<QueuedDraftOut[]>(queryKeys.reviewQueue, (queue) =>
    queue?.map((draft) =>
      draft.public_id !== draftId
        ? draft
        : {
            ...draft,
            keys: draft.keys.map((key) => {
              const now = by.get(key.key);
              if (now === undefined) return key;
              const answered = now.question === null ? null : now.question.given !== null;
              return { ...key, verdict: now.verdict, answered };
            }),
          },
    ),
  );
}

/** A draft approved or sent back leaves the queue (M4RS.4). Its review is marked stale, not
 * removed: removing it while the open block still watches it would ask for it again, and a draft
 * no longer submitted has none (#294). It is asked afresh when next opened. */
export function decided(client: QueryClient, draft: DraftOut) {
  client.setQueryData<QueuedDraftOut[]>(queryKeys.reviewQueue, (queue) =>
    queue?.filter((queued) => queued.public_id !== draft.public_id),
  );
  void client.invalidateQueries({
    queryKey: queryKeys.review(draft.public_id),
    refetchType: "none",
  });
  return draftMoved(client, draft);
}

/** One answered question, into the cached review and the queue (M4RS.4): nothing is asked again. */
export function answeredInto(client: QueryClient, draftId: string, question: ReviewQuestionOut) {
  const key = `${question.pool}/${question.id}`;
  client.setQueryData<ReviewOut>(queryKeys.review(draftId), (review) =>
    review === undefined
      ? review
      : { ...review, items: review.items.map((i) => (i.key === key ? { ...i, question } : i)) },
  );
  client.setQueryData<QueuedDraftOut[]>(queryKeys.reviewQueue, (queue) =>
    queue?.map((d) =>
      d.public_id !== draftId
        ? d
        : { ...d, keys: d.keys.map((k) => (k.key === key ? { ...k, answered: true } : k)) },
    ),
  );
}

/** A landing is asked for again this often, only while it moves (M4.9c spec, M4LS.2). */
export const LANDING_POLL_MS = 15_000;

/** Approved drafts no landing holds: Land's table (M4LS.1). */
export const useReadyDrafts = () =>
  useQuery({
    queryKey: queryKeys.landReady,
    queryFn: ({ signal }) => fetchReady(signal),
    retry: false,
  });

/** Every landing, newest first: Land's other views, filtered here. */
export const useLandings = () =>
  useQuery({
    queryKey: queryKeys.landings,
    queryFn: ({ signal }) => fetchLandings(signal),
    retry: false,
  });

/** The index and main, whole; `useRegions` reads the same entry. */
export const useStudioIndex = () =>
  useQuery({
    queryKey: queryKeys.studioIndex,
    queryFn: ({ signal }) => getJson<IndexOut>("/api/studio/index", signal),
    retry: false,
  });

/** The ready list, the landings and the index asked again: a landing started, closed or settled. */
function landChanged(client: QueryClient) {
  void client.invalidateQueries({ queryKey: queryKeys.landReady });
  void client.invalidateQueries({ queryKey: queryKeys.landings });
  void client.invalidateQueries({ queryKey: ["drafts"] });
  void client.invalidateQueries({ queryKey: queryKeys.studioIndex }); // a landing landed (#321)
}

/** A write's answer in place, and the lists asked again. */
export function landingMoved(client: QueryClient, made: LandingOut) {
  client.setQueryData(queryKeys.landing(made.public_id), made);
  landChanged(client);
}

/**
 * One landing, starting from the list's copy (no GET on open), asked again every 15 s while it
 * moves. When it settles, the lists are asked once. Key the component by the landing's id, so a
 * new landing starts its own watch.
 */
export function useLanding(listed: LandingOut) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: queryKeys.landing(listed.public_id),
    queryFn: ({ signal }) => fetchLanding(listed.public_id, signal),
    initialData: listed,
    staleTime: Number.POSITIVE_INFINITY,
    refetchInterval: (q) =>
      q.state.data !== undefined && moving(q.state.data) ? LANDING_POLL_MS : false,
    retry: false,
  });
  // The list's copy wins once it has settled and the one held has not: a card opened again
  // after its landing moved on unwatched (#320).
  useEffect(() => {
    const key = queryKeys.landing(listed.public_id);
    const held = client.getQueryData<LandingOut>(key);
    if (held !== undefined && moving(held) && !moving(listed)) client.setQueryData(key, listed);
  }, [listed, client]);
  const was = useRef(moving(query.data));
  useEffect(() => {
    const now = moving(query.data);
    if (was.current && !now) landChanged(client);
    was.current = now;
  }, [query.data, client]);
  return query;
}

/** The problem kits: fixed for a deploy, so asked once (M6PB.4). */
export const useProblemKits = () =>
  useQuery({
    queryKey: queryKeys.problemKits,
    queryFn: ({ signal }) => fetchKits(signal),
    staleTime: Number.POSITIVE_INFINITY,
  });

/** The figure kits, asked once: they change only with a release (part 8 spec, K5). */
export const useFigureKits = () =>
  useQuery({
    queryKey: queryKeys.figureKits,
    queryFn: ({ signal }) => fetchFigureKits(signal),
    staleTime: Number.POSITIVE_INFINITY,
  });

/** The question kits, asked once for the same reason (M8.6). */
export const useQuestionKits = () =>
  useQuery({
    queryKey: queryKeys.questionKits,
    queryFn: ({ signal }) => fetchQuestionKits(signal),
    staleTime: Number.POSITIVE_INFINITY,
  });

/** A saved question drawn at a seed; the last drawing stays while the next one comes. */
export const useDrawnQuestion = (draftId: string, id: string, revision: number, seed: number) =>
  useQuery({
    queryKey: queryKeys.drawnQuestion(draftId, id, revision, seed),
    queryFn: ({ signal }) => fetchDrawn(draftId, id, seed, signal),
    staleTime: Number.POSITIVE_INFINITY,
    placeholderData: keepPreviousData,
    retry: false,
  });

/** The AI page's state; writes answer it whole, so they set it rather than refetch (M5G.7). */
export const useAISettings = () =>
  useQuery({ queryKey: queryKeys.ai, queryFn: ({ signal }) => fetchAISettings(signal) });

/** The Settings page's two states; a change answers its own whole, as the AI page's do. */
export const useSettings = () =>
  useQuery({ queryKey: queryKeys.settings, queryFn: ({ signal }) => fetchSettings(signal) });

export const useGitHub = (enabled: boolean) =>
  useQuery({
    queryKey: queryKeys.github,
    queryFn: ({ signal }) => fetchGitHub(signal),
    enabled,
  });

export const useAIUsage = (range: UsageRange) =>
  useQuery({
    queryKey: queryKeys.aiUsage(range),
    queryFn: ({ signal }) => fetchUsage(range, signal),
  });

export const useDraftProposals = (draft: string, target: string) =>
  useQuery({
    queryKey: queryKeys.proposals(draft, target),
    queryFn: ({ signal }) => fetchProposals(draft, target, signal),
    retry: false,
    staleTime: 0,
  });

/** A finished proposal's private receipt, as an Origin note opens it; it never changes. */
export const useProposalReceipt = (draft: string | undefined, identity: string | null) =>
  useQuery({
    queryKey: queryKeys.proposal(draft ?? "", identity ?? ""),
    queryFn: ({ signal }) => fetchProposal(draft ?? "", identity ?? "", signal),
    enabled: draft !== undefined && identity !== null,
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
  });

export const useDraftProposal = (draft: string, identity: string | null) =>
  useQuery({
    queryKey: queryKeys.proposal(draft, identity ?? ""),
    queryFn: ({ signal }) => fetchProposal(draft, identity ?? "", signal),
    enabled: identity !== null,
    retry: false,
    staleTime: 0,
    refetchInterval: (query) =>
      ["queued", "running"].includes(query.state.data?.state ?? "") ? 1500 : false,
    refetchIntervalInBackground: false,
  });

// Requests, implementing, skeletons and tracks (M7). Generation is polled only while the
// server says it runs; a generation no worker finishes reads as failed, which ends the poll (#503).
const POLL_MS = 1500;
const generating = (state: string | undefined) =>
  state === "queued" || state === "running" ? POLL_MS : false;

export const useRequestReceipt = (receipt: string) =>
  useQuery({
    queryKey: queryKeys.requestReceipt(receipt),
    queryFn: ({ signal }) => fetchReceipt(receipt, signal),
    enabled: receipt !== "",
    retry: false,
  });

export const useRequests = (query: string) =>
  useQuery({
    queryKey: queryKeys.requestsPage(query),
    queryFn: ({ signal }) => fetchRequests(query, signal),
    retry: false,
    refetchInterval: (current) =>
      current.state.data?.some((row) => ["pending", "running"].includes(row.grouping_state))
        ? POLL_MS
        : false,
  });

export const useRequestFacets = () =>
  useQuery({
    queryKey: queryKeys.requestFacets,
    queryFn: ({ signal }) => fetchRequestFacets(signal),
    retry: false,
  });

export const useRequestTargets = () =>
  useQuery({
    queryKey: queryKeys.requestTargets,
    queryFn: ({ signal }) => fetchRequestTargets(signal),
    retry: false,
  });

export const useWork = () =>
  useQuery({ queryKey: queryKeys.work, queryFn: ({ signal }) => fetchWork(signal), retry: false });

export const useWorkers = () =>
  useQuery({
    queryKey: queryKeys.workers,
    queryFn: ({ signal }) => fetchWorkers(signal),
    retry: false,
  });

/** A request moved: the queue, its counts, merge targets and the work it may have become. */
export const requestsChanged = (client: QueryClient) =>
  Promise.all(
    [queryKeys.requests, queryKeys.requestFacets, queryKeys.requestTargets, queryKeys.work].map(
      (queryKey) => client.invalidateQueries({ queryKey }),
    ),
  );

/** Work moved: the work, who has it, and the requests it came from. */
export const workChanged = (client: QueryClient) =>
  Promise.all(
    [queryKeys.work, queryKeys.workers, queryKeys.requests].map((queryKey) =>
      client.invalidateQueries({ queryKey }),
    ),
  );

export const useSkeletons = () =>
  useQuery({
    queryKey: queryKeys.skeletons,
    queryFn: ({ signal }) => fetchSkeletons(signal),
    retry: false,
  });

export const useSkeleton = (identity: string) =>
  useQuery({
    queryKey: queryKeys.skeleton(identity),
    queryFn: ({ signal }) => fetchSkeleton(identity, signal),
    enabled: identity !== "",
    retry: false,
    refetchInterval: (query) => generating(query.state.data?.state),
  });

/** An import answered: it, the list, and the requests its stubs may have become. */
export async function skeletonMoved(client: QueryClient, made: SkeletonOut) {
  client.setQueryData(queryKeys.skeleton(made.public_id), made);
  await Promise.all(
    [queryKeys.skeletons, queryKeys.requests].map((queryKey) =>
      client.invalidateQueries({ queryKey }),
    ),
  );
}

/** Every topic and track there is (M8.9). */
export const useExplore = () =>
  useQuery({
    queryKey: queryKeys.explore,
    queryFn: ({ signal }) => fetchExplore(signal),
    retry: false,
  });

/** The goals' connecting text: asked for once, then polled only while it is generated. */
export function useRouteText(goals: readonly string[]) {
  const initial = useQuery({
    queryKey: queryKeys.routeText(goals),
    queryFn: () => askRouteText(goals),
    enabled: goals.length > 0,
    retry: false,
    staleTime: Number.POSITIVE_INFINITY,
    refetchOnWindowFocus: false,
  });
  const identity = initial.data?.public_id;
  const asked = generating(initial.data?.state) !== false;
  const current = useQuery({
    queryKey: queryKeys.routeTextBundle(identity ?? ""),
    queryFn: ({ signal }) => fetchRouteText(identity ?? "", signal),
    enabled: identity !== undefined && asked,
    retry: false,
    refetchInterval: (query) => generating(query.state.data?.state),
  });
  return current.data ?? initial.data;
}

export const useWeaveQueue = () =>
  useQuery({
    queryKey: queryKeys.weaveQueue,
    queryFn: ({ signal }) => fetchWeaveQueue(signal),
    retry: false,
  });

export const useWeaveReview = (identity: string) =>
  useQuery({
    queryKey: queryKeys.weaveReview(identity),
    queryFn: ({ signal }) => fetchWeaveReview(identity, signal),
    enabled: identity !== "",
    retry: false,
    refetchInterval: (query) => generating(query.state.data?.bundle.state),
  });

/** S9 changed a bundle: its review (when answered), the queue, and the public catalogue. */
export async function weaveChanged(client: QueryClient, answer?: WeaveReviewOut) {
  if (answer) client.setQueryData(queryKeys.weaveReview(answer.bundle.public_id), answer);
  await Promise.all(
    [queryKeys.weaveQueue, queryKeys.explore].map((queryKey) =>
      client.invalidateQueries({ queryKey }),
    ),
  );
}

/** The signed-in person's own account (M8.1 D4). */
export const useAccount = () =>
  useQuery({
    queryKey: queryKeys.account,
    queryFn: ({ signal }) => fetchAccount(signal),
    retry: false,
  });
