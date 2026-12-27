"""Deterministic highlight selection; no trained virality predictor."""
import re

SENTENCE_END = (".", "?", "!")
HOOK_WORDS = re.compile(
    r"\b(?:why|how|never|first|secret|finally|surprise|but|actually|money|unexpected|\d+)\b"
)


def candidate_score(words, span, max_length):
    text = " ".join(word[2] for word in words)
    duration_points = span / max_length * 4
    density_points = min(3, len(words) / max(span, 1))
    sentence_points = int(text.endswith(SENTENCE_END))
    keyword_points = len(set(HOOK_WORDS.findall(text.lower())))
    punctuation_points = min(2, text.count("!") + text.count("?"))
    return duration_points + density_points + sentence_points + keyword_points + punctuation_points


def select(words, length, count, duration):
    """Return (start, end, timed words, raw score) for non-overlapping candidates."""
    candidates = []
    last_anchor = -length
    for index, (start, _, _) in enumerate(words):
        if (index and start - last_anchor < length
                and start - words[index - 1][1] < .45
                and not words[index - 1][2].endswith(SENTENCE_END)):
            continue
        last_anchor = start
        part = []
        for word_index in range(index, len(words)):
            word = words[word_index]
            word_start, word_end, _ = word
            if word_end - start > length or (part and word_start - part[-1][1] > 4):
                break
            part.append(word)
        if not part:
            continue
        sentence_ends = [
            i + 1 for i, (_, end, text) in enumerate(part)
            if end - start >= length * .55 and text.endswith(SENTENCE_END)
        ]
        if sentence_ends:
            part = part[:sentence_ends[-1]]
        span = part[-1][1] - start
        if span < min(4, duration * .4):
            continue
        score = candidate_score(part, span, length)
        left = max(0, start - .12)
        right = min(duration, left + length, part[-1][1] + .24)
        candidates.append((score, left, right, part))

    chosen = []
    for score, start, end, part in sorted(candidates, reverse=True):
        if all(start >= old_end - .4 or end <= old_start + .4
               for old_start, old_end, _, _ in chosen):
            chosen.append((start, end, part, score))
            if len(chosen) == count:
                break

    if not chosen and words:
        start = words[0][0]
        end = min(duration, start + length)
        chosen = [(start, end, [word for word in words if word[0] < start + length], 0)]
    return chosen


def rank_candidates(candidates, probabilities):
    ranked = []
    for start, end, words, raw_score in candidates:
        confidence = sum(probabilities.get(word[0], 0) for word in words) / len(words)
        score = round(80 * min(raw_score / 12, 1) + 20 * confidence)
        ranked.append((score, start, end, words, confidence))
    return sorted(ranked, reverse=True)
