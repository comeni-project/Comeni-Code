// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit.
import type { CalloutKind, Display, Level, LinkKind, NodeOut, ResourceKind, Role } from "./schema";

export type BlockKind = NodeOut["blocks"][number]["kind"];

export const CALLOUT_KINDS = ["misconception","caveat","convention"] as const satisfies readonly CalloutKind[];
export const DISPLAYS = ["embed","link"] as const satisfies readonly Display[];
export const DRAFTED_BLOCKS = ["text","callout","sequence","math","example"] as const satisfies readonly BlockKind[];
export const LEVELS = ["first-steps","foundations","introductory","intermediate","advanced"] as const satisfies readonly Level[];
export const LICENCES = ["CC BY 4.0","CC BY-SA 4.0","CC0 1.0","Public domain"] as const satisfies readonly string[];
export const LINK_KINDS = ["needs","goes-deeper","related"] as const satisfies readonly LinkKind[];
export const RESOURCE_KINDS = ["video","reading","tutorial","exercise"] as const satisfies readonly ResourceKind[];
export const ROLES = ["author","reviewer","operator"] as const satisfies readonly Role[];
export const LIMITS = {"examQuestions":4,"goals":3,"hints":3,"imageBytes":2097152,"minutes":600,"password":10,"peers":4,"steps":{"least":3,"most":8}} as const;
/** The field each kind of block carries its text in; null for one that only places something. */
export const BLOCK_TEXT = {"callout":"markdown","example":"markdown","figure":"caption","image":"caption","math":"tex","problem":null,"sequence":"letters","text":"markdown","try":null} as const satisfies Record<BlockKind, string | null>;
/** Each kind of item a ref names (`block/3`): its fields, a place in a list or a name. */
export const ITEM_REFS = {"block":{"at":"place"},"exam":{"question":"name"},"figure":{"stem":"name"},"node":{},"problem":{},"resource":{"at":"place"},"try":{"question":"name"}} as const;
