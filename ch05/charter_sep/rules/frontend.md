---
always: true
---
# Front-end conventions (ledger-web)
- React 18, TypeScript strict mode. Function components and hooks only; no class components.
- Use @kestrel/ui components for tables, forms, buttons and dialogs. Do not add new CSS files or inline styles.
- Data fetching goes through the hooks in src/api/; do not call fetch() directly from components.
- Amounts are rendered with <Money value currency />, which handles locale and currency code.
- Dates are rendered with <LocalDate />. Never format dates by hand.
- Every new screen needs a Playwright smoke test under e2e/.
- Feature flags come from useFlag(); never read localStorage for flags.
- Accessibility: every interactive element needs a label; run `npm run a11y` before pushing.
