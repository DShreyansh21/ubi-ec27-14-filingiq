import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./auth";
import NoteBody from "./components/NoteBody";
import { answer, markPassage, peerHeadline, rerank } from "./insights";
import { formatRatio, formatUsd } from "./format";

const reply = (body, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

function start(routes, path = "/") {
  vi.stubGlobal("fetch", (url) => {
    const { pathname } = new URL(url);
    return pathname in routes ? routes[pathname]() : reply({ message: `no mock for ${pathname}` }, 404);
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
  start({ "/auth/login": () => reply({ message: "Incorrect username or password" }, 401) });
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
    "/peers/compare": () => reply({ message: "Something went wrong", request_id: "abc" }, 500),
  });
  expect((await screen.findByRole("alert")).textContent).toContain("abc");
  expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
});

test("HTML inside a note is not rendered", () => {
  const { container } = render(<NoteBody text={'Hello <img src="x" onerror="alert(1)">'} />);
  expect(container.querySelector("img")).toBeNull();
});

const peer = (ticker, net_margin, ranks) => ({
  cik: ticker === "NVDA" ? 1 : 2, ticker, name: ticker, fy: 2026, net_margin, revenue_growth: 0.5, debt_to_equity: 0.4,
  net_margin_rank: ranks[0], growth_rank: ranks[1], leverage_rank: ranks[2],
});

test("the headline names the leader and any company with a loss", () => {
  const all = peerHeadline([peer("NVDA", 0.556, [1, 1, 1]), peer("INTC", -0.005, [2, 2, 2])]);
  expect(all.title).toBe("NVIDIA leads its peers on all three ratios");
  expect(all.text).toContain("55.6% net margin");
  expect(all.text).toContain("Intel reported a loss.");
  const split = peerHeadline([peer("NVDA", 0.5, [1, 1, 2]), peer("MSFT", 0.4, [2, 2, 1])]);
  expect(split.title).toBe("NVIDIA leads its peers on net margin and revenue growth");
});

test("only the sentence that supports the answer is highlighted", () => {
  const passage = "Our offices are in California. Components come from single or limited sources in Asia. We pay taxes.";
  const parts = markPassage(passage, "Apple says components come from single or limited sources [1].", 1);
  expect(parts.filter((p) => p.marked).map((p) => p.text)).toEqual([
    "Components come from single or limited sources in Asia.",
  ]);
});

test("selecting a ratio shows its formula and filing", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  const fact = (concept, value) => ({
    concept, value, fy: 2026, unit: "USD", source_tag: concept, accession_number: "0001-26-000001",
  });
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/peers/compare": () => reply([peer("NVDA", 0.5, [1, 1, 1])]),
    "/ratios": () => reply([{ cik: 1, fy: 2026, net_margin: 0.5, revenue_growth: 0.5, debt_to_equity: 0.4 }]),
    "/companies/1/facts": () => reply([fact("net_income", 5e9), fact("revenue", 10e9)]),
  }, "/?companies=all&view=overview");
  fireEvent.click(await screen.findByRole("button", { name: /Net margin 50.0%, show the evidence/ }));
  expect((await screen.findByText(/5.00B ÷/)).textContent).toBe("$5.00B ÷ $10.00B = 50.0%");
  expect(screen.getAllByText(/Open filing/)[0].href).toContain("/data/1/000126000001/");
});

test("the user picks companies and a question before any result is shown", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  const year = (cik) => ({ cik, fy: 2026, net_margin: 0.5, revenue_growth: 0.5, debt_to_equity: 0.4 });
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/peers/compare": () => reply([peer("NVDA", 0.556, [1, 1, 1]), peer("INTC", -0.005, [2, 2, 2])]),
    "/ratios": () => reply([year(1), year(2)]),
  });
  const question = await screen.findByRole("button", { name: /Who keeps the most profit/ });
  expect(question.disabled).toBe(true);
  expect(screen.queryByText("55.6%")).toBeNull();
  fireEvent.click(screen.getByLabelText("NVIDIA"));
  fireEvent.click(screen.getByLabelText("Intel"));
  fireEvent.click(question);
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "NVIDIA keeps the most profit: 55.6% of its revenue",
  );
  expect(screen.queryByText("All ratios")).toBeNull();
});

test("ranks are counted inside the chosen group", () => {
  const rows = rerank([peer("MSFT", 0.4, [2, 3, 4]), { ...peer("NVDA", 0.2, [5, 6, 7]), debt_to_equity: 0.1 }]);
  expect(rows.map((r) => r.net_margin_rank)).toEqual([1, 2]);
  expect(rows.map((r) => r.leverage_rank)).toEqual([2, 1]);
  expect(answer("debt_to_equity", rows).title).toBe("NVIDIA owes the least for its size: 0.10x its equity");
});

test("the conversation shows which tools the agent chose, and why", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  Element.prototype.scrollIntoView = () => {};
  const step = {
    step: 1, tool: "compute_rank", input: { metric: "net_margin" }, output: "[]", status: "ok", duration_ms: 5,
    chosen_by: "model", reason: "Profit matters here",
  };
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/companies": () => reply([{ cik: 1, ticker: "NVDA", name: "" }, { cik: 2, ticker: "INTC", name: "" }]),
    "/agent/peer-note": () => reply({ note: { id: 7, title: "Peer note: NVDA, INTC" }, trace: [step] }, 201),
  }, "/assistant");
  fireEvent.click(await screen.findByRole("button", { name: "Draft a peer note" }));
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Compare profit" } });
  const send = screen.getByRole("button", { name: "Draft" });
  expect(send.disabled).toBe(true);
  fireEvent.click(await screen.findByLabelText("NVDA"));
  fireEvent.click(screen.getByLabelText("INTC"));
  fireEvent.click(send);
  expect((await screen.findByRole("link", { name: /Read Peer note/ })).getAttribute("href")).toBe("/notes/7");
  expect(screen.getByText(/Profit matters here/)).toBeTruthy();
});

test("notes can be searched and filtered together", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  const asked = [];
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/notes": () => reply({ items: [], total: 0, limit: 10, offset: 0 }),
  }, "/notes");
  const mock = globalThis.fetch;
  vi.stubGlobal("fetch", (url, options) => {
    asked.push(new URL(url).search);
    return mock(url, options);
  });
  fireEvent.change(await screen.findByLabelText("Search"), { target: { value: "margin" } });
  fireEvent.change(screen.getByLabelText("Status"), { target: { value: "draft" } });
  await vi.waitFor(() => expect(asked.at(-1)).toContain("q=margin&status=draft"));
  expect(await screen.findByText("No note matches these filters")).toBeTruthy();
});

test.each([
  ["another approver must publish it", 2, false],
  ["written by a colleague", 1, true],
])("publish button: %s", async (_, author, visible) => {
  sessionStorage.setItem("filingiq_token", "t");
  const note = { id: 5, title: "Peers", body: "Text", status: "pending_approval", created_by: author };
  start({
    "/auth/me": () => reply({ id: 2, username: "approver", role: "approver" }),
    "/notes/5": () => reply(note),
    "/notes/5/audit": () => reply([]),
    "/agent/runs/5": () => reply({ message: "none" }, 404),
  }, "/notes/5");
  expect(await screen.findByRole("button", { name: "Reject" })).toBeTruthy();
  expect(Boolean(screen.queryByRole("button", { name: "Publish" }))).toBe(visible);
});

test("an analyst cannot submit a draft of somebody else", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/notes/5": () => reply({ id: 5, title: "Peers", body: "Text", status: "draft", created_by: 2 }),
    "/notes/5/audit": () => reply([]),
    "/agent/runs/5": () => reply({ message: "none" }, 404),
  }, "/notes/5");
  expect(await screen.findByRole("heading", { name: "Peers" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Submit for approval" })).toBeNull();
});

test("failed agent runs are listed with their steps", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  const step = { step: 1, tool: "get_ratios", input: {}, output: "RuntimeError", status: "error", duration_ms: 5 };
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/data-quality": () => reply([]),
    "/concepts/mapping": () => reply([]),
    "/agent/failed-runs": () => reply([{ run_id: 7, trace: [step], created_at: "2026-12-28T10:00:00Z" }]),
  }, "/data-quality");
  expect(await screen.findByText(/^Run 7/)).toBeTruthy();
  expect(screen.getByText("Failed")).toBeTruthy();
});

test("an answer shows the quoted line next to the summary", async () => {
  sessionStorage.setItem("filingiq_token", "t");
  const citation = { source_id: 1, ticker: "AMZN", fiscal_year: 2025, section: "7", score: 0.7, url: "https://sec.gov", passage: "AWS sales increased 20%." };
  start({
    "/auth/me": () => reply({ id: 1, username: "analyst", role: "analyst" }),
    "/companies": () => reply([]),
    "/chat": () => reply({
      answer: "Customers used more [1].", grounded: true, mode: "llm", citations: [citation],
      quotes: [{ source_id: 1, text: "AWS sales increased 20%." }],
    }),
  }, "/assistant");
  fireEvent.change(await screen.findByLabelText("Your question"), { target: { value: "Why did AWS grow?" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("From the filing")).toBeTruthy();
  expect(screen.getByText("Summary by the AI model")).toBeTruthy();
  expect(screen.getAllByRole("button", { name: "Show source 1" })).toHaveLength(2);
});
