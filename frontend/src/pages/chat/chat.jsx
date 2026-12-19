import { useState } from "react";
import "./chat.css";


import Navbar from "../../components/Navbar/Navbar";
import Sidebar from "../../components/chat/sidebar/Sidebar";
import Greeting from "../../components/chat/Greeting/Greeting";
import ChatInput from "../../components/chat/ChatInput/ChatInput";
import Suggestions from "../../components/chat/Suggestions/Suggestions";
import Footer from "../../components/Footer/Footer";
function Chat() {
  const [hasSearched, setHasSearched] = useState(false);
  const [chatSession, setChatSession] = useState(0);
  const [suggestedPrompt, setSuggestedPrompt] = useState("");

const handleNewChat = () => {
  setHasSearched(false);
  setSuggestedPrompt("");
  setChatSession((previous) => previous + 1);
};
const handleSuggestionSelect = (prompt) => {
  setSuggestedPrompt(prompt);
};

  return (
    <div className="chat-page">
      <Navbar />

      <main className="chat-layout">
        <Sidebar onNewChat={handleNewChat} />

        <section className="chat-content">
          {!hasSearched ? (
            <>
              <Greeting />
              <Suggestions onSelectPrompt={handleSuggestionSelect} />
            </>
          ) : null}

         

<ChatInput
  key={chatSession}
  onSearch={() => setHasSearched(true)}
  suggestedPrompt={suggestedPrompt}
/>
        </section>
      </main>

      <Footer />
    </div>
  );
}

export default Chat;