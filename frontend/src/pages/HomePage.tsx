import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

// The three flows from the user-flow diagram, one large button each.
export function HomePage() {
  const { isGuest, session } = useAuth();
  const location = useLocation();

  const flows = [
    { to: "/scan", title: "Scan a plant", text: "Take or upload a photo of a leaf to check for disease or pests.", primary: true },
    {
      to: "/plants",
      title: isGuest ? "My plants 🔒" : "My plants",
      text: isGuest
        ? "Needs a free account. Save plants and track them over time."
        : "See your saved plants, their photo history and care plans.",
    },
    { to: "/outbreaks", title: "Local outbreaks", text: "See plant diseases reported near you, on a map and as a list." },
    ...(session?.role === "admin"
      ? [{ to: "/admin", title: "Admin", text: "Review plant requests, area alerts and the treatment table." }]
      : []),
  ];

  return (
    <>
      <h1>What would you like to do?</h1>
      {isGuest && (
        <section className="card guest-banner">
          <p>
            <strong>You're using the app as a guest.</strong> You can scan plants and check local outbreaks
            without an account. To save plants, create a free account.
          </p>
          <Link className="link-btn" to="/login" state={{ from: location.pathname, mode: "signup" }}>
            Create a free account
          </Link>
        </section>
      )}
      <div className="stack">
        {flows.map((flow) => (
          <Link key={flow.to} to={flow.to} className={flow.primary ? "card tile tile-primary" : "card tile"}>
            <strong>{flow.title}</strong>
            <span>{flow.text}</span>
          </Link>
        ))}
      </div>
    </>
  );
}
