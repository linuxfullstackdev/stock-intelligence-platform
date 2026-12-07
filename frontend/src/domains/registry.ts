import type { DomainModuleDescriptor } from "../shared/types";

/**
 * Canonical 12 frontend domain descriptors mirroring backend `DOMAIN_REGISTRY` (ADR-002).
 * Primary navigation matches the 6 Agreed top-level navigation areas (MASTER_BLUEPRINT Sec 1.1).
 */
export const DOMAIN_MODULES = {
  academy: {
    key: "academy",
    displayName: "Academy (LMS)",
    phase: 9,
    routePath: "/academy",
    navigationGroup: "primary",
  },
  screener: {
    key: "screener",
    displayName: "Stock Screener",
    phase: 3,
    routePath: "/screener",
    navigationGroup: "primary",
  },
  trading_lab: {
    key: "trading_lab",
    displayName: "Trading Lab",
    phase: 7,
    routePath: "/trading-lab",
    navigationGroup: "primary",
  },
  portfolio: {
    key: "portfolio",
    displayName: "Portfolio",
    phase: 6,
    routePath: "/portfolio",
    navigationGroup: "primary",
  },
  ai_research: {
    key: "ai_research",
    displayName: "AI Research",
    phase: 8,
    routePath: "/ai-research",
    navigationGroup: "primary",
  },
  journal: {
    key: "journal",
    displayName: "Trade Journal",
    phase: 9,
    routePath: "/journal",
    navigationGroup: "primary",
  },
  accounts_ops: {
    key: "accounts_ops",
    displayName: "Accounts & Operations",
    phase: 1,
    routePath: "/accounts-ops",
    navigationGroup: "supporting",
  },
  instruments: {
    key: "instruments",
    displayName: "Instrument Master",
    phase: 2,
    routePath: "/instruments",
    navigationGroup: "supporting",
  },
  market_data: {
    key: "market_data",
    displayName: "Market Data & Corporate Actions",
    phase: 2,
    routePath: "/market-data",
    navigationGroup: "supporting",
  },
  fundamentals: {
    key: "fundamentals",
    displayName: "Fundamental Research",
    phase: 2,
    routePath: "/fundamentals",
    navigationGroup: "supporting",
  },
  technicals: {
    key: "technicals",
    displayName: "Technical Analysis",
    phase: 4,
    routePath: "/technicals",
    navigationGroup: "supporting",
  },
  mutual_funds: {
    key: "mutual_funds",
    displayName: "Mutual Fund Screener",
    phase: 5,
    routePath: "/mutual-funds",
    navigationGroup: "supporting",
  },
} as const satisfies Record<string, DomainModuleDescriptor>;

export type DomainKey = keyof typeof DOMAIN_MODULES;

export const DOMAIN_MODULE_LIST: readonly DomainModuleDescriptor[] = Object.values(DOMAIN_MODULES);
