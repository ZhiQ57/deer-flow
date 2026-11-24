import ChatPage from "@/components/workspace/chats/chat-page";

/**
 * A business-agent conversation. The segment is fixed and says only that the
 * thread belongs to a system agent: the per-user access alias stays server-side
 * and the page resolves it from the thread's metadata.
 */
export default function WorkspaceSystemAgentChatPage() {
  return <ChatPage />;
}
