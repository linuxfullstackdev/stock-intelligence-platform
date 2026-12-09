import type { IstTimestamp, StatementBasis } from "../../shared/types";

export type UserRole = "investor_trader" | "learner" | "author_editor" | "admin";

export interface UserProfile {
  readonly user_id: string;
  readonly email: string;
  readonly display_name: string;
  readonly roles: readonly UserRole[];
  readonly is_active: boolean;
  readonly preferred_exchange: "NSE";
  readonly default_statement_basis: StatementBasis;
  readonly ai_private_data_opt_in: boolean;
  readonly display_timezone: string;
  readonly created_at_ist: IstTimestamp;
  readonly updated_at_ist: IstTimestamp;
}

export interface TokenPair {
  readonly access_token: string;
  readonly refresh_token: string;
  readonly token_type: "bearer";
  readonly expires_in_seconds: number;
}

export interface AuthSession {
  readonly user: UserProfile;
  readonly tokens: TokenPair;
}

export interface RegisterInput {
  readonly email: string;
  readonly display_name: string;
  readonly password: string;
}

export interface LoginInput {
  readonly email: string;
  readonly password: string;
}

export interface ProfileUpdateInput {
  readonly display_name?: string;
  readonly preferred_exchange?: "NSE";
  readonly default_statement_basis?: StatementBasis;
  readonly ai_private_data_opt_in?: boolean;
}

export function hasRole(profile: Pick<UserProfile, "roles" | "is_active">, role: UserRole): boolean {
  return profile.is_active && profile.roles.includes(role);
}
