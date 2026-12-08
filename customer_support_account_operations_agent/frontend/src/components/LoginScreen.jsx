import React, { useState } from "react";

function getTierPillClass(tier) {
  const normalized = (tier || "").toLowerCase();
  if (normalized === "enterprise") return "pill pill-indigo";
  if (normalized === "pro") return "pill pill-blue";
  return "pill pill-slate";
}

export default function LoginScreen({
  accounts,
  accountsLoading,
  authLoading,
  error,
  onLogin,
}) {
  const [identifier, setIdentifier] = useState("");

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = identifier.trim();
    if (!trimmed || authLoading) return;
    onLogin(trimmed);
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-header">
          <div className="brand-row">
            <div className="brand-mark">SO</div>
            <h1 className="login-title">SupportOps Security Console</h1>
          </div>
          <p className="login-subtitle">
            Sign in with your account ID or email to inspect PII masking, injection defense,
            semantic caching, and tiered model routing.
          </p>
        </div>

        {error && <div className="error-banner">{error}</div>}

        <form className="login-form" onSubmit={handleSubmit}>
          <input
            type="text"
            className="login-input"
            placeholder="Enter account_id (e.g. acc_pro_202) or email..."
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            disabled={authLoading}
            autoFocus
          />
          <button
            type="submit"
            className="btn-primary"
            disabled={authLoading || !identifier.trim()}
          >
            {authLoading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="demo-accounts-label">
          {accountsLoading ? "Loading demo accounts..." : "1-Click Demo Accounts"}
        </div>

        <div className="account-cards-grid">
          {accounts.map((acc) => (
            <button
              key={acc.account_id}
              type="button"
              className="account-card"
              disabled={authLoading}
              onClick={() => onLogin(acc.account_id)}
            >
              <div className="account-card-top">
                <span className="account-name">{acc.name}</span>
                <span className={getTierPillClass(acc.tier)}>{acc.tier}</span>
              </div>
              <div className="account-meta">{acc.account_id}</div>
              <div className="account-meta">{acc.email}</div>
              <div className="account-stats">
                <span>${Number(acc.balance_usd).toFixed(2)}</span>
                <span>{acc.masked_api_key}</span>
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
