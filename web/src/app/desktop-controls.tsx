import { useRef, useState } from "react";

export const desktopModels = ["gpt-5.4-mini", "gpt-5.4", "gpt-6.2-sol"];
export type DesktopSession = { token: string; model: string };

type Props = {
  en: boolean;
  session: DesktopSession | null;
  busy: boolean;
  onChange: (session: DesktopSession | null) => void;
  onReset: () => void;
  onQuit: () => void;
};

export function DesktopControls({ en, session, busy, onChange, onReset, onQuit }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const key = useRef<HTMLInputElement>(null);
  const [model, setModel] = useState(desktopModels[0]);
  const [quitting, setQuitting] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const settings = en ? "OpenAI settings" : "OpenAI 設定";
  const quit = en ? "Quit app" : "結束程式";

  function open(exit: boolean) {
    setModel(session?.model ?? desktopModels[0]);
    setQuitting(exit);
    setError("");
    setNotice("");
    // Wait for React to render the correct dialog content before native focus moves.
    requestAnimationFrame(() => dialog.current?.showModal());
  }

  async function submit(action: "save" | "clear" | "quit") {
    if (pending) return;
    setNotice("");
    setError("");
    if (action === "save" && !/^sk-[A-Za-z0-9_-]{17,509}$/.test(key.current?.value ?? "")) {
      setError(en ? "Enter the full key starting with sk- (20–512 characters, letters, numbers, _ or -)." : "請輸入 sk- 開頭的完整金鑰，共 20–512 字元，只能包含英數、底線和連字號。");
      key.current?.focus();
      return;
    }
    setPending(true);
    if (action === "quit") onReset();
    try {
      const response = await fetch(action === "quit" ? "/api/desktop-quit" : "/api/desktop-session", {
        mode: "same-origin",
        redirect: "error",
        signal: AbortSignal.timeout(10000),
        ...(action === "clear" ? {
          method: "DELETE",
          headers: { "X-Migrant-Session": session!.token },
        } : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(action === "quit" ? {} : { api_key: key.current?.value, model }),
        }),
      });
      if (response.status !== (action === "clear" ? 204 : 200)) throw new Error();
      if (action === "quit") {
        onQuit();
        return;
      }
      if (action === "save") {
        const data = await response.json();
        if (typeof data?.token !== "string" || !data.token || data.model !== model) throw new Error();
        onChange({ token: data.token, model });
        setNotice(en ? "Key set locally. OpenAI has not verified it." : "已在本機設定，尚未向 OpenAI 驗證。");
      } else {
        onChange(null);
        setNotice(en ? "Key cleared." : "已清除金鑰。");
      }
      if (key.current) key.current.value = "";
    } catch {
      setError(action === "quit"
        ? (en ? "Could not confirm shutdown. Try again if the app is still running." : "無法確認程式已結束。若仍在執行，請重試。")
        : (en ? "Could not confirm the change. Retry or quit the app to clear its memory." : "無法確認變更，請重試或結束程式以清除記憶體。"));
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="desktop-tools">
      <button className="button" disabled={busy} onClick={() => open(false)} aria-haspopup="dialog">
        {settings}{session && <span>{session.model}</span>}
      </button>
      <button className="button button-quiet" onClick={() => open(true)} aria-haspopup="dialog">{quit}</button>
      <dialog ref={dialog} aria-labelledby="desktop-title" onCancel={(e) => {
        if (pending) e.preventDefault();
      }} onClose={() => { if (key.current) key.current.value = ""; }}>
        <div className="desktop-heading">
          <h2 id="desktop-title">{quitting ? (en ? "Quit the app?" : "確定要結束程式嗎？") : settings}</h2>
          <button className="button button-quiet" disabled={pending} onClick={() => dialog.current?.close()}>
            {quitting ? (en ? "Cancel" : "取消") : (en ? "Close" : "關閉")}
          </button>
        </div>
        {quitting ? (
          <p>{en ? "This clears your documents and results immediately. Quitting stops the local service and removes its API key." : "確認後立即清除文件和結果。結束程式會停止本機服務並清除金鑰。"}</p>
        ) : (
          <>
            <p>{en ? "Offline comparison needs no key. Cloud comparison sends documents to OpenAI only with your consent and may incur charges." : "離線比對不需要金鑰。選擇雲端比對並同意後才會傳送文件至 OpenAI，可能產生費用。"}</p>
            <p>{en ? "The app keeps one key in memory until you clear it or quit. After refreshing, enter it again. A new key replaces the previous one." : "程式記憶體只保留一組金鑰，清除或結束程式後移除。重新整理後需重新設定，新金鑰會取代舊金鑰。"}</p>
            <label>{en ? "Model" : "模型"}
              <select value={model} disabled={pending} onChange={(e) => setModel(e.target.value)}>
                {desktopModels.map((item) => <option key={item}>{item}</option>)}
              </select>
            </label>
            <label>{en ? "OpenAI API key" : "OpenAI API 金鑰"}
              <input ref={key} type="password" autoComplete="off" spellCheck={false} placeholder="sk-…" disabled={pending}
                onKeyDown={(event) => { if (event.key === "Enter") void submit("save"); }} />
            </label>
          </>
        )}
        <div role="alert">{error}</div>
        <div role="status">{pending ? (en ? "Please wait…" : "處理中…") : notice}</div>
        <div className="desktop-buttons">
          {!quitting && session && <button className="button" disabled={pending} onClick={() => submit("clear")}>{en ? "Clear key" : "清除金鑰"}</button>}
          <button className="button button-primary" disabled={pending} onClick={() => submit(quitting ? "quit" : "save")}>
            {quitting ? (en ? "Confirm quit" : "確認結束") : (en ? "Set key" : "設定金鑰")}
          </button>
        </div>
      </dialog>
    </div>
  );
}
