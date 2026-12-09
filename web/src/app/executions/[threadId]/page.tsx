import React from "react";
import { ExecutionView } from "@/components/ExecutionView";

export default async function ExecutionThreadPage({
  params,
}: {
  params: Promise<{ threadId: string }>;
}) {
  const { threadId } = await params;
  return <ExecutionView threadId={threadId} />;
}
