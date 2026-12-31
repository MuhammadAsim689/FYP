import { useState } from "react";
import { Link } from "react-router-dom";

import { authApi } from "../services/api";

import AuthLayout from "../components/auth/AuthLayout";
import AuthField from "../components/auth/AuthField";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");

    if (!email) {
      setError("Please enter your email.");
      return;
    }

    setLoading(true);
    try {
      const res = await authApi.forgotPassword(email);
      setMessage(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthLayout message="Enter the email linked to your account and we'll send you a link to reset your password.">
      <div className="auth-card">
        <div className="auth-card-head">
          <h2>Forgot password?</h2>
          <p>We'll email you a reset link</p>
        </div>

        {error && (
          <div className="auth-alert error" role="alert">
            {error}
          </div>
        )}

        {message && (
          <div className="auth-alert success" role="status">
            {message}
          </div>
        )}

        <form className="auth-form" onSubmit={handleSubmit}>
          <AuthField
            label="Email"
            icon="mail"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="username"
          />

          <button type="submit" className="auth-submit" disabled={loading}>
            {loading ? "Sending..." : "Send reset link"}
          </button>
        </form>

        <p className="auth-foot">
          <Link to="/">&larr; Back to sign in</Link>
        </p>
      </div>
    </AuthLayout>
  );
}
