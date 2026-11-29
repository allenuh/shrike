"use client";
import { useSearchParams } from "next/navigation";
import { Icon, ShrikeMark } from "./icons";

export function Login() {
  const search = useSearchParams();
  return (
    <div className="login-page">
      <main className="login-main">
        <ShrikeMark />
        <h1>Sign in to Shrike</h1>
        <div className="login-form">
          {search.has("error") && (
            <div role="alert" className="inline-alert">
              Sign-in couldn’t be completed. Try again.
            </div>
          )}
          {/* OAuth must use a full navigation, without route prefetch or client caching. */}
          {/* eslint-disable-next-line @next/next/no-html-link-for-pages */}
          <a
            className="button button-primary login-button"
            href="/api/backend/auth/github/start"
          >
            <Icon name="github" />
            Continue with GitHub
          </a>
          <p>
            You’ll see repositories that both your GitHub account and the Shrike
            App can access.
          </p>
        </div>
        <p className="login-note">
          In demo mode, Continue opens a read-only sample workspace without
          contacting GitHub.
        </p>
      </main>
    </div>
  );
}
