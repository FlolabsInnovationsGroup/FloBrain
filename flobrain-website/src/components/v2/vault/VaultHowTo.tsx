import { X } from "lucide-react";

const STEPS: Array<[string, string]> = [
  [
    "Find a file",
    "Ask FloVault.ai in plain words, like “newest wireframe for the Wearables page”, or narrow the list with Custom Search.",
  ],
  [
    "Check you can trust it",
    "Approved is the current copy. WIP is still changing. Outdated means a newer version exists, and the file page links to it.",
  ],
  [
    "Add a file",
    "Press + under Vault Upload, add the file name, project, team and version, then Request Approval. If a similar file exists, choose a new file or a new version.",
  ],
  [
    "Approval",
    "A lead approves the upload before it shows in search. If they request changes, the note appears on the file.",
  ],
];

export function VaultHowTo({ onClose }: { onClose: () => void }) {
  return (
    <section className="fb-v2-vault-howto" aria-labelledby="vault-howto">
      <div className="fb-v2-vault-section-head">
        <h3 id="vault-howto" className="fb-v2-vault-label">
          How FloVault works
        </h3>
        <button
          type="button"
          className="fb-v2-vault-icon-btn"
          aria-label="Close how to"
          onClick={onClose}
        >
          <X size={14} aria-hidden="true" />
        </button>
      </div>
      <ol className="fb-v2-vault-steps">
        {STEPS.map(([title, text], index) => (
          <li key={title}>
            <span className="fb-v2-vault-step-num" aria-hidden="true">
              {index + 1}
            </span>
            <span>
              <strong>{title}</strong>
              <span className="fb-v2-vault-description">{text}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
