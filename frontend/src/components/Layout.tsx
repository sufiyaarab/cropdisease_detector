import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { NotificationBell } from "./NotificationBell";

export function Layout() {
  const { session, isGuest, signOut } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const onLogin = location.pathname === "/login";
  const here = location.pathname + location.search;

  return (
    <div className="app">
      <header className="topbar">
        <NavLink to="/" className="brand">Crop Disease Monitor</NavLink>
        {session && !isGuest && (
          <div className="topbar-actions">
            <NotificationBell />
            <button className="link-btn" onClick={() => { signOut(); navigate("/"); }} title={session.email}>Sign out</button>
          </div>
        )}
        {/* Guests can log in or sign up from any page, and come back to where they were. */}
        {(!session || isGuest) && !onLogin && (
          <Link className="topbar-cta" to="/login" state={{ from: here }}>Log in / Sign up</Link>
        )}
      </header>
      <main className="content">
        <Outlet />
      </main>
      {session && !onLogin && (
        <nav className="tabbar" aria-label="Main">
          <NavLink to="/" end>Home</NavLink>
          <NavLink to="/scan">Scan</NavLink>
          <NavLink to="/plants">
            My plants{isGuest && <span className="tab-lock" aria-label="(needs an account)"> 🔒</span>}
          </NavLink>
          <NavLink to="/outbreaks">Outbreaks</NavLink>
        </nav>
      )}
    </div>
  );
}
