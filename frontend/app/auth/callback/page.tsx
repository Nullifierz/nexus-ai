"use client";

import { useEffect } from "react";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

function CallbackHandler() {
  const searchParams = useSearchParams();

  useEffect(() => {
    const token = searchParams.get("token");
    if (token) {
      localStorage.setItem("nexus_token", token);
      window.location.href = "/chat";
    }
  }, [searchParams]);

  return (
    <div className="auth-container">
      <div className="auth-content animate-fade-in">
        <div className="loading-dots-wrapper">
          <div className="loading-dot thinking-dot" />
          <div className="loading-dot thinking-dot" />
          <div className="loading-dot thinking-dot" />
        </div>
        <p className="loading-text">Signing you in...</p>
      </div>
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense>
      <CallbackHandler />
    </Suspense>
  );
}
