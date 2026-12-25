import { Settings } from "lucide-react";
import { NavLink, Link } from "react-router-dom";
import "./Navbar.css";

function Navbar() {
  return (
    <header className="navbar">
      <Link to="/" className="navbar-brand">
        <div className="navbar-logo">
          <div className="loader"></div>
        </div>
        <span>RAGLab</span>
      </Link>

      <nav className="navbar-nav">
        <NavLink
          to="/chat"
          className={({ isActive }) =>
            `navbar-link ${isActive ? "active" : ""}`
          }
        >
          Chat
        </NavLink>

        <NavLink
          to="/documents"
          className={({ isActive }) =>
            `navbar-link ${isActive ? "active" : ""}`
          }
        >
          Documents
        </NavLink>

        <NavLink
          to="/lab"
          className={({ isActive }) =>
            `navbar-link ${isActive ? "active" : ""}`
          }
        >
          Lab
        </NavLink>
      </nav>

      <NavLink to="/settings" className="navbar-settings">
        <Settings size={22} />
      </NavLink>
    </header>
  );
}

export default Navbar;