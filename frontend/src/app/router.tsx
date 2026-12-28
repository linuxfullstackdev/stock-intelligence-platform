import {
  createRootRoute,
  createRoute,
  createRouter,
  type RouterHistory,
} from "@tanstack/react-router";
import { DOMAIN_MODULE_LIST } from "@/domains/registry";
import { AppShell } from "./AppShell";
import { HomePage } from "./HomePage";
import { ModulePlaceholder } from "./ModulePlaceholder";
import { NotFoundPage } from "./NotFoundPage";

const rootRoute = createRootRoute({
  component: AppShell,
  notFoundComponent: NotFoundPage,
});

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  component: HomePage,
});

const moduleRoutes = DOMAIN_MODULE_LIST.map((mod) =>
  createRoute({
    getParentRoute: () => rootRoute,
    path: mod.routePath,
    component: () => <ModulePlaceholder module={mod} />,
  }),
);

const routeTree = rootRoute.addChildren([indexRoute, ...moduleRoutes]);

export function createAppRouter(history?: RouterHistory) {
  return createRouter({
    routeTree,
    history,
  });
}

declare module "@tanstack/react-router" {
  interface Register {
    router: ReturnType<typeof createAppRouter>;
  }
}
