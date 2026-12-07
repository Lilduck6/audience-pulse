/** Mount the whole application at an address, as a browser would open it. */
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter, useLocation } from "react-router";

import { App } from "../app/App";
import { createQueryClient } from "../app/queryClient";
import { createI18n } from "../i18n";

/** Shows the current address, so that tests can read it. */
function Address() {
  const { pathname, search } = useLocation();
  return <output data-testid="address">{pathname + search}</output>;
}

/** Render the application in English and return helpers to drive it. */
export function renderApp(url: string) {
  const user = userEvent.setup();
  render(
    <I18nextProvider i18n={createI18n("en")}>
      <QueryClientProvider client={createQueryClient()}>
        <MemoryRouter initialEntries={[url]}>
          <App />
          <Address />
        </MemoryRouter>
      </QueryClientProvider>
    </I18nextProvider>,
  );
  return {
    user,
    address: () => screen.getByTestId("address").textContent,
    signIn: async (email: string, password: string) => {
      await user.clear(await screen.findByLabelText("E-mail"));
      await user.type(screen.getByLabelText("E-mail"), email);
      await user.clear(screen.getByLabelText("Password"));
      await user.type(screen.getByLabelText("Password"), password);
      await user.click(screen.getByRole("button", { name: "Sign in" }));
    },
  };
}
