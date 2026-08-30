import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import FaultInjectionBar from "./FaultInjectionBar";
import { HEALTHY_IMPACT, SCENARIOS } from "@/lib/incident-scenarios";

const OUTAGE = SCENARIOS.find((s) => s.key === "500_OUTAGE")!;

function setup(simState: Record<string, unknown> = {}) {
  const onMutated = vi.fn();
  const onReset = vi.fn();
  const showToast = vi.fn();
  render(
    <FaultInjectionBar
      simState={simState}
      onMutated={onMutated}
      onReset={onReset}
      showToast={showToast}
    />,
  );
  return { onMutated, onReset, showToast };
}

const click = async (name: RegExp) => {
  await act(async () => {
    screen.getByRole("button", { name }).click();
  });
};

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => ({}) })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("FaultInjectionBar", () => {
  it("says the system is healthy when nothing is injected", () => {
    setup({ active_anomaly: "NONE" });

    expect(screen.getByText(HEALTHY_IMPACT)).toBeTruthy();
    expect(screen.getByText(/HTTP 200 HEALTHY/)).toBeTruthy();
  });

  // The old bar could not answer "what is running?" -- the scenario buttons
  // looked identical whether or not their fault was live.
  it("marks the running fault as pressed and describes what it is doing", () => {
    setup({ active_anomaly: "500_OUTAGE", kpis: { active_http_status: 500 } });

    const chip = screen.getByRole("button", { name: new RegExp(OUTAGE.label) });
    expect(chip.getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(OUTAGE.impact)).toBeTruthy();
    expect(screen.getByText(/HTTP 500 OUTAGE/)).toBeTruthy();
  });

  it("leaves every other fault unpressed", () => {
    setup({ active_anomaly: "500_OUTAGE" });

    for (const scenario of SCENARIOS.filter((s) => s.key !== "500_OUTAGE")) {
      const chip = screen.getByRole("button", { name: new RegExp(scenario.label) });
      expect(chip.getAttribute("aria-pressed")).toBe("false");
    }
  });

  it("shows a mitigated badge once a remediation has landed", () => {
    setup({ active_anomaly: "500_OUTAGE", active_remediation: "BUDGET_PAUSED" });

    expect(screen.getByText("MITIGATED")).toBeTruthy();
  });

  it("injects the scenario the operator clicked", async () => {
    const { onMutated, showToast } = setup({ active_anomaly: "NONE" });

    await click(/Bot Flood/);

    const [url, init] = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/mock/inject");
    expect(JSON.parse(init.body)).toEqual({ scenario: "BOT_FLOOD" });
    expect(onMutated).toHaveBeenCalled();
    expect(showToast).toHaveBeenCalled();
  });

  it("resets the stream and hands the dashboard its own teardown", async () => {
    const { onReset, onMutated } = setup({ active_anomaly: "500_OUTAGE" });

    await click(/Reset baseline/);

    expect((fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0]).toBe("/api/mock/reset");
    expect(onReset).toHaveBeenCalled();
    expect(onMutated).toHaveBeenCalled();
  });

  it("names the purchase button for what will actually happen during an outage", () => {
    setup({ active_anomaly: "500_OUTAGE", kpis: { active_http_status: 500 } });

    expect(screen.getByRole("button", { name: /Attempt purchase/ })).toBeTruthy();
  });

  // The old handlers were bare async onClick, so a double-click fired the
  // request twice against shared simulator state.
  it("drops a second click while a request is still in flight", async () => {
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => { release = resolve; });
    vi.stubGlobal("fetch", vi.fn(async () => {
      await gate;
      return { ok: true, json: async () => ({}) };
    }));
    setup({ active_anomaly: "NONE" });

    await act(async () => {
      screen.getByRole("button", { name: /Pixel Loop/ }).click();
    });
    await act(async () => {
      screen.getByRole("button", { name: /Bot Flood/ }).click();
    });

    expect((fetch as unknown as ReturnType<typeof vi.fn>).mock.calls).toHaveLength(1);

    await act(async () => { release(); });
  });

  it("tells the operator when the simulator cannot be reached", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new Error("ECONNREFUSED"); }));
    const { showToast } = setup({ active_anomaly: "NONE" });

    await click(/Pixel Loop/);

    expect(showToast).toHaveBeenCalledWith(expect.stringContaining("did not respond"), "error");
  });
});
