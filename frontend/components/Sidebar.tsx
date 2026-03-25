"use client";

import { Plus, Menu, MessageSquare } from "lucide-react";
import { ChatSession } from "@/lib/types";

interface SidebarProps {
  isOpen: boolean;
  onNewChat: () => void;
  onClose: () => void;
  chatHistory: ChatSession[];
  activeSessionId: string | null;
  onSelectSession: (sessionId: string) => void;
}

export function Sidebar({
  isOpen,
  onNewChat,
  onClose,
  chatHistory,
  activeSessionId,
  onSelectSession,
}: SidebarProps) {
  return (
    <>
      {isOpen && (
        <div className="sidebar-overlay" onClick={onClose} />
      )}

      <aside className={`sidebar ${isOpen ? "open" : "closed"}`}>
        <div className="sidebar-header">
          <button onClick={onClose} className="icon-btn">
            <Menu className="w-5 h-5" />
          </button>
        </div>

        <div className="new-chat-wrapper">
          <button onClick={onNewChat} className="nav-pill">
            <Plus className="w-5 h-5" style={{ color: "var(--text-secondary)" }} />
            <span className="nav-text" style={{ color: "var(--text-primary)" }}>
              Percakapan baru
            </span>
          </button>
        </div>

        <div className="nav-heading-wrapper">
          <h3 className="nav-heading">Percakapan</h3>
        </div>

        <div className="history-list">
          {chatHistory.filter(s => s.title).length === 0 ? (
            <p className="history-empty">Belum ada percakapan</p>
          ) : (
            chatHistory
              .filter((s) => s.title)
              .map((session) => (
                <button
                  key={session.id}
                  className={`nav-pill secondary ${session.id === activeSessionId ? "active" : ""}`}
                  onClick={() => onSelectSession(session.id)}
                >
                  <MessageSquare className="w-4 h-4" style={{ flexShrink: 0 }} />
                  <span className="nav-text">{session.title}</span>
                </button>
              ))
          )}
        </div>
      </aside>
    </>
  );
}
