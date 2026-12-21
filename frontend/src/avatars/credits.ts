/** One shipped LPC sheet with its authors and licences, from `public/lpc/CREDITS.csv` (the generator's metadata). */
export type Credit = { file: string; authors: string[]; licences: string[] }

const list = (cell: string) => cell.split(',').map(part => part.trim()).filter(Boolean)

/** The rows of a CSV with a header line; quoted cells may hold commas, and "" is a quote. */
export function parseCsv(text: string): Record<string, string>[] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++ }
      else if (ch === '"') quoted = false
      else cell += ch
    } else if (ch === '"') quoted = true
    else if (ch === ',') { row.push(cell); cell = '' }
    else if (ch === '\n') { row.push(cell); rows.push(row); row = []; cell = '' }
    else if (ch !== '\r') cell += ch
  }
  if (cell || row.length) { row.push(cell); rows.push(row) }
  const [header, ...body] = rows
  return body.filter(cells => cells.some(Boolean)).map(cells => Object.fromEntries(header.map((name, i) => [name, cells[i] ?? ''])))
}

export function credits(text: string): Credit[] {
  return parseCsv(text).map(row => ({ file: row.filename.trim(), authors: list(row.authors), licences: list(row.licenses) }))
}
