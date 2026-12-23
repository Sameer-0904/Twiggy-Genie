"use client";

import type { ReactNode } from "react";

function renderInlineMarkdown(text: string, partial = false): ReactNode[] {
  // Strip any incomplete trailing markdown delimiter during partial token reveal so
  // users never see raw asterisks or backticks flash mid-word while streaming.
  const normalized = partial
    ? text.replace(/(?:\*{1,2}|`)$/, "")
    : text;

  // Match complete **bold**, `code`, *italic*, plus unclosed trailing **bold / `code when streaming.
  const tokenRe = partial
    ? /(\*\*[^*\n]+\*\*|`[^`\n]+`|\*[^*\n]+\*|\*\*[^*\n]+$|`[^`\n]+$|\*[^*\n]+$)/g
    : /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let keyIdx = 0;

  while ((match = tokenRe.exec(normalized)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(normalized.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**")) {
      const inner = token.endsWith("**") && token.length > 4 ? token.slice(2, -2) : token.slice(2);
      nodes.push(
        <strong key={`b-${keyIdx++}`} className="font-semibold text-white">
          {inner}
        </strong>,
      );
    } else if (token.startsWith("`")) {
      const inner = token.endsWith("`") && token.length > 2 ? token.slice(1, -1) : token.slice(1);
      nodes.push(
        <code
          key={`c-${keyIdx++}`}
          className="font-mono-tabular rounded bg-[#2B221A] px-1.5 py-0.5 text-[12px] text-[var(--accent-gold)]"
        >
          {inner}
        </code>,
      );
    } else if (token.startsWith("*")) {
      const inner = token.endsWith("*") && token.length > 2 ? token.slice(1, -1) : token.slice(1);
      nodes.push(
        <em key={`i-${keyIdx++}`} className="italic text-[#EDE3D5]">
          {inner}
        </em>,
      );
    }
    lastIndex = match.index + token.length;
  }

  if (lastIndex < normalized.length) {
    nodes.push(normalized.slice(lastIndex));
  }
  return nodes;
}

export function FormattedMessageText({
  content,
  partial = false,
}: {
  content: string;
  partial?: boolean;
}) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    if (!trimmed || (partial && i === lines.length - 1 && /^[*#-]{1,3}$/.test(trimmed))) {
      i += 1;
      continue;
    }

    // Section Headings (### Title)
    const headingMatch = /^(#{1,3})\s+(.+)$/.exec(trimmed);
    if (headingMatch) {
      blocks.push(
        <h4
          key={`h-${i}`}
          className="pt-1 text-xs font-semibold uppercase tracking-wider text-[var(--accent-gold)]"
        >
          {renderInlineMarkdown(headingMatch[2], partial)}
        </h4>,
      );
      i += 1;
      continue;
    }

    // Unordered Bullet Lists (* Item or - Item)
    if (/^([*-])\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^([*-])\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^([*-])\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="space-y-1.5 pl-1">
          {items.map((itemText, idx) => (
            <li key={idx} className="flex items-start gap-2.5 leading-relaxed">
              <span
                aria-hidden="true"
                className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-[var(--accent-gold)]"
              />
              <span className="flex-1">{renderInlineMarkdown(itemText, partial)}</span>
            </li>
          ))}
        </ul>,
      );
      continue;
    }

    // Numbered Lists (1. Item)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="space-y-1.5 pl-1">
          {items.map((itemText, idx) => (
            <li key={idx} className="flex items-start gap-2.5 leading-relaxed">
              <span className="font-mono-tabular mt-0.5 text-xs font-semibold text-[var(--accent-gold)]">
                {idx + 1}.
              </span>
              <span className="flex-1">{renderInlineMarkdown(itemText, partial)}</span>
            </li>
          ))}
        </ol>,
      );
      continue;
    }

    // Regular Paragraph (combine consecutive non-list lines cleanly)
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !(partial && i === lines.length - 1 && /^[*#-]{1,3}$/.test(lines[i].trim())) &&
      !/^([*-])\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim()) &&
      !/^(#{1,3})\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed">
        {paraLines.map((line, lineIdx) => (
          <span key={lineIdx}>
            {lineIdx > 0 ? <br /> : null}
            {renderInlineMarkdown(line, partial)}
          </span>
        ))}
      </p>,
    );
  }

  return <div className="space-y-2.5">{blocks}</div>;
}
