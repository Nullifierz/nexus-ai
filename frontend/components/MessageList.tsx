"use client";

import { Message } from "@/lib/types";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { User, Sparkles } from "lucide-react";

interface MessageListProps {
  messages: Message[];
  isLoading: boolean;
  userName: string;
}

export function MessageList({ messages, isLoading, userName }: MessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="empty-state">
        <div className="empty-state-content">
          <h2 className="greeting-title">
            <span className="greeting-name-wrapper">
              Halo {userName},
            </span>
            <br />
            <span className="greeting-subtitle">Ingin mengecek sesuatu ?</span>
          </h2>
        </div>
      </div>
    );
  }

  return (
    <div className="message-list-viewport">
      <div className="message-list-content">
        {messages.map((msg, idx) => {
          const isEmptyAgent = msg.role === "agent" && !msg.content && isLoading;

          return (
            <div key={idx} className={`message-row ${msg.role}`}>
              {msg.role === "agent" && (
                <div className="agent-avatar">
                  <Sparkles />
                </div>
              )}

              <div className={`message-content ${msg.role}`}>
                {isEmptyAgent ? (
                  <div className="thinking-wrapper">
                    <div className="thinking-dots">
                      <div className="dot" />
                      <div className="dot" />
                      <div className="dot" />
                    </div>
                  </div>
                ) : msg.role === "agent" ? (
                  <div className="prose">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {msg.content}
                    </ReactMarkdown>
                  </div>
                ) : (
                  <p className="user-text">{msg.content}</p>
                )}
              </div>

              {msg.role === "user" && (
                <div className="user-avatar-small">
                  {userName?.[0]?.toUpperCase() || <User size={16} />}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
