"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Button } from "@/components/ui/Button";
import { ErrorAlert } from "@/components/ui/ErrorAlert";

type AuthMode = "login" | "register";

export function LoginScreen() {
  const router = useRouter();
  const { login, register } = useAuth();

  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const switchMode = (next: AuthMode) => {
    setMode(next);
    setError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!email.trim()) {
      setError("Enter your email address.");
      return;
    }
    if (mode === "register" && fullName.trim().length < 2) {
      setError("Enter your full name.");
      return;
    }
    if (password.length < (mode === "register" ? 6 : 1)) {
      setError(
        mode === "register"
          ? "Password must be at least 6 characters."
          : "Enter your password."
      );
      return;
    }

    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), fullName.trim(), password);
      }
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#FAFAFA] px-4 py-10">
      <div className="w-full max-w-md rounded-lg border border-zinc-200 bg-white p-7">
        <div className="mb-6">
          <div className="type-title text-zinc-950">ArchWise</div>
          <p className="type-body mt-1 text-zinc-500">
            {mode === "login"
              ? "Sign in to access your architecture workspace."
              : "Create an account to design and store software architectures."}
          </p>
        </div>

        <div className="mb-6 flex border-b border-zinc-200">
          <button
            type="button"
            onClick={() => switchMode("login")}
            className={`type-body border-b-2 pb-2.5 pr-4 font-medium transition-colors ${
              mode === "login"
                ? "border-[#2563EB] text-[#2563EB]"
                : "border-transparent text-zinc-500 hover:text-zinc-950"
            }`}
          >
            Sign in
          </button>
          <button
            type="button"
            onClick={() => switchMode("register")}
            className={`type-body border-b-2 px-4 pb-2.5 font-medium transition-colors ${
              mode === "register"
                ? "border-[#2563EB] text-[#2563EB]"
                : "border-transparent text-zinc-500 hover:text-zinc-950"
            }`}
          >
            Create account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <ErrorAlert
              error={error}
              title={mode === "login" ? "Sign in failed" : "Registration failed"}
            />
          )}

          {mode === "register" && (
            <div>
              <label
                htmlFor="fullName"
                className="type-body mb-1.5 block font-medium text-zinc-800"
              >
                Full name
              </label>
              <input
                id="fullName"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="type-body h-10 w-full rounded-md border border-zinc-200 bg-white px-3.5 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none"
              />
            </div>
          )}

          <div>
            <label
              htmlFor="email"
              className="type-body mb-1.5 block font-medium text-zinc-800"
            >
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@company.com"
              className="type-body h-10 w-full rounded-md border border-zinc-200 bg-white px-3.5 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="type-body mb-1.5 block font-medium text-zinc-800"
            >
              Password
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="type-body h-10 w-full rounded-md border border-zinc-200 bg-white pl-3.5 pr-10 text-zinc-950 placeholder:text-zinc-400 focus:border-[#2563EB] focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-zinc-400 hover:text-zinc-700"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <Button
            type="submit"
            variant="primary"
            disabled={submitting}
            className="mt-2 h-10 w-full"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                {mode === "login" ? "Signing in..." : "Creating account..."}
              </>
            ) : (
              <>
                {mode === "login" ? "Sign in" : "Create account"}
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </Button>
        </form>
      </div>
    </div>
  );
}
