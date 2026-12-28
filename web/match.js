/* Closest-card matching for the static site.
 *
 * Plain word matching in the visitor's browser: no model, no network call.
 * Each card in static-data.json carries three word lists (see CARD_WORDS in
 * src/ask_jack/static_cards.py):
 *   project_words  name the project ("mario")
 *   topic_words    name something specific on the card ("docker")
 *   hint_words     common words that help choose between cards ("cost")
 * Hint words never count alone, so "what was the main reason he left" matches nothing.
 */

const TOPIC_WEIGHT = 3;
const HINT_WEIGHT = 1;
const MAX_CHOICES = 3;

const PHRASES = [
  [/base[\s-]+agent\b/g, "baseagent"],
  [/gpt[\s-]*2[\s-]*xl\b/g, "gpt2xl"],
  [/gpt[\s-]*2\b/g, "gpt2"],
  [/sst[\s-]*5\b/g, "sst5"],
  [/learning[\s-]+rate/g, "learningrate"],
  [/hugging[\s-]+face/g, "huggingface"],
  [/track[\s-]+(\d)\b/g, "track$1"],
];

/** Lowercase and drop punctuation, so "Mario Ops?" and "mario ops" are the same question. */
export function questionKey(text) {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function words(text) {
  let s = text.toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/'s\b/g, "");
  for (const [pattern, word] of PHRASES) s = s.replace(pattern, word);
  return new Set(
    s
      .split(/[^a-z0-9.$]+/)
      .map((w) => w.replace(/^\.+|\.+$/g, ""))
      .filter(Boolean)
  );
}

const hits = (asked, list) => (list || []).filter((w) => asked.has(w)).length;

/**
 * Compare a typed question with the cards.
 * Returns { kind: "exact" | "closest", card }, { kind: "choose", cards } or { kind: "none" }.
 */
export function findCard(message, cards) {
  const key = questionKey(message);
  const exact = cards.find((c) => questionKey(c.question) === key);
  if (exact) return { kind: "exact", card: exact };

  const asked = words(message);
  const scored = cards
    .map((card) => {
      const project = hits(asked, card.project_words);
      const topic = hits(asked, card.topic_words);
      const hint = hits(asked, card.hint_words);
      return {
        card,
        nameOnly: topic === 0,
        score: project + topic > 0 ? (project + topic) * TOPIC_WEIGHT + hint * HINT_WEIGHT : 0,
      };
    })
    .filter((s) => s.score > 0);
  if (scored.length === 0) return { kind: "none" };

  const best = Math.max(...scored.map((s) => s.score));
  let top = scored.filter((s) => s.score === best);

  // Only a project's name was recognized: use that project's first card, its overview.
  if (top.length > 1 && top.every((s) => s.nameOnly)) {
    const seen = new Set();
    top = top.filter((s) => {
      if (seen.has(s.card.project_slug)) return false;
      seen.add(s.card.project_slug);
      return true;
    });
  }

  if (top.length === 1) return { kind: "closest", card: top[0].card };
  return { kind: "choose", cards: top.slice(0, MAX_CHOICES).map((s) => s.card) };
}
