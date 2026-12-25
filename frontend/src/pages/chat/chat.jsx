
import { useState } from "react";
import "./chat.css";

import Navbar from "../../components/Navbar/Navbar";
import AnswerReliability from "../../components/chat/AnswerReliability/AnswerReliability";
import Greeting from "../../components/chat/Greeting/Greeting";
import ChatInput from "../../components/chat/ChatInput/ChatInput";
import Suggestions from "../../components/chat/Suggestions/Suggestions";
import Footer from "../../components/Footer/Footer";

function Chat() {
  const [hasSearched, setHasSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [reliability, setReliability] = useState(null);
  const [suggestedPrompt, setSuggestedPrompt] = useState("");

  const handleSuggestionSelect = (prompt) => {
    setSuggestedPrompt(prompt);
  };

  return (
    <div className="chat-page">
      <Navbar />

      <main className="chat-layout">

        {/* LEFT: Answer Reliability */}
        <AnswerReliability
          loading={loading}
          reliability={reliability}
        />

        {/* RIGHT: Chat */}
        <section className="chat-content">
          {!hasSearched && (
            <>
              <Greeting />
              <Suggestions onSelectPrompt={handleSuggestionSelect} />
            </>
          )}

          <ChatInput
            onSearch={() => setHasSearched(true)}
            suggestedPrompt={suggestedPrompt}
            onLoadingChange={setLoading}
            onReliabilityUpdate={setReliability}
          />
        </section>

      </main>

      <Footer />
    </div>
  );
}

export default Chat;
