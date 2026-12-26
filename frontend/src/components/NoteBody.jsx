import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

// react-markdown does not render raw HTML, so text written by the LLM cannot inject scripts.
export default function NoteBody({ text }) {
  return (
    <div className="note-body">
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          table: ({ children }) => (
            <div className="table-wrap">
              <table>{children}</table>
            </div>
          ),
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {text}
      </Markdown>
    </div>
  );
}
