import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./auth";
import NoteBody from "./components/NoteBody";
import { formatRatio, formatUsd } from "./format";

const reply = (body, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

function start(routes, path = "/") {
  vi.stubGlobal("fetch", (url) => {
    const { pathname } = new URL(url);
    return pathname in routes ? routes[pathname]() : reply({ detail: `no mock for ${pathname}` }, 404);
  });
  render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  sessionStorage.clear();
});

test("numbers are formatted", () => {
  expect(formatRatio("net_margin", 0.269)).toBe("26.9%");
  expect(formatRatio("debt_to_equity", 3.8724)).toBe("3.87x");
  expect(formatRatio("revenue_growth", null)).toBe("n/a");
  expect(formatUsd(-1.5e9)).toBe("-$1.5B");
});

test("a wrong password shows the server message", async () => {
  start({ "/auth/login": () => reply({ detail: "Incorrect username or password" }, 401) });
  fireEvent.change(screen.getByLabelText("Username"), { target: { value: "analyst" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "bad" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Incorrect username or password");
});

test.each([
  ["analyst", "New note", "Approvals"],
  ["approver", "Approvals", "New note"],
])("the %s menu matches the role", async (role, shown, hidden) => {
  sessionStorage.setItem("filingiq_token", "t");
  start({
    "/auth/me": () => reply({ id: 1, username: role, role }),
    "/ratios/definitions": () => reply([]),
  }, "/definitions");
  expect(await screen.findByRole("link", { name: shown })).toBeTruthy();
  expect(screen.queryByRole("link", { name: hidden })).toBeNull();
});

test("a failed request shows an error and a retry button", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/peers/compare": () => reply({ request_id: "abc" }, 500),
  });
  expect((await screen.findByRole("alert")).textContent).toContain("abc");
  expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
});

test("HTML inside a note is not rendered", () => {
  const { container } = render(<NoteBody text={'Hello <img src="x" onerror="alert(1)">'} />);
  expect(container.querySelector("img")).toBeNull();
});
