"use client";
import { useSearchParams } from "next/navigation";
import { Icon, ShrikeMark } from "./icons";

export function Login() {
  const search = useSearchParams();
  return (
    <div className="login-page">
      <header className="login-header">
        <span className="brand">
          <ShrikeMark />
          <span>shrike</span>
        </span>
        <a
          href="https://github.com/allenuh/shrike"
          target="_blank"
          rel="noopener noreferrer"
        >
          Source
        </a>
      </header>
      <main className="login-main">
        <div className="login-hero">
          <section className="login-copy" aria-labelledby="login-title">
            <div>
              <h1 id="login-title">
                Every finding,
                <br />
                pinned to its line.
              </h1>
              <p>
                Shrike checks each pull request with static analysis and an
                optional language model, keeps only findings it can trace to a
                changed line, and posts them as one advisory comment review.
              </p>
            </div>
            <div className="login-form">
              {search.has("error") && (
                <div role="alert" className="inline-alert">
                  Authorization couldn’t be completed. Start a new sign-in
                  attempt.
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
                <Icon name="arrow" />
              </a>
              <p>
                You’ll only see repositories that both your GitHub account and
                the Shrike App can access. In local demo mode, Continue opens
                the read-only synthetic workspace without contacting GitHub.
              </p>
            </div>
          </section>
          <section className="login-art" aria-label="Example review comment">
            <div className="example-comment">
              <div>
                <header>
                  <span>
                    <ShrikeMark />
                    shrikeai[bot]
                  </span>
                  <span>commented</span>
                </header>
                <div className="example-code">
                  <span>pantry/report.py · line 14</span>
                  return sum(...) / (len(items) - 1)
                </div>
                <div className="tags">
                  <span className="badge badge-high">High</span>
                  <span className="rule-label mono">division-by-zero</span>
                </div>
                <p>
                  Wrong average for every list, and ZeroDivisionError for a
                  single item. Divide by len(items).
                </p>
              </div>
            </div>
          </section>
        </div>
        <section className="login-principles" aria-label="How Shrike works">
          <div>
            <span className="stat-icon">
              <Icon name="shield" size={17} />
            </span>
            <span>
              <strong>Advisory by design</strong>
              <p>Comments only. No approvals, merges or code changes.</p>
            </span>
          </div>
          <div>
            <span className="stat-icon">
              <Icon name="lock" size={17} />
            </span>
            <span>
              <strong>Repository-scoped access</strong>
              <p>Checked against GitHub on every request.</p>
            </span>
          </div>
          <div>
            <span className="stat-icon">
              <Icon name="check" size={17} />
            </span>
            <span>
              <strong>Server-managed sessions</strong>
              <p>GitHub credentials never enter your browser.</p>
            </span>
          </div>
        </section>
      </main>
    </div>
  );
}
