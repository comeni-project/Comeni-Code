// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit.
import type { CalloutKind, Display, Level, ResourceKind, Role } from "./schema";

export const CALLOUT_KINDS = ["misconception","caveat","convention"] as const satisfies readonly CalloutKind[];
export const DISPLAYS = ["embed","link"] as const satisfies readonly Display[];
export const LEVELS = ["first-steps","foundations","introductory","intermediate","advanced"] as const satisfies readonly Level[];
export const LICENCES = ["CC BY 4.0","CC BY-SA 4.0","CC0 1.0","Public domain"] as const satisfies readonly string[];
export const RESOURCE_KINDS = ["video","reading","tutorial","exercise"] as const satisfies readonly ResourceKind[];
export const ROLES = ["author","reviewer","operator"] as const satisfies readonly Role[];
export const LIMITS = {"examQuestions":4,"goals":3,"hints":3,"imageBytes":2097152,"minutes":600,"password":10,"peers":4,"steps":{"least":3,"most":8}} as const;
