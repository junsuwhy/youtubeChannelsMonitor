/** Channel hashtags are stored without the leading "#"; the UI adds it for display. */

export function cleanTag(raw: string): string {
  return raw.trim().replace(/^[#＃\s]+/, "");
}

/** Case-insensitive lookup, returning the spelling already in `tags`. */
export function findTag(tags: string[], tag: string): string | undefined {
  const key = tag.toLowerCase();
  return tags.find((t) => t.toLowerCase() === key);
}

/** Append `added` to `current`, reusing existing spellings and skipping duplicates. */
export function mergeTags(current: string[], added: string[], existing: string[] = []): string[] {
  const result = [...current];
  for (const raw of added) {
    const tag = cleanTag(raw);
    if (tag && !findTag(result, tag)) result.push(findTag(existing, tag) ?? tag);
  }
  return result;
}

/** Existing tags containing the query and not yet selected: exact, then prefix, then the rest. */
export function matchTags(existing: string[], selected: string[], query: string): string[] {
  const key = cleanTag(query).toLowerCase();
  const rank = (tag: string) => {
    const t = tag.toLowerCase();
    return t === key ? 0 : t.startsWith(key) ? 1 : 2;
  };
  return existing
    .filter((t) => t.toLowerCase().includes(key) && !findTag(selected, t))
    .sort((a, b) => rank(a) - rank(b));
}
