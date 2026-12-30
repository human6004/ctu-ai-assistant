import { Stars } from "../app/Stars";
import { citationPath } from "../app/navigation";

export function AssistantAuthor() {
  return <div className="author"><Stars />CTU AI Assistant</div>;
}

export function SampleCitationLink({ navigate }: { navigate?: (path: string) => void }) {
  return (
    <a className="user-link" href={`#${citationPath}`} onClick={event => {
      if (!navigate || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      navigate(citationPath);
    }}>Xem trích dẫn mẫu</a>
  );
}
