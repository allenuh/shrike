"use client";

import { useApi } from "@/lib/api";
import { operationsSchema } from "@/lib/contracts";
import { Icon } from "./icons";
import {
  Badge,
  ErrorState,
  Heading,
  Loading,
  Panel,
  shortDate,
  Stat,
} from "./ui";

export function SystemStatus() {
  const result = useApi("v1/dashboard/operations", operationsSchema);
  if (result.error)
    return (
      <ErrorState error={result.error} retry={() => void result.mutate()} />
    );
  if (!result.data) return <Loading label="Loading system status" />;
  const data = result.data;
  return (
    <>
      <Heading
        title="System status"
        action={
          <button className="button" onClick={() => void result.mutate()}>
            <Icon name="refresh" size={15} />
            Refresh
          </button>
        }
      />
      <div className="system-banner">
        <span className="system-banner-icon">
          <Icon name="status" size={27} />
        </span>
        <div>
          <h2>
            {data.database === "synthetic"
              ? "Demo operational snapshot"
              : "Database snapshot available"}
          </h2>
          <p>As of {shortDate(data.as_of)} UTC</p>
        </div>
        <Badge
          value={
            data.expired_leases || data.uncertain_publications
              ? "attention"
              : "snapshot"
          }
        />
      </div>
      <div className="stats-grid">
        <Stat
          label="Pending reviews"
          value={String(data.pending)}
          detail={`${data.undispatched} undispatched messages`}
          icon="review"
        />
        <Stat
          label="Running reviews"
          value={String(data.running)}
          detail={`${data.active_leases} active execution leases`}
          icon="status"
        />
        <Stat
          label="Waiting to retry"
          value={String(data.retry_wait)}
          detail="Scheduled retries"
          icon="refresh"
        />
        <Stat
          label="Publication uncertainty"
          value={String(data.uncertain_publications)}
          detail="In flight, uncertain or partial"
          icon="alert"
        />
      </div>
      <div className="overview-middle">
        <Panel title="Processing">
          <div className="signal-row">
            <div>
              <span className="signal-icon">
                <Icon name="repository" />
              </span>
              <div>
                <strong>Database</strong>
                <p>
                  {data.database === "synthetic"
                    ? "Sample data. No database query."
                    : "Read succeeded"}
                </p>
              </div>
            </div>
            <Badge
              value={data.database === "synthetic" ? "demo" : "reachable"}
            />
          </div>
          <div className="signal-row">
            <div>
              <span className="signal-icon">
                <Icon name="clock" />
              </span>
              <div>
                <strong>Oldest pending review</strong>
                <p>Age of the oldest queued review</p>
              </div>
            </div>
            <strong className="mono">
              {data.oldest_pending_seconds === null
                ? "—"
                : `${Math.round(data.oldest_pending_seconds)}s`}
            </strong>
          </div>
          <div className="signal-row">
            <div>
              <span className="signal-icon">
                <Icon name="shield" />
              </span>
              <div>
                <strong>Expired execution leases</strong>
                <p>Running reviews whose worker lease expired</p>
              </div>
            </div>
            <Badge value={data.expired_leases ? "attention" : "none"} />{" "}
            <span className="mono">{data.expired_leases}</span>
          </div>
        </Panel>
        <Panel title="Telemetry">
          <div className="telemetry">
            <div>
              <Icon name="status" />
              <strong>Worker heartbeat</strong>
              <span>Not instrumented</span>
            </div>
            <p>
              Worker liveness isn’t reported. An active lease doesn’t prove a
              worker is running.
            </p>
            <div>
              <Icon name="branch" />
              <strong>Redis reachability</strong>
              <span>Not measured</span>
            </div>
            <p>
              This page doesn’t check the broker or show queues outside your
              repositories.
            </p>
          </div>
        </Panel>
      </div>
      <div className="scope-note">
        <Icon name="lock" size={15} />
        <span>Covers only repositories you can access.</span>
      </div>
    </>
  );
}
