// The code step (M8.1, the SignUp board): after sign-up, and when an account not yet verified
// signs in. allauth mailed a six-digit code; a right one signs the account in.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { FormRefused, resendCode, verifyEmail } from "../api/auth";
import { sentenceOf } from "../api/client";
import { withNext } from "../common/next";
import { PRIMARY } from "../layout/buttons";
import { Field, TextInput } from "../ui/Field";
import { AuthCard } from "./AuthCard";

const WRONG = "That code doesn’t match, or it has expired. Try again or send a new one.";
const ENDED = "This code has expired. Sign in again to get a new one.";

/** allauth ends the code's flow after it expires or its tries run out, answering 409 to both
 * calls; only signing in again mails a new code (final review). */
const ended = (error: Error | null) => error instanceof FormRefused && error.status === 409;

interface Props {
  email: string;
  onDone: () => Promise<void>;
  /** Where signing in again returns to. */
  next?: string;
}

export function VerifyEmail({ email, onDone, next = "/" }: Props) {
  const [code, setCode] = useState("");
  const confirm = useMutation({ mutationFn: () => verifyEmail(code.trim()), onSuccess: onDone });
  const resend = useMutation({ mutationFn: resendCode });
  if (ended(confirm.error) || ended(resend.error)) {
    return (
      <AuthCard title="Check your email" lead={ENDED}>
        <Link to={withNext("/sign-in", next)} className={PRIMARY}>
          Sign in again
        </Link>
      </AuthCard>
    );
  }
  return (
    <AuthCard
      title="Check your email"
      lead={
        <>
          We sent a 6-digit code to <b className="font-semibold text-ink">{email}</b>.
        </>
      }
    >
      <form
        className="flex flex-col gap-[18px]"
        onSubmit={(event) => {
          event.preventDefault();
          confirm.mutate();
        }}
      >
        <Field
          label="Code"
          className="flex flex-col gap-1.5"
          labelClassName="text-[13px] font-medium"
        >
          <TextInput
            value={code}
            onChange={(event) => setCode(event.target.value)}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            aria-invalid={confirm.isError}
            className="h-[54px] rounded-control border border-border-2 bg-surface px-3 font-mono text-[22px] font-semibold tracking-[0.5em]"
          />
        </Field>
        {confirm.isError && <p className="text-[13.5px] font-medium text-open">{WRONG}</p>}
        <button type="submit" className={PRIMARY} disabled={confirm.isPending}>
          Confirm
        </button>
      </form>
      <p className="text-[13.5px] text-ink-2">
        No email? Check spam, or{" "}
        <button
          type="button"
          className="text-sel"
          onClick={() => resend.mutate()}
          disabled={resend.isPending}
        >
          Send a new code
        </button>
        {resend.isSuccess && " — sent."}
      </p>
      {resend.error !== null && (
        <p className="text-[13.5px] text-open">
          {resend.error instanceof FormRefused ? resend.error.message : sentenceOf(resend.error)}
        </p>
      )}
    </AuthCard>
  );
}
