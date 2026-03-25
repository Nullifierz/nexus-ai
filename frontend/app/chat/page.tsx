"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { getUser, createSession, streamChat } from "@/lib/api";
import { Message, UserInfo, ChatSession } from "@/lib/types";
import { Sidebar } from "@/components/Sidebar";
import { MessageList } from "@/components/MessageList";
import { InputArea } from "@/components/InputArea";
import { Menu, LogOut } from "lucide-react";

const STORAGE_KEY = "nexus_chat_history";

function loadHistory(): ChatSession[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveHistory(sessions: ChatSession[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
}

function loadMessages(sessionId: string): Message[] {
  try {
    const raw = localStorage.getItem(`nexus_msgs_${sessionId}`);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveMessages(sessionId: string, messages: Message[]) {
  localStorage.setItem(`nexus_msgs_${sessionId}`, JSON.stringify(messages));
}

export default function ChatPage() {
  const router = useRouter();
  const [user, setUser] = useState<UserInfo | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatSession[]>([]);
  const [profileOpen, setProfileOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  useEffect(() => {
    const token = localStorage.getItem("nexus_token");
    if (!token) {
      router.push("/");
      return;
    }
    getUser(token).then((data) => {
      if (!data) {
        localStorage.removeItem("nexus_token");
        router.push("/");
      } else {
        const u = data as unknown as UserInfo;
        setUser(u);

        // Load saved history from localStorage
        const saved = loadHistory();
        setChatHistory(saved);

        // Create initial session
        createSession(u.sub)
          .then((id) => {
            setSessionId(id);
            // Add new session to history
            const newSession: ChatSession = {
              id,
              title: "",
              updatedAt: new Date(),
            };
            const updated = [newSession, ...saved];
            setChatHistory(updated);
            saveHistory(updated);
          })
          .catch(console.error);
      }
    });
  }, [router]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (sessionId && messages.length > 0) saveMessages(sessionId, messages);
  }, [messages, sessionId]);

  const updateSessionTitle = useCallback(
    (sid: string, title: string) => {
      setChatHistory((prev) => {
        const updated = prev.map((s) =>
          s.id === sid ? { ...s, title, updatedAt: new Date() } : s
        );
        saveHistory(updated);
        return updated;
      });
    },
    []
  );

  const handleSend = async (text: string) => {
    if (!user || !sessionId) return;
    const isFirstMessage = messages.length === 0;

    const userMsg: Message = {
      id: `msg_${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    if (isFirstMessage) {
      const title = text.length > 40 ? text.slice(0, 40) + "…" : text;
      updateSessionTitle(sessionId, title);
    }

    const agentMsg: Message = {
      id: `msg_${Date.now()}_agent`,
      role: "agent",
      content: "",
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, agentMsg]);

    try {
      for await (const accumulated of streamChat(user.sub, sessionId, text)) {
        setMessages((prev) => {
          const updated = [...prev];
          const last = updated[updated.length - 1];
          if (last.role === "agent") {
            last.content = accumulated;
          }
          return updated;
        });
      }
    } catch (err) {
      setMessages((prev) => {
        const updated = [...prev];
        const last = updated[updated.length - 1];
        if (last.role === "agent") {
          last.content = "⚠️ Failed to get response. Please try again.";
        }
        return updated;
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewChat = async () => {
    setMessages([]);
    if (user) {
      try {
        const newId = await createSession(user.sub);
        setSessionId(newId);

        const newSession: ChatSession = {
          id: newId,
          title: "",
          updatedAt: new Date(),
        };
        setChatHistory((prev) => {
          const updated = [newSession, ...prev];
          saveHistory(updated);
          return updated;
        });
      } catch (err) {
        console.error("Failed to create session", err);
      }
    }
  };

  const handleSelectSession = (selectedSessionId: string) => {
    if (selectedSessionId === sessionId) return;
    setSessionId(selectedSessionId);
    const savedMsgs = loadMessages(selectedSessionId);
    setMessages(savedMsgs);
  };

  const handleLogout = () => {
    localStorage.removeItem("nexus_token");
    router.push("/");
  };

  if (!user) return null;

  return (
    <div className="page-container">
      <Sidebar
        isOpen={sidebarOpen}
        onNewChat={handleNewChat}
        onClose={() => setSidebarOpen(false)}
        chatHistory={chatHistory}
        activeSessionId={sessionId}
        onSelectSession={handleSelectSession}
      />

      <div className="main-content">
        <header className="top-header">
          <div className="header-left">
            {!sidebarOpen && (
              <button onClick={() => setSidebarOpen(true)} className="menu-btn">
                <Menu className="w-6 h-6" />
              </button>
            )}
            <h1 className="app-title">Nexus</h1>
          </div>
          <div className="header-right">
            <div className="profile-wrapper" ref={profileRef}>
              {user.picture ? (
                <img
                  src={user.picture}
                  alt={user.name}
                  className="user-avatar"
                  referrerPolicy="no-referrer"
                  onClick={() => setProfileOpen(!profileOpen)}
                />
              ) : (
                <div
                  className="user-avatar-fallback"
                  onClick={() => setProfileOpen(!profileOpen)}
                >
                  {user.name?.[0]?.toUpperCase() || "?"}
                </div>
              )}

              {profileOpen && (
                <div className="profile-dropdown">
                  <div className="profile-info">
                    {user.picture && (
                      <img
                        src={user.picture}
                        alt={user.name}
                        className="profile-pic"
                        referrerPolicy="no-referrer"
                      />
                    )}
                    <div className="profile-details">
                      <span className="profile-name">{user.name}</span>
                      <span className="profile-email">{user.email}</span>
                    </div>
                  </div>
                  <div className="profile-divider" />
                  <button className="profile-menu-item" onClick={handleLogout}>
                    <LogOut size={16} />
                    <span>Keluar</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <div className="chat-scroll-area">
          <MessageList userName={user.name} messages={messages} isLoading={isLoading} />
          <div ref={messagesEndRef} />
        </div>

        <InputArea onSend={handleSend} isLoading={isLoading} />
      </div>
    </div>
  );
}
