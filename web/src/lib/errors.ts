export interface FormattedError {
  title: string;
  message: string;
  hint?: string;
  code?: string;
  details?: string;
}

const AGENT_PATTERNS: Array<{ pattern: RegExp; label: string }> = [
  { pattern: /Requirements\s*Analyst(?:Agent)?/i, label: "Requirements Analyst" },
  { pattern: /System\s*Architect(?:Agent)?/i, label: "System Architect" },
  {
    pattern: /Database\s*(?:&|and)?\s*Infra(?:structure)?\s*Architect(?:Agent)?/i,
    label: "Database & Infrastructure Architect",
  },
  { pattern: /Architecture\s*Reviewer(?:Agent)?/i, label: "Architecture Reviewer" },
];

function extractAgentLabel(raw: string): string | undefined {
  for (const item of AGENT_PATTERNS) {
    if (item.pattern.test(raw)) return item.label;
  }
  return undefined;
}

function extractEmbeddedMessage(raw: string): string | undefined {
  const quoted = raw.match(/['"]message['"]\s*:\s*['"]([^'"]+)['"]/i);
  if (quoted?.[1]) return quoted[1].trim();
  return undefined;
}

function stripRedundantPrefixes(text: string): string {
  return text
    .replace(/^(?:Execution failed:\s*)+/i, "")
    .replace(
      /^(?:[A-Za-z0-9_ &]+(?:could not complete|failed(?:\s+after\s+\d+\s+attempts?)?):\s*)+/gi,
      ""
    )
    .trim();
}

export function formatApiValidationDetail(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const items = detail
      .map((entry) => {
        if (!entry || typeof entry !== "object") return String(entry);
        const rec = entry as { loc?: unknown[]; msg?: string };
        const field = Array.isArray(rec.loc)
          ? rec.loc
              .filter((part) => part !== "body")
              .map(String)
              .join(".")
          : "";
        const msg = rec.msg ? rec.msg.replace(/^Value error,\s*/i, "") : "Invalid input";
        return field ? `${field}: ${msg}` : msg;
      })
      .filter(Boolean);
    if (items.length > 0) return items.join(" ");
  }
  try {
    return JSON.stringify(detail);
  } catch {
    return "Request could not be processed.";
  }
}

export function parseErrorInfo(
  input: unknown,
  fallbackTitle = "Execution failed"
): FormattedError {
  const raw =
    input instanceof Error
      ? input.message
      : typeof input === "string"
        ? input
        : String(input ?? "An unexpected error occurred.");

  const trimmed = raw.trim();
  const upper = trimmed.toUpperCase();
  const agent = extractAgentLabel(trimmed);
  const titlePrefix = agent ? `${agent} failed` : fallbackTitle;

  if (
    upper.includes("FAILED TO FETCH") ||
    upper.includes("LOAD FAILED") ||
    upper.includes("NETWORKERROR") ||
    upper.includes("ECONNREFUSED")
  ) {
    return {
      title: "Unable to connect to ArchWise backend",
      code: "CONNECTION",
      message: "The frontend could not reach the FastAPI server on port 8000.",
      hint: "Verify that the ArchWise backend server is running and healthy, then retry.",
      details: trimmed,
    };
  }

  if (upper.includes("GOOGLE_API_KEY") || upper.includes("MISSINGAPIKEY")) {
    return {
      title: "Gemini API key not configured",
      code: "CONFIG",
      message: "GOOGLE_API_KEY is missing or unset in the backend environment.",
      hint: "Add a valid GOOGLE_API_KEY to .env and restart the FastAPI backend.",
      details: trimmed,
    };
  }

  if (upper.includes("503") || upper.includes("UNAVAILABLE") || upper.includes("OVERLOADED")) {
    const providerMsg = extractEmbeddedMessage(trimmed);
    return {
      title: agent ? `${agent} — AI service temporarily busy` : "AI service temporarily busy",
      code: "HTTP 503",
      message:
        providerMsg ||
        "Google Gemini models are currently experiencing high demand across primary and fallback capacity.",
      hint: "Spikes in Gemini demand are usually brief. Retry the specification in a few seconds.",
      details: trimmed !== providerMsg ? trimmed : undefined,
    };
  }

  if (upper.includes("429") || upper.includes("RESOURCE_EXHAUSTED") || upper.includes("QUOTA") || upper.includes("RATE LIMIT")) {
    return {
      title: agent ? `${agent} — Rate limit reached` : "Gemini API rate limit reached",
      code: "HTTP 429",
      message: "Requests to the Gemini API exceeded your current quota or per-minute limit.",
      hint: "Wait a moment before starting another architecture run, or check your Gemini API quota.",
      details: trimmed,
    };
  }

  if (
    upper.includes("INVALID EMAIL OR PASSWORD") ||
    upper.includes("AUTHENTICATION REQUIRED") ||
    upper.includes("AUTHENTICATION TOKEN") ||
    upper.includes("SESSION IS NO LONGER VALID")
  ) {
    return {
      title: "Authentication failed",
      code: "HTTP 401",
      message: trimmed,
      hint: "Check your email and password or sign in again.",
    };
  }

  if (
    upper.includes("ALREADY EXISTS") &&
    upper.includes("ACCOUNT")
  ) {
    return {
      title: "Account already exists",
      code: "HTTP 409",
      message: trimmed,
      hint: "Switch to Sign in to access this workspace.",
    };
  }

  if (
    upper.includes("401") ||
    upper.includes("403") ||
    upper.includes("API_KEY_INVALID") ||
    upper.includes("PERMISSION_DENIED") ||
    upper.includes("UNAUTHENTICATED")
  ) {
    return {
      title: "Gemini authentication failed",
      code: "AUTH",
      message: "The configured GOOGLE_API_KEY was rejected or lacks permission for this model.",
      hint: "Confirm your key in .env is active and enabled for the Gemini API.",
      details: trimmed,
    };
  }

  if (upper.includes("404") || upper.includes("NOT_FOUND")) {
    return {
      title: agent ? `${agent} — Resource unavailable` : "Requested resource not found",
      code: "HTTP 404",
      message: stripRedundantPrefixes(trimmed) || "The requested record or Gemini model was not found.",
      hint: "Refresh the list or verify GEMINI_MODEL in .env.",
      details: trimmed,
    };
  }

  if (upper.includes("TIMEOUT") || upper.includes("TIMED OUT") || upper.includes("DEADLINE_EXCEEDED")) {
    return {
      title: agent ? `${agent} timed out` : "Request timed out",
      code: "TIMEOUT",
      message: "The operation took too long waiting for an upstream response.",
      hint: "Retry the workflow; transient latency spikes usually clear on the next attempt.",
      details: trimmed,
    };
  }

  if (
    upper.includes("NEON") ||
    upper.includes("POSTGRES") ||
    upper.includes("PSYCOPG") ||
    upper.includes("DATABASE_URL")
  ) {
    return {
      title: "Database connection issue",
      code: "DATABASE",
      message: "ArchWise could not complete the Neon PostgreSQL database operation.",
      hint: "Verify DATABASE_URL in .env and confirm Neon connectivity.",
      details: trimmed,
    };
  }

  if (
    upper.includes("INCOMPLETE STRUCTURED RESPONSE") ||
    upper.includes("VALIDATION") ||
    upper.includes("INVALID JSON") ||
    upper.includes("EMPTY (NONE)")
  ) {
    return {
      title: titlePrefix,
      code: "SCHEMA",
      message: "The model returned an incomplete structured output after automatic retries.",
      hint: "Retry the specification or refine ambiguous fields before generating again.",
      details: trimmed,
    };
  }

  const cleanMsg = stripRedundantPrefixes(extractEmbeddedMessage(trimmed) ?? trimmed);
  return {
    title: titlePrefix,
    message: cleanMsg || "An unexpected error interrupted processing.",
    hint: "Try running the request again or inspect the technical details below.",
    details: cleanMsg !== trimmed ? trimmed : undefined,
  };
}
