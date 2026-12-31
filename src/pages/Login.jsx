import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";

import { authApi } from "../services/api";
import { setLoggedInUser, getDashboardPath } from "../utils/auth";
import useServerStatus from "../utils/useServerStatus";

import AuthLayout from "../components/auth/AuthLayout";
import AuthField from "../components/auth/AuthField";

export default function Login() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const server = useServerStatus();

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");

    if (!email || !password) {
      setError("Please enter both email and password.");
      return;
    }

    setLoading(true);
    try {
      const { token, user } = await authApi.login(email, password);
      setLoggedInUser(token, user);
      navigate(getDashboardPath(user.role));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout>
      <div className="auth-card">
        <div className="auth-card-head">
          <h2>Welcome back</h2>
          <p>Sign in to continue to your portal</p>
        </div>

        {server === "down" && (
          <div className="auth-alert warning" role="status">
            The server is starting or not running yet. Checking again automatically&hellip;
          </div>
        )}

        {error && server !== "down" && (
          <div className="auth-alert error" role="alert">
            {error}
          </div>
        )}

        <form className="auth-form" onSubmit={handleLogin}>
          <AuthField
            label="Email"
            icon="mail"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
          />

          <AuthField
            label="Password"
            icon="lock"
            type="password"
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
          />

          <div className="auth-row">
            <Link to="/forgot-password">Forgot password?</Link>
          </div>

          <button type="submit" className="auth-submit" disabled={loading || server === "down"}>
            {loading ? "Signing in..." : server === "down" ? "Waiting for the server..." : "Sign in"}
          </button>
        </form>

        <p className="auth-foot">Administrators, teachers and students all sign in here.</p>
      </div>
    </AuthLayout>
  );
}
