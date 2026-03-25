export interface Message {
  id: string;
  role: "user" | "agent";
  content: string;
  timestamp: Date;
}

export interface ChatSession {
  id: string;
  title: string;
  updatedAt: Date;
}

export interface UserInfo {
  sub: string;
  email: string;
  name: string;
  picture: string;
}
