import { Fragment, type ReactNode } from "react";

/** A small, safe Markdown subset: React text only, never raw HTML or external HTML links. */
function inline(text: string): ReactNode[] {
  return text.split(/(\x60[^\x60\n]+\x60|\*\*[^*\n]+\*\*)/g).filter(Boolean).map((part, index) =>
    part.startsWith("\x60") && part.endsWith("\x60") ? <code key={index}>{part.slice(1,-1)}</code> :
    part.startsWith("**") && part.endsWith("**") ? <strong key={index}>{part.slice(2,-2)}</strong> : part
  );
}

export default function FormattedAnswer({text}: {text: string}) {
  const lines = text.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let index = 0;
  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) { index++; continue; }
    const key = index++;
    if (/^\s*\x60\x60\x60/.test(line)) {
      const code: string[] = [];
      while (index < lines.length && !/^\s*\x60\x60\x60/.test(lines[index])) code.push(lines[index++]);
      if (index < lines.length) index++;
      blocks.push(<pre key={key}><code>{code.join("\n")}</code></pre>);
    } else if (line.trim().startsWith("|")) {
      const header = tableCells(line);
      const divider = tableCells(lines[index] ?? "");
      if (header.length >= 2 && divider.length === header.length && divider.every(cell => /^:?-{3,}:?$/.test(cell))) {
        index++;
        const rows: string[][] = [];
        while (index < lines.length) {
          const cells = tableCells(lines[index]);
          if (cells.length !== header.length) break;
          rows.push(cells);
          index++;
        }
        blocks.push(<div key={key} className="assistant-table-scroll"><table>
          <thead><tr>{header.map((cell, i) => <th scope="col" key={i}>{inline(cell)}</th>)}</tr></thead>
          <tbody>{rows.map((row, r) => <tr key={r}>{row.map((cell, c) => <td key={c}>{inline(cell)}</td>)}</tr>)}</tbody>
        </table></div>);
      } else {
        blocks.push(<p key={key}>{inline(line)}</p>);
      }
    } else if (/^#{1,6}\s/.test(line)) {
      blocks.push(<h3 key={key}>{inline(line.replace(/^#{1,6}\s+/, ""))}</h3>);
    } else if (/^\s*[-*]\s+/.test(line)) {
      blocks.push(<ul key={key}><li>{inline(line.replace(/^\s*[-*]\s+/, ""))}</li>
        {collectList(lines, /^\s*[-*]\s+/, index).map((item, n) => <li key={n}>{inline(item)}</li>)}</ul>);
      while (index < lines.length && /^\s*[-*]\s+/.test(lines[index])) index++;
    } else if (/^\s*\d+\.\s+/.test(line)) {
      blocks.push(<ol key={key} start={Number(line.trim().split(".")[0])}><li>{inline(line.replace(/^\s*\d+\.\s+/, ""))}</li>
        {collectList(lines, /^\s*\d+\.\s+/, index).map((item, n) => <li key={n}>{inline(item)}</li>)}</ol>);
      while (index < lines.length && /^\s*\d+\.\s+/.test(lines[index])) index++;
    } else {
      blocks.push(<p key={key}>{inline(line)}</p>);
    }
  }
  return <div className="assistant-markdown">{blocks.map((block, i) => <Fragment key={i}>{block}</Fragment>)}</div>;
}

function collectList(lines: string[], marker: RegExp, start: number) {
  const items: string[] = [];
  for (let i = start; i < lines.length && marker.test(lines[i]); i++) items.push(lines[i].replace(marker, ""));
  return items;
}

/** Pipe-delimited Markdown tables, rendered as React text like the rest of the reply. */
function tableCells(line: string): string[] {
  const trimmed = line.trim();
  return trimmed.startsWith("|") && trimmed.endsWith("|") ?
    trimmed.slice(1, -1).split(/(?<!\\)\|/).map(cell => cell.trim().replace(/\\\|/g, "|")) : [];
}
