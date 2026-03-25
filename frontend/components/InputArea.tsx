"use client";

import { useState, useRef, useEffect } from "react";
import { Send } from "lucide-react";

interface InputAreaProps {
  onSend: (text: string) => void;
  isLoading: boolean;
}

export function InputArea({ onSend, isLoading }: InputAreaProps) {
  const [text, setText] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(el.scrollHeight, 200) + "px";
    }
  }, [text]);

  const handleSubmit = () => {
    const trimmed = text.trim();
    if (!trimmed || isLoading) return;
    onSend(trimmed);
    setText("");
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  return (
    <div className="input-section">
      <div className="input-container">
        <div className="input-box">
          <div className="textarea-wrapper">
            <textarea
              ref={textareaRef}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Minta Nexus"
              rows={1}
              disabled={isLoading}
              className="chat-textarea"
            />
          </div>
          <div className="input-toolbar">
            <div className="toolbar-group" />
            <div className="toolbar-group">
              <button
                onClick={handleSubmit}
                disabled={!text.trim() || isLoading}
                className="tool-btn"
              >
                <Send className="tool-icon-small" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
