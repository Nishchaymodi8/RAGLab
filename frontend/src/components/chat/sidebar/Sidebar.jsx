
import { Plus, MessageSquare } from "lucide-react";
import "./Sidebar.css";

function Sidebar({ onNewChat }) {
  return (
    <aside className="chat-sidebar">
      <button
        className="new-chat-button"
        onClick={onNewChat}
      >
        <Plus size={21} />
        <span>New Chat</span>
      </button>

      <div className="chat-history">
        <div className="chat-group">
          <h3>SESSION</h3>

          <div className="chat-item active">
            <MessageSquare size={19} />
            <span>Current conversation</span>
          </div>
        </div>
      </div>
    </aside>
  );
}

export default Sidebar;
