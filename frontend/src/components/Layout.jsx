import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { applyTheme, loadTheme } from "../theme";

const LINKS = [
  { to: "/", label: "Compare" },
  { to: "/assistant", label: "Assistant" },
  { to: "/notes/new", label: "New note", role: "analyst" },
  { to: "/approvals", label: "Approvals", role: "approver" },
  { to: "/notes", label: "Notes" },
  { to: "/data-quality", label: "Data quality" },
  { to: "/definitions", label: "Definitions" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useState(loadTheme);

  function switchTheme() {
    const next = theme === "dark" ? "light" : "dark";
    applyTheme(next);
    setTheme(next);
  }
  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">FilingIQ</span>
        <button
          type="button"
          className="menu-button"
          aria-expanded={open}
          aria-controls="main-nav"
          onClick={() => setOpen(!open)}
        >
          {open ? "Close" : "Menu"}
        </button>
        <nav id="main-nav" className={open ? "nav open" : "nav"} aria-label="Main">
          {LINKS.filter((l) => !l.role || l.role === user.role).map((l) => (
            <NavLink key={l.to} to={l.to} end={l.to !== "/approvals"} onClick={() => setOpen(false)}>
              {l.label}
            </NavLink>
          ))}
          <div className="account">
            <span className="who">
              {user.username}
              {user.role !== user.username && <span className="muted small">{user.role}</span>}
            </span>
            <button type="button" className="link-button" onClick={switchTheme}>
              {theme === "dark" ? "Light mode" : "Dark mode"}
            </button>
            <button type="button" className="link-button" onClick={logout}>
              Sign out
            </button>
          </div>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  );
}
