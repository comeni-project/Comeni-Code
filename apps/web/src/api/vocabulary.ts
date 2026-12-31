// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit.
import type { CalloutKind, Display, DraftState, Level, LinkKind, NodeOut, RequestState, ResourceKind, Role, SkeletonIn, TextState, WorkItemOut } from "./schema";

export type BlockKind = NodeOut["blocks"][number]["kind"];

export const CALLOUT_KINDS = ["misconception","caveat","convention"] as const satisfies readonly CalloutKind[];
export const DISPLAYS = ["embed","link"] as const satisfies readonly Display[];
export const DRAFTED_BLOCKS = ["text","callout","sequence","math","example"] as const satisfies readonly BlockKind[];
export const LEVELS = ["first-steps","foundations","introductory","intermediate","advanced"] as const satisfies readonly Level[];
export const LICENCES = ["CC BY 4.0","CC BY-SA 4.0","CC0 1.0","Public domain"] as const satisfies readonly string[];
export const LINK_KINDS = ["needs","goes-deeper","related"] as const satisfies readonly LinkKind[];
export const LIVE_REQUESTS = ["requested","snoozed","accepted","implementing"] as const satisfies readonly RequestState[];
export const REQUEST_STATES = ["requested","snoozed","accepted","implementing","merged","declined"] as const satisfies readonly RequestState[];
export const RESOURCE_KINDS = ["video","reading","tutorial","exercise"] as const satisfies readonly ResourceKind[];
export const ROLES = ["author","reviewer","operator"] as const satisfies readonly Role[];
export const SKELETON_SOURCES = ["openstax","college-board","galaxy-training","carpentries"] as const satisfies readonly SkeletonIn["kind"][];
export const STAGES = ["accepted","writing","waiting for review","approved","live","discarded"] as const satisfies readonly WorkItemOut["stage"][];
export const TEXT_STATES = ["pending","ready","rewriting","approved"] as const satisfies readonly TextState[];
export const TRIAGED = ["requested","snoozed"] as const satisfies readonly RequestState[];
/** Each state's one label (states and writers spec, S4). */
export const DRAFT_LABELS = {"approved":"Approved","discarded":"Discarded","landed":"Landed","open":"Open","submitted":"In review"} as const satisfies Record<DraftState, string>;
export const REQUEST_LABELS = {"accepted":"accepted","declined":"declined","implementing":"implementing","merged":"merged","requested":"Needs triage","snoozed":"snoozed"} as const satisfies Record<RequestState, string>;
export const LIMITS = {"examQuestions":4,"goals":3,"hints":3,"imageBytes":2097152,"linkDays":3,"minutes":600,"password":10,"peers":4,"steps":{"least":3,"most":8}} as const;
/** The field each kind of block carries its text in; null for one that only places something. */
export const BLOCK_TEXT = {"callout":"markdown","example":"markdown","figure":"caption","image":"caption","math":"tex","problem":null,"sequence":"letters","text":"markdown","try":null} as const satisfies Record<BlockKind, string | null>;
/** Each kind of item a ref names (`block/3`): its fields, a place in a list or a name. */
export const ITEM_REFS = {"block":{"at":"place"},"exam":{"question":"name"},"figure":{"stem":"name"},"node":{},"problem":{},"resource":{"at":"place"},"try":{"question":"name"}} as const;
