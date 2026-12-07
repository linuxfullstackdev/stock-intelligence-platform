import { DOMAIN_MODULE_LIST } from "./domains/registry";

export function App() {
  const primaryModules = DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "primary");
  const supportingModules = DOMAIN_MODULE_LIST.filter((m) => m.navigationGroup === "supporting");

  return (
    <main>
      <header>
        <h1>Stock Intelligence Platform</h1>
        <p>Modular architecture skeleton (SIP-17 / B1). Research and decision-support only.</p>
      </header>

      <nav aria-label="Primary modules">
        <h2>Primary Modules</h2>
        <ul>
          {primaryModules.map((mod) => (
            <li key={mod.key}>
              {mod.displayName} ({mod.routePath}) — Phase {mod.phase}
            </li>
          ))}
        </ul>
      </nav>

      <section aria-label="Supporting capabilities">
        <h2>Supporting Capabilities</h2>
        <ul>
          {supportingModules.map((mod) => (
            <li key={mod.key}>
              {mod.displayName} ({mod.routePath}) — Phase {mod.phase}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}

export default App;
