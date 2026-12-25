/** Ask the player to hand the turn to the model, for when the chat app did not take the board's own message. */
export function SendPrompt({ onSend }: { onSend: () => void }) {
  return (
    <div className="send-prompt" role="alert">
      <span>The model has not been told about your move.</span>
      <button onClick={onSend}>Send to model</button>
    </div>
  );
}
