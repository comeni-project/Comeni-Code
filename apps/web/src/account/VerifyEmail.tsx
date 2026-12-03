// The code step (M8.1, the SignUp board): after sign-up, and when an account not yet verified
// signs in. allauth mailed a six-digit code; a right one signs the account in.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { resendCode, verifyEmail } from "../api/auth";
import { PRIMARY } from "../layout/buttons";
import { AuthCard } from "./AuthCard";

const WRONG = "That code doesn’t match, or it has expired. Try again or send a new one.";

export function VerifyEmail({ email, onDone }: { email: string; onDone: () => Promise<void> }) {
  const [code, setCode] = useState("");
  const confirm = useMutation({ mutationFn: () => verifyEmail(code.trim()), onSuccess: onDone });
  const resend = useMutation({ mutationFn: resendCode });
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
        <label className="flex flex-col gap-1.5">
          <span className="text-[13px] font-medium">Code</span>
          <input
            value={code}
            onChange={(event) => setCode(event.target.value)}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            aria-invalid={confirm.isError}
            className="h-[54px] rounded-control border border-border-2 bg-surface px-3 font-mono text-[22px] font-semibold tracking-[0.5em]"
          />
        </label>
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
    </AuthCard>
  );
}
