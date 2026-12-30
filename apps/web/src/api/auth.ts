// allauth's headless API for the browser (M4.3 spec, M4A.3; M4.8a spec, M4S.2–M4S.3).
//
// allauth answers in its own shape, `{status, errors: [{message, param}]}`, so a refusal becomes
// a `FormRefused` holding the sentences by field, and a form shows each beside its input.
import { csrfToken, getJson, sendJson } from "./client";

const BASE = "/_allauth/browser/v1";

export interface Provider {
  id: string;
  name: string;
}

interface ConfigAnswer {
  data: { socialaccount?: { providers: Provider[] } };
}

interface AllauthAnswer {
  status: number;
  errors?: { message: string; param?: string }[];
  data?: { flows?: { id: string; is_pending?: boolean }[] };
}

/** Where a sign-in or sign-up stands: signed in, or waiting for the mailed code (M8.1 D1). */
export type Step = "done" | "verify";

/** The sign-in providers allauth has configured: one button each (M4S.2). */
export const fetchProviders = async (signal?: AbortSignal): Promise<Provider[]> =>
  (await getJson<ConfigAnswer>(`${BASE}/config`, signal)).data.socialaccount?.providers ?? [];

// allauth's refusals that carry no sentence of their own. A 401 with no pending step is a
// deactivated account here; one waiting for the mailed code is a Step, not a refusal.
const WITHOUT_SENTENCE: Record<number, string> = {
  401: "This account can’t sign in; it may have been deactivated. Ask an operator.",
  403: "That isn’t allowed here.",
  409: "You are signed in already.",
  429: "Too many tries; wait a few minutes and try again.",
};

/** allauth refused a form: its sentences, by the field they are about ("" for the form). */
export class FormRefused extends Error {
  readonly byField: Readonly<Record<string, string[]>>;
  /** allauth's status: 409 to a code means its flow has ended (an expired code, or no tries). */
  readonly status: number;

  constructor(byField: Record<string, string[]>, status = 0) {
    super(Object.values(byField).flat().join(" "));
    this.name = "FormRefused";
    this.byField = byField;
    this.status = status;
  }

  static of(answer: AllauthAnswer): FormRefused {
    const byField: Record<string, string[]> = {};
    for (const { message, param } of answer.errors ?? []) {
      const field = param ?? "";
      byField[field] = [...(byField[field] ?? []), message];
    }
    if (Object.keys(byField).length === 0) {
      byField[""] = [WITHOUT_SENTENCE[answer.status] ?? `HTTP ${answer.status}`];
    }
    return new FormRefused(byField, answer.status);
  }
}

async function post(path: string, body: unknown, done: readonly number[] = [200]) {
  const answer = await sendJson<AllauthAnswer>(
    "POST",
    `${BASE}${path}`,
    body,
    [400, 401, 403, 409, 429],
  );
  if (!done.includes(answer.status)) throw FormRefused.of(answer);
  return answer;
}

const waitsForCode = (answer: AllauthAnswer) =>
  answer.status === 401 &&
  (answer.data?.flows ?? []).some((flow) => flow.id === "verify_email" && flow.is_pending);

/** A sign-in or sign-up: signed in, or waiting for the code allauth mailed. */
async function stepOf(path: string, body: unknown): Promise<Step> {
  const answer = await post(path, body, [200, 401]);
  if (answer.status === 200) return "done";
  if (waitsForCode(answer)) return "verify";
  throw FormRefused.of(answer);
}

export const signIn = (email: string, password: string) =>
  stepOf("/auth/login", { email, password });

/** Anyone 13 or older signs up (M8.1); an email account then enters the mailed code. */
export const signUp = (email: string, password: string, thirteenOrOlder: boolean) =>
  stepOf("/auth/signup", { email, password, thirteen_or_older: thirteenOrOlder });

/** The mailed six-digit code; a right one signs the account in. */
export const verifyEmail = async (code: string): Promise<void> => {
  await post("/auth/email/verify", { key: code });
};

/** Mail a fresh code (allauth allows one each ten seconds). */
export const resendCode = async (): Promise<void> => {
  await post("/auth/email/verify/resend", {});
};

/** Sign in again with the password, for an action that needs a recent sign-in (M8.1 D4). */
export const reauthenticate = async (password: string): Promise<void> => {
  await post("/auth/reauthenticate", { password });
};

/** Record the 13-or-older confirmation before GitHub's redirect (M8.1 D2). */
export const confirmAge = () => sendJson<void>("POST", "/api/account/age", undefined, [204]);

export const requestPasswordReset = (email: string) => post("/auth/password/request", { email });

/** Whose account a password link opens, or null when it no longer works. The secret goes in a header,
 * never an address, so no log holds it (self-hosting part 5, A2). */
export async function fetchPasswordLink(key: string, signal?: AbortSignal): Promise<string | null> {
  const answer = await getJson<{ data?: { user?: { email?: string } } }>(
    `${BASE}/auth/password/reset`,
    signal,
    [400],
    { "X-Password-Reset-Key": key },
  );
  return answer.data?.user?.email ?? null;
}

// A reset that worked answers 401 here: the password is set, and nobody is signed in by it.
export const resetPassword = async (key: string, password: string): Promise<void> => {
  await post("/auth/password/reset", { key, password }, [200, 401]);
};

// allauth answers a sign-out with 401: nobody is signed in now.
export async function signOut(): Promise<void> {
  await sendJson("DELETE", `${BASE}/auth/session`, undefined, [401]);
}

/** Leave for `provider`'s sign-in through allauth's redirect form; it comes back to `next`. */
export function continueWith(provider: string, next: string): void {
  const form = document.createElement("form");
  form.method = "POST";
  form.action = `${BASE}/auth/provider/redirect`;
  const fields = {
    provider,
    callback_url: next,
    process: "login",
    csrfmiddlewaretoken: csrfToken(),
  };
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    input.value = value;
    form.append(input);
  }
  document.body.append(form);
  form.submit();
}
