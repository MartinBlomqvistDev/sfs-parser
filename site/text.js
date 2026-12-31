// The text of a wording: joined lines, words, and which words differ from another.

// The source breaks lines at about 65 characters. Lines are joined with a space,
// except where a word or a range was split at a hyphen.
export function joinLines(block) {
  return block.split("\n").map((line) => line.trim()).reduce((text, line) => {
    if (!text.endsWith("-")) return `${text} ${line}`;
    if (/^(och|eller|samt|respektive|till)\b/.test(line)) return `${text} ${line}`;
    if (/^\d/.test(line) || /(^|[\s(])[A-ZÅÄÖ][a-zåäö]?-$/.test(text)) return text + line;
    return text.slice(0, -1) + line;
  });
}

const paragraphsOf = (text) => text.split(/\n\s*\n/).map(joinLines);

// The act printed last, 'Lag (2026:1242).', is a source note and differs between
// any two wordings, so it is kept out of the comparison.
export function splitAct(text) {
  const match = text.match(/^([\s\S]*?)\s*((?:Lag|Förordning) \(\d{4}:\d+\)\.)$/);
  return match ? { body: match[1], act: match[2] } : { body: text, act: "" };
}

export const BREAK = "\n";
// The words of a wording, without its designation and closing act.
export function tokens(row) {
  const body = splitAct(row.text).body.slice(`${row.paragraph} §`.length).trim();
  const blocks = paragraphsOf(body);
  return blocks.flatMap((block, i) => (i ? [BREAK, ...block.split(/\s+/)] : block.split(/\s+/)));
}

// Longest common subsequence over words, after trimming what the ends share.
export function compare(before, after) {
  let head = 0;
  while (head < before.length && head < after.length && before[head] === after[head]) head++;
  let tail = 0;
  while (tail < before.length - head && tail < after.length - head
    && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail++;
  const a = before.slice(head, before.length - tail);
  const b = after.slice(head, after.length - tail);
  const length = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      length[i][j] = a[i] === b[j] ? length[i + 1][j + 1] + 1 : Math.max(length[i + 1][j], length[i][j + 1]);
    }
  }
  const steps = before.slice(0, head).map((word) => ["same", word]);
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { steps.push(["same", a[i]]); i++; j++; }
    else if (j >= b.length || (i < a.length && length[i + 1][j] >= length[i][j + 1])) steps.push(["gone", a[i++]]);
    else steps.push(["new", b[j++]]);
  }
  return steps.concat(before.slice(before.length - tail).map((word) => ["same", word]));
}

// Write steps as paragraphs, with runs of changed words in one element each and
// the designation in bold.
export function render(target, steps, tags, designation, act) {
  let paragraph = document.createElement("p");
  const blocks = [paragraph];
  let run = null;
  let runKind = "same";
  for (const [kind, word] of steps) {
    if (word === BREAK) {
      if (paragraph.childNodes.length) blocks.push(paragraph = document.createElement("p"));
      runKind = "same";
      continue;
    }
    const continues = kind === runKind && paragraph.childNodes.length > 0;
    if (!continues && paragraph.childNodes.length) paragraph.append(" ");
    if (!tags[kind]) paragraph.append(continues ? ` ${word}` : word);
    else if (continues) run.append(` ${word}`);
    else {
      run = document.createElement(tags[kind]);
      run.append(word);
      paragraph.append(run);
    }
    runKind = kind;
  }
  if (act) paragraph.append(` ${act}`);
  const number = document.createElement("b");
  number.append(designation);
  blocks[0].prepend(number, " ");
  target.replaceChildren(...blocks);
}
