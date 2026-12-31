// /sign-in/error, where allauth sends a provider sign-in it stopped (M4A.3). A closed GitHub
// sign-up names its three reasons (M8.1 D1, D2); anything else is named as allauth gave it.
import { Link, useSearchParams } from "react-router";
import { useMe } from "../api/queries";
import { SECONDARY } from "../layout/buttons";
import { usePageTitle } from "../layout/title";
import { AuthCard, AuthPage } from "./AuthCard";

export function SignInErrorPage() {
  usePageTitle("Sign-in failed");
  const [params] = useSearchParams();
  const me = useMe();
  const closed = me.data?.site.sign_up === false;
  const reason = params.get("error") ?? "no reason given";
  if (me.isPending) return <AuthPage>{null}</AuthPage>; // which words are true is not known yet
  return (
    <AuthPage>
      {reason === "signup_closed" && closed ? (
        <AuthCard
          title="No account here uses that GitHub account"
          lead="Whoever runs this site adds its people. Ask them for an account, or sign in with your email and password."
        >
          <Link to="/sign-in" className={`${SECONDARY} self-start`}>
            Back to Sign in
          </Link>
        </AuthCard>
      ) : reason === "signup_closed" ? (
        <AuthCard
          title="GitHub couldn’t create your account"
          lead="To sign up with GitHub, tick “I’m 13 or older” first, and make sure GitHub has a verified email. If that address already has an account, sign in with its password."
        >
          <Link to="/sign-up" className={`${SECONDARY} self-start`}>
            Back to sign-up
          </Link>
        </AuthCard>
      ) : (
        <AuthCard
          title="Signing in didn’t finish"
          lead={`The provider’s sign-in stopped (${reason}). Try again, or use your email and password.`}
        >
          <Link to="/sign-in" className={`${SECONDARY} self-start`}>
            Back to Sign in
          </Link>
        </AuthCard>
      )}
    </AuthPage>
  );
}
