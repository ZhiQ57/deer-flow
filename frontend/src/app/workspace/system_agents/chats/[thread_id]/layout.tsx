import { ChatProviders } from "@/components/workspace/chats/chat-providers";

// No `generateStaticParams`: the static read-only demo ships ordinary chats
// only, and a business conversation needs the Gateway to resolve its binding.
export default function SystemAgentChatLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <ChatProviders>{children}</ChatProviders>;
}
