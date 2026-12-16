import type { CompareResponse, Locale, Unit } from "@/lib/contracts";
import { formatBasis } from "@/lib/compare-labels";
import { Icon } from "./icons";
import { TextParagraph } from "./wrapped-text";

const source = {
  local: ["Local rules extracted the terms. No AI was called.", "本機規則找出條款，未呼叫 AI。"],
  fixture_replay: ["Saved AI extraction, checked again using rules. No new inference.", "重用先前 AI 找出的條款，依規則重新核對，沒有重新呼叫模型。"],
  live: ["Cloud AI extracted the terms for this comparison.", "本次由雲端 AI 找出條款。"],
};

function Values({ items, missing }: { items: string[]; missing: string }) {
  if (!items.length) return <span className="unconfirmed">{missing}</span>;
  return items.map((item, index) => (
    <div key={index}>
      {items.length > 1 && <span className="term-index">{index + 1}.</span>}
      {item || <span className="unconfirmed">{missing}</span>}
    </div>
  ));
}

export function DecisionDetails({ unit, mode, replaySource, locale }: {
  unit: Unit; mode: CompareResponse["mode"]; replaySource?: string | null; locale: Locale;
}) {
  const en = locale === "en";
  const { rows, legacy } = formatBasis(unit.basis || {}, locale);
  const missing = en ? "Unverified" : "未確認";
  const multiple = rows.some(({ left, right }) => left.length > 1 || right.length > 1);
  const origin = mode === "fixture_replay" && !replaySource
    ? (en ? "Offline test fixture." : "離線測試資料回放。")
    : source[mode][en ? 0 : 1];
  return (
    <details className="decision">
      <summary>
        <Icon name="arrowLeftRight" />
        <span>{en ? "How this was checked" : "查看判斷過程"}</span>
        <Icon name="chevronDown" />
      </summary>
      <TextParagraph>{origin + (en
        ? " Rules check the quotes and conditions before calculating a difference."
        : "程式先核對原文與條件，可以比較時才計算差額。")}</TextParagraph>
      {multiple && <TextParagraph>{en
        ? "Numbers link terms within each document only. They do not pair terms across documents."
        : "編號只用來對照同一份文件內的條款，兩邊不按編號配對。"}</TextParagraph>}
      {rows.length ? (
        <table>
          <caption className="sr-only">{en ? "Terms used in this finding" : "本項判斷使用的條件"}</caption>
          <thead><tr>
            <th scope="col">{en ? "Field" : "核對項目"}</th>
            <th scope="col">{en ? "Recruitment" : "招募文字"}</th>
            <th scope="col">{en ? "Contract" : "契約"}</th>
          </tr></thead>
          <tbody>{rows.map(({ label, left, right }) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td><Values items={left} missing={missing} /></td>
              <td><Values items={right} missing={missing} /></td>
            </tr>
          ))}</tbody>
        </table>
      ) : (
        <TextParagraph>{legacy.join(" · ") || (en
          ? "No verified fields are available. Check the original wording."
          : "沒有可核實的欄位，請回到兩份原文確認。")}</TextParagraph>
      )}
    </details>
  );
}
