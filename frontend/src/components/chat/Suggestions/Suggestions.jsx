import {
  FileText,
  Database,
  Activity,
  ArrowUpRight,
} from "lucide-react";

import "./Suggestions.css";

function Suggestions({ onSelectPrompt }) {
  const suggestions = [
    {
      icon: FileText,
      title: "Explore documents",
      description: "Ask about your indexed knowledge",
      prompt: "What documents are available in my knowledge base?",
    },
    {
      icon: Database,
      title: "Understand retrieval",
      description: "Explore how your RAG retrieves context",
      prompt: "Explain how hybrid retrieval works in this RAG system.",
    },
    {
      icon: Activity,
      title: "Check evaluation",
      description: "Review RAG performance and results",
      prompt: "How can I interpret my latest RAG evaluation results?",
    },
  ];

  return (
    <section className="suggestions">
      {suggestions.map((suggestion) => {
        const Icon = suggestion.icon;

        return (
          <button
            key={suggestion.title}
            className="suggestion-card"
            onClick={() => onSelectPrompt(suggestion.prompt)}
          >
            <div className="suggestion-card-top">
              <Icon size={22} strokeWidth={1.8} />

              <ArrowUpRight size={20} strokeWidth={1.8} />
            </div>

            <div className="suggestion-card-content">
              <h3>{suggestion.title}</h3>
              <p>{suggestion.description}</p>
            </div>
          </button>
        );
      })}
    </section>
  );
}

export default Suggestions;