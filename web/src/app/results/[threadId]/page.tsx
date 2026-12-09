import React from "react";
import { ResultsView } from "@/components/ResultsView";

export default async function ResultThreadPage({
  params,
}: {
  params: Promise<{ threadId: string }>;
}) {
  const { threadId } = await params;
  return <ResultsView threadId={threadId} />;
}
