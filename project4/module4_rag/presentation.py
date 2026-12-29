"""Small deterministic helpers for focused tutoring and non-repetitive outputs."""
import re
from project4.module2_embeddings.embedding import terms

CODE = re.compile(r"```[^\n]*\n[\s\S]*?```")
LEAD_IN = re.compile(r"^(?:sure[!.]?(?:\s|$)|(?:here(?:['’]s| is| are)|let(?:['’]s| us)|when you run|as you can see|notice how|in summary|in conclusion|supported by|references|sources:)\b)", re.I)
GENERIC = re.compile(r"^(?:build the explanation|a useful definition|read the notation|the answer should|the important part|read the example|the snippet is|optional further reading|putting the idea|a clear implementation|a reliable approach|worked reasoning|check your understanding|example problems|additional tips|further reading|before this lesson|next:|practice activity|answer:|objective:|explain |work through |identify and avoid |trace the input|test an ordinary case|explain why the result follows)", re.I)
QUESTION_ANSWER = re.compile(r"^(?:question|answer|correct answer|solution|q|a)\s*:", re.I)



def plain_label(text):
    return re.sub(r"^\s*(?:#{1,6}\s+|[-*]\s+|\d+\.\s+)", "", text).replace("**", "").replace("__", "").strip()


def guide_violation(answer):
    headings = set()
    for line in CODE.sub("", answer).splitlines():
        label = plain_label(line)
        if QUESTION_ANSWER.match(label) or re.match(r"^(?:citations|references|sources)\s*:", label, re.I) or label.endswith("?") or re.match(r"^(?:compare the choices|for the question above|cross out|does not satisfy the stated question|correct choice)", label, re.I):
            return True
        if line.lstrip().startswith("#"):
            key = normalize(label)
            if key in headings:
                return True
            headings.add(key)
    return len(answer.split()) > 350


GUIDE_FILLER = re.compile(r"^(?:focus on the reasoning|read the initial conditions|the example is small|use the misconception|identify the exact rule|connect the rule|keep the stated assumptions|try the question|the important part|a useful model|a reliable approach|these concepts|the result will|this change|this ensures|the types of the operands matter|for the question above|cross out|consistent with the stated definition|does not satisfy the stated question|keep the distinction clear|explain the rule before|then explain why the stated answer|after choosing (?:an|the) option|a short justification provides|connect this idea to the earlier|use both the example and the caution|if two explanations seem inconsistent)", re.I)


def complete_guide_facts(text, remaining=(), limit=8):
    """Full sentences from complete lesson text, never clipped chunk tails."""
    return [fact for fact in unique_facts(text, remaining, limit=100)
            if fact.endswith((".", "!", "。")) and not GUIDE_FILLER.match(fact)][:limit]


def recap_facts(text, existing, limit=2):
    selected = []
    for fact in unique_facts(text, existing, limit=20):
        if not fact.endswith((".", "!")) or GUIDE_FILLER.match(fact):
            continue
        selected.append(fact)
    return selected[:limit]


def verified_java_arithmetic(topic, evidence, intent, history):
    """Small verified worked example for a documented Java arithmetic rule."""
    if intent not in ("example", "how") or not re.search(r"\binteger division\b", topic, re.I) or re.search(r"\b(?:python|javascript|sql|overflow|zero|negative)\b", topic, re.I):
        return None
    for item in evidence:
        source = item.chunk.text.casefold()
        if not ("integer division" in source and "fractional part" in source and "double" in source):
            continue
        if intent == "how":
            return ("Convert an operand to `double` **before** dividing.\n\n"
                    "- `9 / 4` → `2` (integer division).\n"
                    "- `(double) 9 / 4` → `2.25` (floating-point division).\n\n"
                    "Converting the result after integer division cannot restore the lost fraction.", [item])
        used = " ".join(turn["response"]["answer"] for turn in history)
        # Choose a fresh positive, non-integral quotient and derive both results.
        numerator = next((n for n in range(9, 40, 2) if not re.search(rf"\b{n}\b", used)), 41)
        return (f"`{numerator} / 4` gives `{numerator // 4}` because both operands are integers. "
                f"The fractional part is discarded. Compare `{numerator} / 4.0`, which gives `{numerator / 4}`.", [item])
    return None


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def similar(first, second):
    """Recognize paraphrase-like lexical overlap without requiring exact wording."""
    a, b = set(terms(first)), set(terms(second))
    if not a or not b:
        return False
    first_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", first))
    second_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", second))
    if first_nums and second_nums and first_nums != second_nums:
        return False
    return len(a & b) / len(a | b) >= .64 or (min(len(a), len(b)) >= 4 and len(a & b) / min(len(a), len(b)) >= .88)


def sentences(text):
    """Keep factual, full sentences; skip code blocks, navigation and filler."""
    result = []
    for line in CODE.sub("", text).splitlines():
        line = re.sub(r"^\s*(?:#{1,6}\s+|[-*]\s+|\d+\.\s+)", "", line).strip()
        if not line or GENERIC.match(line) or QUESTION_ANSWER.match(plain_label(line)):
            continue
        for statement in re.split(r"(?<=[.!?])\s+(?=[A-Z])", line):
            statement = statement.strip()
            if 12 <= len(statement) <= 700 and not LEAD_IN.match(statement) and not statement.endswith("?"):
                result.append(statement)
    return result


def unique_facts(text, existing=(), limit=6):
    selected = []
    for statement in sentences(text):
        # Skip headings and fragments unless they contain actual explanatory text.
        if len(terms(statement)) < 3:
            continue
        if any(similar(statement, other) for other in (*existing, *selected)):
            continue
        selected.append(statement)
        if len(selected) == limit:
            break
    return selected


def tutor_intent(question, outline="", topic=""):
    if outline:
        return "guide", "Create ONE integrated study guide: organize distinct rules into short topic bullets. Use one useful example at most and a short practice checklist. Do not repeat shared explanations or sections. No multiple-choice questions, answers, quiz material, or citation/reference lists."
    if re.search(r"\b(?:in (?:a |the )?table|as (?:a |the )?table|table format|comparison table|tabulate)\b", question, re.I):
        return "table", "Present the requested concepts as a concise Markdown table with headings, separator and data rows. Use the existing topic and evidence; do not explain frequency tables or change subject. Reformat prior supported facts rather than introduce unrelated material."
    if re.search(r"\b(?:in code|code example|write (?:the|some) code|implement (?:it|this|that)|show (?:me )?(?:the|some) code)\b", question, re.I):
        return "code", "Show a short, complete, runnable or clearly labeled code snippet for the CURRENT concept in the same language. Explain its result. Do not introduce another concept or an unrelated language."
    if re.search(r"\b(?:example|examples|demonstrate|illustrate|situation|scenario|use case)\b", question, re.I):
        return "example", "Give a NEW, small worked example with different inputs or a different scenario from earlier examples. Show the result and one sentence of reasoning. Prefer a single inline expression or a few lines of code, not a complete program. Do not copy lesson exercises or introduce a different concept."
    if re.match(r"(?:(?:and|also)\s+)?(?:why|what causes|what makes)\b", question.strip(), re.I):
        return "why", "Explain the underlying rule, mechanism or cause first. Do not merely restate the observed result or repeat a worked example. Use 2–4 sentences and no full program. If the source does not explain the cause, say so."
    if re.search(r"\b(?:prevent|avoid|fix|stop|correct)\b", question, re.I):
        return "how", "Give the actionable fix first, then explain why it works. Use one short correct expression. If comparing before and after, verify that they actually do different things. Do not repeat the previous program or definition."
    return "followup" if topic else "explanation", "Answer directly in a few sentences. Avoid a full code program unless explicitly requested. Include only the details needed for this question."


def scenario_snippets(answer):
    """Retain small tables and short code snippets for follow-up scenarios."""
    tables = [line for line in answer.splitlines() if line.lstrip().startswith("|")]
    blocks = [block for block in CODE.findall(answer) if len(block.splitlines()) <= 12 and not re.search(r"\bclass\b", block)]
    return "\n".join(tables + blocks)[:1500]


def compact_history(history):
    """Earlier explanations are context, not example templates to copy verbatim."""
    return [{"question": turn["question"],
             "covered_facts": unique_facts(turn["response"]["answer"], limit=3),
             "examples_already_used": re.findall(r"`([^`\n]+)`", CODE.sub("", turn["response"]["answer"]))[:5],
             "code_numbers_already_used": list(dict.fromkeys(re.findall(r"\b\d+(?:\.\d+)?\b", " ".join(CODE.findall(turn["response"]["answer"])))))[:8],
             "previous_scenario": scenario_snippets(turn["response"]["answer"])}
            for turn in history[-3:]]


def repeated_output(answer, history, intent):
    """Find obvious recycled model outputs and duplicated guide sections."""
    facts = sentences(answer)
    if len(facts) >= 4 and len({normalize(s) for s in facts}) <= len(facts) * .65:
        return True
    if intent == "guide" and guide_violation(answer):
        return True
    if intent == "how":
        blocks = CODE.findall(answer)
        if len(blocks) == 2 and normalize(blocks[0]) == normalize(blocks[1]):
            return True
    if intent not in ("example", "why", "how", "followup", "code") or not history:
        return False
    earlier = [turn["response"]["answer"] for turn in history]
    blocks = CODE.findall(answer)
    previous_blocks = [block for text in earlier for block in CODE.findall(text)]
    if intent == "why" and any(len(block.splitlines()) > 5 for block in blocks):
        return True
    if blocks and previous_blocks and any(similar(block, old) for block in blocks for old in previous_blocks):
        return True
    if intent == "example":
        if any(similar(answer, text) for text in earlier):
            return True
        # A shorter rewrite can still recycle the very same numeric example.
        # Common constants are not distinctive scenario inputs.
        inputs = set(re.findall(r"\b\d+(?:\.\d+)?\b", answer)) - {"0", "1", "100", "100.0"}
        prior_inputs = [set(re.findall(r"\b\d+(?:\.\d+)?\b", text)) for text in earlier]
        if len(inputs) >= 2 and any(inputs <= old for old in prior_inputs):
            return True
    prior = [statement for text in earlier for statement in sentences(text)]
    return len(facts) >= 2 and len([s for s in facts if any(similar(s, p) for p in prior)]) == len(facts)


def guide_context(text, seen):
    """Send repeated lesson paragraphs only once; omit embedded check answers."""
    parts = []
    omit = False
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        # Lessons use this heading for an embedded self-check and answer.
        if plain_label(paragraph).casefold() in ("check your understanding", "compare the choices"):
            omit = True
        if paragraph.casefold() in ("a reliable approach", "optional further reading", "putting the idea to work", "a clear implementation or application"):
            omit = False
        if omit or not paragraph or QUESTION_ANSWER.match(plain_label(paragraph)) or re.match(r"^(?:for the question above|cross out)", plain_label(paragraph), re.I):
            continue
        key = normalize(paragraph)
        if key not in seen:
            parts.append(paragraph)
            seen.add(key)
    return "\n\n".join(parts)


def causal_focus(evidence, topic):
    focus = set(terms(topic))
    found = []
    for number, item in enumerate(evidence, 1):
        for paragraph in item.chunk.text.split("\n\n"):
            if not focus.intersection(terms(paragraph)):
                continue
            for statement in sentences(paragraph):
                if re.search(r"\b(?:because|depends|determines?|types?|operands?|rule|requires?|when|if|uses?)\b", statement, re.I):
                    if not any(similar(statement, old["text"]) for old in found):
                        found.append({"number": number, "text": statement})
                if len(found) >= 4:
                    return found
    return found
