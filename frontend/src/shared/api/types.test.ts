import { describe, expectTypeOf, it } from "vitest";
import type { ApiSchema } from "./types";
import type { AuthSession, UserProfile, UserRole } from "@/domains/accounts_ops/contracts";

// `npm run typecheck` is what enforces these.
describe("Generated API types (E6 / SIP-64)", () => {
  it("replace the handwritten account types", () => {
    expectTypeOf<UserProfile>().toEqualTypeOf<ApiSchema<"UserProfileResponse">>();
    expectTypeOf<AuthSession>().toEqualTypeOf<ApiSchema<"AuthSessionResponse">>();
    expectTypeOf<UserRole>().toEqualTypeOf<
      "investor_trader" | "learner" | "author_editor" | "admin"
    >();
  });

  it("cover endpoints added by other modules", () => {
    expectTypeOf<ApiSchema<"AuditEventPage">["total"]>().toEqualTypeOf<number>();
    expectTypeOf<ApiSchema<"QualityReportContract">["latest_trading_day"]>().toEqualTypeOf<
      string | null
    >();
  });
});
