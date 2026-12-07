import { describe, expect, it } from "vitest";
import { DOMAIN_MODULE_LIST, DOMAIN_MODULES } from "./registry";

describe("Frontend domain registry (ADR-002 / SIP-17 / SIP-19)", () => {
  it("exposes all 12 canonical domain modules with unique routes", () => {
    expect(DOMAIN_MODULE_LIST).toHaveLength(12);
    const routes = DOMAIN_MODULE_LIST.map((mod) => mod.routePath);
    expect(new Set(routes).size).toBe(12);
    for (const route of routes) {
      expect(route.startsWith("/")).toBe(true);
    }
  });

  it("assigns the 6 agreed primary navigation areas correctly", () => {
    const primaryKeys = DOMAIN_MODULE_LIST.filter(
      (mod) => mod.navigationGroup === "primary",
    ).map((mod) => mod.key);

    expect(primaryKeys).toEqual([
      DOMAIN_MODULES.academy.key,
      DOMAIN_MODULES.screener.key,
      DOMAIN_MODULES.trading_lab.key,
      DOMAIN_MODULES.portfolio.key,
      DOMAIN_MODULES.ai_research.key,
      DOMAIN_MODULES.journal.key,
    ]);
  });
});
