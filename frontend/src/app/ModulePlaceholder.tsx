import type { DomainModuleDescriptor } from "@/shared/types";

export interface ModulePlaceholderProps {
  module: DomainModuleDescriptor;
}

export function ModulePlaceholder({ module }: ModulePlaceholderProps) {
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-bold tracking-tight">{module.displayName}</h1>
      <p className="text-sm text-muted-foreground">
        This module is not built yet. It is planned for phase {module.phase}.
      </p>
    </div>
  );
}
