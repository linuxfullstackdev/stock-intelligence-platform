import type { components } from "./schema";

export type ApiSchema<K extends keyof components["schemas"]> = components["schemas"][K];
