"use client";

import { useParams } from "next/navigation";

import { GenieWorkspace } from "@/components/genie/chat-interface/genie-workspace";

export default function GenieConversationPage() {
  const params = useParams<{ id: string }>();
  return <GenieWorkspace conversationId={params?.id} />;
}
