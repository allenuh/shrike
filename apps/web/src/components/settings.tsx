"use client";

import { useState } from "react";
import { useApi } from "@/lib/api";
import { policySchema, sessionSchema } from "@/lib/contracts";
import { saveDensity, useDensity } from "@/lib/preferences";
import { Icon } from "./icons";
import { Badge, ErrorState, Heading, Loading, Panel } from "./ui";

export function Settings() {
  const policy = useApi("v1/dashboard/settings", policySchema);
  const session = useApi("auth/session", sessionSchema);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const storedDensity = useDensity();
  const [densityDraft, setDensity] = useState<string | null>(null);
  const density = densityDraft ?? storedDensity;
  const [logoutError, setLogoutError] = useState(false);
  if (policy.error)
    return (
      <ErrorState error={policy.error} retry={() => void policy.mutate()} />
    );
  if (session.error)
    return (
      <ErrorState error={session.error} retry={() => void session.mutate()} />
    );
  if (!policy.data || !session.data)
    return <Loading label="Loading settings" />;
  const data = policy.data;
  async function logout() {
    try {
      const response = await fetch("/api/backend/auth/logout", {
        method: "POST",
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error();
      window.location.replace(new URL("/login", window.location.origin).href);
    } catch {
      setLogoutError(true);
    }
  }
  return (
    <>
      <Heading title="Settings" />
      <div className="settings-layout">
        <Panel
          title={
            session.data?.mode === "demo"
              ? "Synthetic demo integration"
              : "GitHub App authorization"
          }
        >
          <div className="integration-card">
            <span className="integration-icon">
              <Icon name="github" size={28} />
            </span>
            <div>
              <strong>{session.data?.login || "Your account"}</strong>
              <p>
                {session.data?.mode === "demo"
                  ? "Read-only sample data. Not connected to GitHub."
                  : "Repository access is checked with GitHub on every request."}
              </p>
            </div>
            <Badge
              value={session.data?.mode === "demo" ? "demo" : "connected"}
            />
          </div>
          <div className="settings-row">
            <div>
              <strong>Session</strong>
              <p>
                HttpOnly session cookie. GitHub tokens are stored encrypted on
                the server.
              </p>
            </div>
            {session.data?.mode === "live" ? (
              <button className="button" onClick={() => void logout()}>
                Sign out
              </button>
            ) : (
              <span className="muted">Not available in demo</span>
            )}
          </div>
          {logoutError && (
            <p className="inline-alert" role="alert">
              Sign out couldn’t complete. Try again.
            </p>
          )}
        </Panel>

        <Panel
          title="Review policy"
          action={
            <span className="read-only-label">
              <Icon name="lock" size={12} />
              Read only
            </span>
          }
        >
          <div className="settings-row">
            <div>
              <strong>Language</strong>
              <p>Only changed files in this language are analyzed.</p>
            </div>
            <span className="value-label">{data.supported_language}</span>
          </div>
          <div className="settings-row">
            <div>
              <strong>AI provider</strong>
              <p>Used for automatic reviews.</p>
            </div>
            <Badge value={data.ai_provider} />
          </div>
          <div className="settings-row">
            <div>
              <strong>Publication threshold</strong>{" "}
              <p>
                Medium or higher correctness, security and reliability findings.
              </p>
            </div>
            <span className="value-label">
              ≥ {Math.round(data.minimum_confidence * 100)}% confidence
            </span>
          </div>
          <div className="settings-row">
            <div>
              <strong>Comment limit</strong>
              <p>
                Findings that can’t be placed inline go in the review summary.
              </p>
            </div>
            <span className="value-label">
              {data.maximum_published_findings} findings / review
            </span>
          </div>
          <div className="settings-row">
            <div>
              <strong>GitHub publishing</strong>
              <p>
                Comments only. Never approves, requests changes, merges or edits
                code.
              </p>
            </div>
            <Badge value={data.publishing} />
          </div>
        </Panel>

        <Panel title="Table density">
          <form
            className="preference-form"
            onSubmit={(event) => {
              event.preventDefault();
              try {
                saveDensity(density);
                document.documentElement.dataset.density = density;
                setSaved(true);
                setSaveError(false);
              } catch {
                setSaved(false);
                setSaveError(true);
              }
            }}
          >
            <fieldset>
              <legend className="sr-only">Choose table density</legend>
              {[
                {
                  value: "comfortable",
                  label: "Comfortable",
                  detail: "Default row height",
                },
                {
                  value: "compact",
                  label: "Compact",
                  detail: "Shorter rows",
                },
              ].map((option) => (
                <label
                  className={`density-option ${density === option.value ? "density-selected" : ""}`}
                  key={option.value}
                >
                  <input
                    type="radio"
                    name="density"
                    value={option.value}
                    checked={density === option.value}
                    onChange={() => {
                      setDensity(option.value);
                      setSaved(false);
                      setSaveError(false);
                    }}
                  />
                  <span>
                    <strong>{option.label}</strong>
                    <small>{option.detail}</small>
                  </span>
                </label>
              ))}
            </fieldset>
            {saveError && (
              <p className="inline-alert" role="alert">
                This browser blocked preference storage. Your preference was not
                saved.
              </p>
            )}
            <div className="preference-footer">
              <span role="status">
                {saved
                  ? "Saved to this browser."
                  : "Applies to tables in this browser."}
              </span>
              <button className="button button-primary" type="submit">
                Save preference
              </button>
            </div>
          </form>
        </Panel>
      </div>
    </>
  );
}
