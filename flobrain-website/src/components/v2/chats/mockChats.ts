import type { AssistantContent, ChatModelOption, QuickPrompt, TeamRoom } from "./chatTypes";

/**
 * Static content for the V2 chat flow: suggestion cards, quick prompts and the
 * team room, which has no AI chat API yet. Saved chats come from the backend.
 */

/**
 * Only "Auto" until the backend exposes the models from the user's API keys
 * (Features & Requirements V2, features 3 and 19). The send API takes no model yet.
 */
export const mockModelOptions: ChatModelOption[] = [{ value: "auto", label: "Auto" }];

export const newChatSuggestions = [
  {
    id: "summarize",
    icon: "file" as const,
    title: "Summarize a document",
    description: "Find the key points, without the information overload.",
    prompt: "Summarize a document for me and pull out the key points.",
  },
  {
    id: "explore",
    icon: "idea" as const,
    title: "Explore an idea",
    description: "Turn a rough thought into a clear starting point.",
    prompt: "Help me explore an idea and turn it into a clear starting point.",
  },
  {
    id: "plan",
    icon: "plan" as const,
    title: "Make a plan",
    description: "Break a big goal into small, practical steps.",
    prompt: "Help me break a big goal into small, practical steps.",
  },
];

export const quickPromptFilters = [
  { value: "all", label: "All prompts" },
  { value: "writing", label: "Writing" },
  { value: "ideas", label: "Ideas" },
  { value: "planning", label: "Planning" },
] as const;

export const mockQuickPrompts: QuickPrompt[] = [
  {
    id: "summarize-document",
    category: "summarize",
    title: "Summarize a document",
    description: "Turn a long document into a short, clear summary with the key takeaways.",
    prompt: "Summarize this document into a short, clear summary with the key takeaways.",
  },
  {
    id: "explore-design-idea",
    category: "ideas",
    title: "Explore a design idea",
    description: "Brainstorm practical directions for your next creative project.",
    prompt: "Brainstorm practical directions for my next creative project.",
  },
  {
    id: "write-case-study",
    category: "writing",
    title: "Write a case study",
    description: "Shape your work into a simple story: the challenge, process, and outcome.",
    prompt: "Help me write a case study covering the challenge, the process, and the outcome.",
  },
  {
    id: "plan-project",
    category: "planning",
    title: "Plan a project",
    description: "Create a step-by-step plan with clear priorities and milestones.",
    prompt: "Create a step-by-step project plan with clear priorities and milestones.",
  },
];

/**
 * Placeholder reply shown after the loading state, until the AI chat API is connected.
 */
export function mockAssistantReply(prompt: string, documentName?: string): AssistantContent {
  const subject = documentName ? `"${documentName}"` : "your message";
  return {
    paragraphs: [
      `FloBrain received ${subject}. Answers will appear here once this page is connected to the AI chat service.`,
      `You asked: ${prompt}`,
    ],
  };
}

export const mockTeamRooms: TeamRoom[] = [
  {
    id: "product-design-team",
    name: "Product Design Team",
    members: ["Chilo Cynthia", "Alex Morgan", "Sam Lee"],
    suggestions: [
      {
        id: "latest-notes",
        title: "Summarize our latest notes",
        prompt: "Summarize our latest notes.",
      },
      {
        id: "next-work",
        title: "What should we work on next?",
        prompt: "What should we work on next?",
      },
    ],
    resources: [
      {
        id: "website-redesign",
        title: "Website redesign · Design notes",
        meta: "Updated today by Cynthia · 2 documents in this room",
      },
    ],
  },
];

export function getMockTeamRoom(id: string): TeamRoom | undefined {
  return mockTeamRooms.find((room) => room.id === id);
}
