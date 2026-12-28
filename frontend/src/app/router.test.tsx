// @vitest-environment jsdom
import { createMemoryHistory, RouterProvider } from "@tanstack/react-router";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { DOMAIN_MODULE_LIST } from "@/domains/registry";
import { createAppRouter } from "./router";

beforeAll(() => {
  window.scrollTo = vi.fn(); // jsdom has no scrolling.
});
afterEach(cleanup);

function open(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<RouterProvider router={router} />);
  return router;
}

describe("App shell and routes (E6 / SIP-64)", () => {
  it("shows the home page with a card for each primary module", async () => {
    open("/");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Stock Intelligence Platform" }),
    ).toBeTruthy();
    const main = within(screen.getByRole("main"));
    for (const mod of DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "primary")) {
      const targets = main.getAllByRole("link").map((link) => link.getAttribute("href"));
      expect(targets).toContain(mod.routePath);
    }
  });

  it.each(DOMAIN_MODULE_LIST.map((mod) => [mod.routePath, mod] as const))(
    "opens %s directly and marks it as the current page",
    async (path, mod) => {
      open(path);
      expect(
        await screen.findByRole("heading", { level: 1, name: mod.displayName }),
      ).toBeTruthy();
      expect(screen.getByRole("main").textContent).toContain(`planned for phase ${mod.phase}`);
      const current = screen
        .getAllByRole("link")
        .filter((link) => link.getAttribute("aria-current") === "page");
      expect(current.map((link) => link.getAttribute("href"))).toEqual([path]);
    },
  );

  it("shows a not-found page with a way back, inside the shell", async () => {
    open("/no-such-page");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Page not found" }),
    ).toBeTruthy();
    const home = within(screen.getByRole("main")).getByRole("link");
    expect(home.getAttribute("href")).toBe("/");
    expect(screen.getByRole("navigation", { name: "Primary modules" })).toBeTruthy();
  });

  it("groups every module into its navigation area", async () => {
    open("/");
    for (const [name, group] of [
      ["Primary modules", "primary"],
      ["Supporting capabilities", "supporting"],
    ] as const) {
      const nav = within(await screen.findByRole("navigation", { name }));
      expect(nav.getAllByRole("link").map((link) => link.getAttribute("href"))).toEqual(
        DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === group).map((m) => m.routePath),
      );
    }
  });

  it("works with the keyboard alone", async () => {
    const user = userEvent.setup();
    const router = open("/");
    await screen.findByRole("main");
    await user.tab();
    expect(document.activeElement?.textContent).toBe("Skip to content");
    expect(document.activeElement?.getAttribute("href")).toBe("#content");
    expect(screen.getByRole("main").id).toBe("content");
    await user.tab(); // The platform name.
    expect(document.activeElement?.getAttribute("href")).toBe("/");
    await user.tab(); // The first module.
    const first = DOMAIN_MODULE_LIST[0];
    expect(document.activeElement?.getAttribute("href")).toBe(first?.routePath);
    await user.keyboard("{Enter}");
    await screen.findByRole("heading", { level: 1, name: first?.displayName });
    expect(router.state.location.pathname).toBe(first?.routePath);
  });
});
