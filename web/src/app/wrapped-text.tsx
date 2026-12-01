import type { ComponentPropsWithoutRef, ReactNode } from "react";
import { Fragment } from "react";
import type { UnclearRange } from "@/lib/contracts";

const graphemes = new Intl.Segmenter(undefined, { granularity: "grapheme" });

function tailStart(text: string) {
  const segments = graphemes.segment(text);
  let index = text.trimEnd().length;
  let visible = 0;
  while (index > 0 && visible < 4) {
    const part = segments.containing(index - 1);
    if (!part || /[\r\n\u2028\u2029]/u.test(part.segment)) break;
    index = part.index;
    if (part.segment.trim()) visible++;
  }
  return index;
}

function highlightedSlice(
  chars: string[],
  ranges: readonly UnclearRange[],
  start: number,
  end: number,
) {
  const content: ReactNode[] = [];
  let cursor = start;
  for (const range of ranges) {
    const from = Math.max(start, range.start_char);
    const to = Math.min(end, range.end_char);
    if (from >= to) continue;
    if (cursor < from) content.push(chars.slice(cursor, from).join(""));
    content.push(<mark key={from}>{chars.slice(from, to).join("")}</mark>);
    cursor = to;
  }
  if (cursor < end) content.push(chars.slice(cursor, end).join(""));
  return content;
}

export function WrappedText({ children, ranges = [] }: {
  children: string;
  ranges?: readonly UnclearRange[];
}) {
  const boundary = tailStart(children);
  if (!ranges.length) {
    return <>{children.slice(0, boundary)}<span className="text-tail">{children.slice(boundary)}</span></>;
  }

  // Evidence is indexed in code points. The grapheme boundary is a JS string offset.
  const offset = Array.from(children.slice(0, boundary)).length;
  const chars = Array.from(children);
  const nonOverlapping: UnclearRange[] = [];
  for (const range of ranges) {
    if (range.start_char >= (nonOverlapping.at(-1)?.end_char ?? 0)) {
      nonOverlapping.push(range);
    }
  }
  return (
    <>
      {highlightedSlice(chars, nonOverlapping, 0, offset)}
      <span className="text-tail">{highlightedSlice(chars, nonOverlapping, offset, chars.length)}</span>
    </>
  );
}

export function TextPhrases({ phrases }: { phrases: readonly string[] }) {
  return phrases.map((phrase, index) => (
    <Fragment key={index}>
      {index > 0 && <wbr />}
      <span className="text-phrase">{phrase}</span>
    </Fragment>
  ));
}

export function TextParagraph({ children, ...props }: Omit<ComponentPropsWithoutRef<"p">, "children"> & { children: string | readonly string[] }) {
  return <p {...props}>{typeof children === "string" ? <WrappedText>{children}</WrappedText> : <TextPhrases phrases={children} />}</p>;
}
