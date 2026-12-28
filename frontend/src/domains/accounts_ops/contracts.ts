import type { ApiSchema } from "../../shared/api/types";

export type UserRole = ApiSchema<"UserRole">;
export type UserProfile = ApiSchema<"UserProfileResponse">;
export type TokenPair = ApiSchema<"TokenPairResponse">;
export type AuthSession = ApiSchema<"AuthSessionResponse">;
export type RegisterInput = ApiSchema<"RegisterRequest">;
export type LoginInput = ApiSchema<"LoginRequest">;
export type ProfileUpdateInput = ApiSchema<"ProfileUpdateRequest">;

export function hasRole(profile: Pick<UserProfile, "roles" | "is_active">, role: UserRole): boolean {
  return profile.is_active && profile.roles.includes(role);
}
