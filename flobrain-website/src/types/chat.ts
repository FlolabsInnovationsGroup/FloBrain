// src/types/chat.ts
export interface Message {
  id: string;
  type: 'user' | 'assistant';
  text?: string;
  image?: string;
  timestamp?: Date;
  prompt_tokens?: number;
  completion_tokens?: number;
  /** Set when FloRouter answered: which model it used and why. */
  routing?: MessageRouting;
}

/** FloRouter effort mode. */
export type RouterMode = 'eco' | 'normal' | 'max';

export interface MessageRouting {
  model: string;
  /** true when Auto-pilot let FloRouter pick the model */
  auto: boolean;
  mode: RouterMode;
  taskType?: string;
  difficulty?: string;
  cause?: string;
}

export interface Chat {
  id: string;
  title: string;
  lastMessage?: string;
  timestamp: Date;
  messages: Message[];
}

export interface ChatHistory {
  id: number;
  title: string;
  timestamp: Date;
  folderId?: number | null;
  messages: Message[];
}

export interface Folder {
  id: number;
  name: string;
  chats: number[];
}