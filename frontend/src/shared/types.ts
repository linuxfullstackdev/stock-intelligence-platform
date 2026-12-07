/**
 * Shared frontend platform types mirroring backend `shared_finance` & `core.layers` (ADR-002 / ADR-004).
 */

export type FreshnessTier = "EOD" | "DELAYED_15M" | "LIVE" | "SYNTHETIC";

export type StatementBasis = "CONSOLIDATED" | "STANDALONE";

export type MissingReason =
  | "NOT_REPORTED"
  | "INSUFFICIENT_HISTORY"
  | "ZERO_DENOMINATOR"
  | "SOURCE_UNAVAILABLE";

/**
 * Every data-driven view must explicitly support all five UI states (REQ-065).
 */
export type UiLoadState = "loading" | "empty" | "partial" | "stale" | "error";

/** Decimal monetary/ratio values serialized as exact strings to prevent IEEE-754 float drift. */
export type DecimalString = string;

/** ISO-8601 timestamp displayed in Asia/Kolkata (IST). */
export type IstTimestamp = string;

export type NavigationGroup = "primary" | "supporting";

export interface DomainModuleDescriptor {
  readonly key: string;
  readonly displayName: string;
  readonly phase: number;
  readonly routePath: string;
  readonly navigationGroup: NavigationGroup;
}
