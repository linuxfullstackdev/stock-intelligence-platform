import { describe, expect, it } from "vitest";
import { hasRole, type UserProfile } from "./contracts";

describe("accounts_ops RBAC helpers (SIP-20 / B4)", () => {
  const activeLearner: UserProfile = {
    user_id: "00000000-0000-0000-0000-000000000001",
    email: "learner@example.com",
    display_name: "Learner",
    roles: ["investor_trader", "learner"],
    is_active: true,
    preferred_exchange: "NSE",
    default_statement_basis: "CONSOLIDATED",
    ai_private_data_opt_in: false,
    display_timezone: "Asia/Kolkata",
    created_at_ist: "2026-12-07T10:00:00+05:30",
    updated_at_ist: "2026-12-07T10:00:00+05:30",
  };

  it("checks active user roles safely", () => {
    expect(hasRole(activeLearner, "investor_trader")).toBe(true);
    expect(hasRole(activeLearner, "admin")).toBe(false);
    expect(hasRole({ ...activeLearner, is_active: false }, "investor_trader")).toBe(false);
  });
});
